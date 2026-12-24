# Browser tools

- `index.html`: STL inspector and print preparation. Everything runs in the browser; no file is uploaded.
- `prep.js`: repair, orientation, supports and 3MF export. `worker.js` runs it without freezing the page.
- `3d-printing-cost-calculator.html` and `3d-print-build-volume.html`: small calculators.

Open `index.html` directly, no server or build step needed. `engine.js` mirrors `stl_model_inspector.core`, and `tests/test_web_engine.py` fails if the two disagree. `node web/test.js` tests the calculators.
