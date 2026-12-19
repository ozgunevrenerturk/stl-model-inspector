"""Data-only community profile SDK. No code execution or network access."""
import json
import re
from pathlib import Path

from .support_designer import design

KEYS = {"height", "radius", "wall", "sides", "twist", "taper", "levels"}
BASE_KEYS = {"schema", "name", "author", "parameters"}
OPTIONAL_KEYS = {"description", "license", "tags"}
_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f-\x9f]")
_MARKUP_OR_URL = re.compile(r"<|>|https?://|www\.", re.IGNORECASE)
_LICENSE_TOKEN = re.compile(r"^[A-Za-z0-9.+()_-]{1,64}$")


def _plain_text(value, field, limit, *, reject_markup=True):
    if not isinstance(value, str) or not value.strip() or len(value) > limit:
        raise ValueError("Invalid " + field)
    if _CONTROL_CHARS.search(value):
        raise ValueError(field + " contains control or terminal escape characters")
    if reject_markup and _MARKUP_OR_URL.search(value):
        raise ValueError(field + " must be plain text, not HTML or a URL")
    return value.strip()


def validate_profile(data, *, expected_author=None):
    """Validate a v1 profile and return its generated mesh/report.

    ``expected_author`` can be supplied by trusted CI using the authenticated
    pull-request actor. A profile's own ``author`` field is otherwise only a
    self-asserted display string, not identity verification.
    """
    if not isinstance(data, dict) or not BASE_KEYS.issubset(data) or set(data) - (BASE_KEYS | OPTIONAL_KEYS):
        raise ValueError("Invalid profile fields")
    if type(data["schema"]) is not int or data["schema"] != 1:
        raise ValueError("Unsupported profile schema")

    _plain_text(data["name"], "name", 120)
    author = _plain_text(data["author"], "author", 120)
    if expected_author is not None:
        expected = _plain_text(expected_author, "expected author", 120)
        if author.casefold() != expected.casefold():
            raise ValueError("Profile author does not match authenticated contributor")

    if "description" in data:
        _plain_text(data["description"], "description", 500)
    if "license" in data:
        license_id = data["license"]
        if not isinstance(license_id, str) or not _LICENSE_TOKEN.fullmatch(license_id):
            raise ValueError("Invalid profile license identifier")
    if "tags" in data:
        tags = data["tags"]
        if not isinstance(tags, list) or len(tags) > 12:
            raise ValueError("Invalid profile tags")
        normalized = [_plain_text(tag, "tag", 32) for tag in tags]
        if len({tag.casefold() for tag in normalized}) != len(normalized):
            raise ValueError("Profile tags must be unique")

    params = data["parameters"]
    if not isinstance(params, dict) or set(params) != KEYS or any(type(v) not in (int, float) for v in params.values()):
        raise ValueError("Invalid profile parameters")
    if not all(__import__("math").isfinite(v) for v in params.values()):
        raise ValueError("Profile parameters must be finite")
    return design(**params)


def load_profile(path, *, expected_author=None):
    with Path(path).open("rb") as stream:
        raw = stream.read(16385)
    if len(raw) > 16384:
        raise ValueError("Profile exceeds 16 KiB")
    try:
        data = json.loads(raw)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Invalid profile JSON") from exc
    validate_profile(data, expected_author=expected_author)
    return data


def save_profile(path, data):
    validate_profile(data)
    with Path(path).open("x", encoding="utf8") as stream:
        json.dump(data, stream, indent=2, allow_nan=False)
        stream.write("\n")
