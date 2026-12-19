"""Verify author claims on community profiles changed by a pull request."""
import os
import subprocess
import sys
from pathlib import Path

from stl_model_inspector.community import load_profile


def main():
    base = os.environ.get("BASE_SHA", "").strip()
    head = os.environ.get("HEAD_SHA", "").strip()
    actor = os.environ.get("EXPECTED_AUTHOR", "").strip()
    if not base or not head or not actor:
        raise SystemExit("BASE_SHA, HEAD_SHA and EXPECTED_AUTHOR are required")

    result = subprocess.run(
        ["git", "diff", "--name-only", "--diff-filter=AM", "-z", base, head, "--", "community/*.json"],
        check=True,
        capture_output=True,
    )
    paths = [Path(p.decode("utf-8", "surrogateescape")) for p in result.stdout.split(b"\0") if p]
    for path in paths:
        if path.is_symlink() or not path.is_file():
            raise SystemExit(f"Community profile must be a regular file: {path}")
        try:
            previous = subprocess.run(["git", "show", f"{base}:{path.as_posix()}"], capture_output=True)
            if previous.returncode == 0:
                import json
                original = json.loads(previous.stdout)
                load_profile(path, expected_author=original["author"])
            else:
                load_profile(path, expected_author=actor)
        except (OSError, ValueError) as exc:
            raise SystemExit(f"Rejected community profile {path}: {exc}") from exc
        print(f"Validated profile author field for {path}")
    if paths:
        print(f"Validated {len(paths)} changed profile(s).")
    else:
        print("No community JSON profiles changed; author check not applicable.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
