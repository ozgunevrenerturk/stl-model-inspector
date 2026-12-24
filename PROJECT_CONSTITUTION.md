# Product rules (current)

These rules apply to the current version. [historical constitution](docs/PROJECT_CONSTITUTION.md) keeps the history of earlier decisions; where the two differ, this page wins.

1. **Purpose.** Prepare a 3D model between design and slicer: inspect, repair, orient, support, split, export. It is not a slicer and does not create G-code.
2. **The original file is never changed or overwritten.**
3. **Never report "ready" while something is open.** A model that is too big, has too little support, has surfaces that cut through each other or has an unlikely size is marked for checking.
4. **A check that did not run is "not checked", never "passed".**
5. **Slicer supports are only switched off when ours reach at least 90% of the overhang.** Reach measures spacing. It does not measure strength.
6. **No claim about physical printing without entries in `research/print_trials.csv`.**
7. **Units are never guessed silently.** Millimetres are the default, the size is always shown, and unlikely sizes are flagged.
8. **Everything runs locally.** No account, upload, ads or telemetry.
9. **Python and browser must reach the same decisions.** Support positions may differ. `tests/test_ready37.py` and `tests/test_web_engine.py` check this.
10. **Every fixed bug gets a test, on a realistic part where possible.**

Developer: Ozgun Evren Erturk. Preserve all existing tools, local processing and source safety. Keep the primary workflow simple; advanced settings optional. Grid is visual only, not exported.
