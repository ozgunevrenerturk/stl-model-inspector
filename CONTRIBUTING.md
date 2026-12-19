# Contributing

The public contribution workflow is not active until the maintainer approves the project license and publication rights. Do not distribute this archive or submit external contributions before that release gate is cleared.

Once the project is open for contributions:

1. Read `PROJECT_CONSTITUTION.md` and `ROADMAP.md`. Discuss substantial changes before beginning implementation.
2. Install the development dependencies with `python -m pip install -e '.[dev]'` (add `.[desktop]` for VTK features).
3. Add a small synthetic STL fixture and a regression test where practical. Do not submit private customer models, confidential files or third-party assets without permission.
4. Run `python -m unittest discover -s tests -v`. Report the OS, Python, NumPy and VTK versions and identify skipped tests. GUI changes require real platform checks, not only import tests.
5. Submit a focused pull request describing the issue, code changes, test evidence and remaining limitations.

Community JSON profiles must use the contributor's authenticated GitHub login in the `author` field. New profiles must match the PR login; edits preserve the original author. CI checks consistency, not identity. Offline profile imports cannot independently verify identity. Profiles must remain data-only; executable plugin loading is not supported.

Contributions must be compatible with the license selected by the maintainer after rights review. No contributor agreement or license grant is implied before that decision. No response time is guaranteed.
