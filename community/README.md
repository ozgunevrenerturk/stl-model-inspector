# Community support profiles

Community profiles are bounded JSON parameter sets. They do not execute Python or other contributor code.

1. Copy `example.json` to a new `.json` file.
2. Set `name`, `author` (your GitHub login), and the seven values under `parameters`.
3. Optionally add a short plain-text `description`, an SPDX-style `license` identifier for the profile itself, and up to 12 unique `tags`.
4. Validate locally with `python -m stl_model_inspector.community_library community`.

The normative schema is [`profile.schema.json`](schema/profile.schema.json). A pull request that changes a JSON profile is checked against the authenticated GitHub contributor login. This check does not prove ownership of the profile geometry or any claimed performance result.

The geometry checks only establish limited numerical/topological properties. They do not establish support strength, printability, safety, collision-free solid geometry or successful support removal. Include independently measured results in a future contribution, and do not claim untested performance. New support algorithms require reviewed source changes, a documented protocol and dedicated tests; the current profile library is not an executable plugin system.

Public contributions remain closed until the project license and publication rights are approved.
