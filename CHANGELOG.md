# Changelog

## 0.38.2

- Run support cancellation regression with the existing unittest runner, without pytest.
- Align support advice regression with experimental support guidance and realistic coverage.
- Update CI checkout and Python setup actions.

## 0.38.1

- Model-base grid, visual legend, additional desktop views.
- Support preview cancellation at safe checkpoints and visible close control.
- Browser download uses standard browser APIs; explicit support preparation.

## 0.38.0

Fixed
- Support designs were silently replaced by plain pins on most real parts. The chosen design is now the one you get.
- Tree, cathedral and gyroid networks failed on curved and hollow parts.
- A false "containment" error when the feet of neighbouring supports touched.

Added
- A picture gallery of twelve support designs in the desktop Support Designer and in the browser, and `stl-ready --style`.
- Trees with real branches and cathedral supports with pointed arches.
- "Save model + supports (3MF)" in the Support Designer.

Changed
- Support bodies are solid. The old hollow walls were about 0.2 mm, thinner than a normal nozzle can print.
- `gyroid-tpms` and `adaptive-network` now give gyroid columns and trees.

## 0.37.0

Fixed
- Print ready said "switch slicer supports off" however little the supports reached. It now does so only from 90% of the overhang.
- `stl-ready` returned success when supports were needed but none fitted. It now returns 1.
- Surfaces that cut through each other passed unnoticed. They are now reported, or listed as not checked.
- Overhangs hidden inside overlapping solids asked for supports, gave false warnings and could take over a minute.

Added
- File units (mm, cm, inch, m) and a warning for unlikely sizes, in the browser, desktop app and `stl-ready --units`.
- Tests that the Python and browser engines reach the same decisions.
- `docs/PRODUCT_RULES.md`, a first print trial, and print preparation tests on Windows and macOS in CI.

Known differences
- The Python version refuses some very large meshes with collapsed triangles that the browser version accepts.

## 0.36.0

Added
- **Print ready:** repair, orientation, supports, printer fit check and one 3MF in a single step. Available in the browser, as `stl-ready`, and as a button in the desktop app, which can open the result in an installed slicer.
- Repair can close curved holes in this mode. Eight randomly damaged test parts are all closed within 1% of the original volume.
- Support columns with a wide foot, and a `spacing` option.
- Brim advice for parts that barely touch the bed.
- MIT license metadata in the package.

Notes
- Model and supports are saved as one object. PrusaSlicer opened a two-part 3MF as separate objects.
- Units are treated as millimetres in this mode.

## 0.35.0

Fixed
- Text STLs whose name contains non-ASCII letters (such as "Parça") no longer fail with a false triangle count.
- Repair now fills holes that touch each other at a vertex; previously all of them were skipped.
- Support generation works on curved, sloped and dense models. New tapered columns, and columns that stand on the model for overhangs inside holes.
- Overlapping solids no longer get support columns inside the material.
- Pins and magnet pockets move to the widest solid spot when the middle of the cut is hollow.
- Saving works on drives without hard links, such as exFAT USB sticks. OBJ and PLY export no longer deletes a file that is still open, which Windows refuses.
- Buttons that need a model now say so instead of doing nothing. The support panel no longer draws text over the last field.
- Core-only test runs skip tests that need Pillow and Shapely.

Added
- Browser inspector in `web/`, tested against the Python engine, and a workflow to publish it with GitHub Pages.
- `stl-inspect --summary` and `--report`, and a readable HTML report.
- Example part in `datasets/`, whole and broken.

Changed
- Detailed intersection analysis is much faster with identical results (42,372 triangles: 78 s to 3 s in our test).
- Shorter README; long-form limits moved to `docs/LIMITATIONS.md`, old test logs to `docs/archive/`.

## 0.25.1 — release candidate

- Correct launcher environment name and check VTK rendering import.
- Allow community profile edits preserving original attribution and profile deletions.
- Clarify release limitations.

## 0.25.0 — geometric integrity and support diagnostics

- Require every ASCII `SOLID` block to have its own `ENDSOLID`; disambiguate `solid`-prefixed binary STL headers by validating the complete ASCII grammar before reading binary records.
- Validate binary STL vertex coordinates and reject exports whose float32 round-trip collapses faces, reverses face orientation or changes face area beyond the configured loss budget.
- Write binary STL candidates atomically through a same-directory temporary file and exclusive hard-link creation; existing destination files remain untouched.
- Replace centroid-only support coverage with deterministic low-discrepancy barycentric multi-sampling, apportioned by face area and reported as uncertified estimates.
- Allocate support contact candidates by face area and add a bounded alternate angled carrier-path search when a vertical column is blocked.
- Reject support candidates whenever final collision/containment analysis returns an unknown or unresolved status.
- Orient independent, AABB-disjoint closed shells independently while preserving winding for overlapping/nested shells whose cavity semantics are ambiguous.
- Allow requested voxel-thickening offsets below or above one grid cell within a bounded radius; report grid quantization and make clear that the operation is not an exact surface offset.
- Add regression tests for the newly identified parser, binary-header, float32-export, coverage-estimation, support-collision and multi-shell cases.

## 0.24.1 — maintenance and release-readiness update

- Harden ASCII STL parsing for mixed-case keywords and multiple `solid` blocks; improve truncated-binary and malformed-input errors; tolerate trailing binary vendor metadata after a complete declared payload.
- Make VTK-only detailed-thickness tests explicitly optional and keep the no-VTK fallback report schema predictable.
- Expand community profile validation with safe display text, optional description/license/tags, a versioned JSON Schema and authenticated pull-request author matching.
- Improve support candidate placement with multiple interior sample points per target face, an explicit bounded candidate budget and a reusable VTK spatial locator. Replace uniform face-index coverage sampling with deterministic area-weighted sampling.
- Add development dependencies and package metadata, expand CI across supported Python versions and operating systems, and separate core tests from Linux desktop-render testing.
- Replace the development-log README with current install, usage, maturity and limitation information. Keep the license decision pending rather than inventing an owner-approved license.

## 0.24.0

- Geometric profile benchmark and physical print trial template.
- Release gate checklist.

Earlier development history: `docs/DEVELOPMENT_HISTORY.md`.

## 0.26.0
- Added bounded planar split, build-volume candidate splitting, XYZ scaling and numbered export panel.
- Known failure: unit cube with build dimensions 0.6,0.6,0.6 fails validation; no output.
- Five targeted tests passed; full regression and macOS not run.

## 0.27.0
- Create tab: grayscale relief, flat lithophane, cylindrical variable-thickness shade. Local images, explicit dimensions, separate STL export. Not a projected shadow lamp generator.

## 0.28.0
- Bounded SVG primitive extrusion, font silhouettes and outline cutters; existing image relief available as stamp relief.

## 0.29.0
- Geometry-only STL/OBJ/PLY conversion and mesh concatenation (not Boolean union).

## 0.30.0
- Alternative split axis ordering, voxel hollowing and bounded 3MF interchange.

## 0.31.0
- Two-row desktop toolbar and community profile filtering.
- Offline static cost and build-volume calculators with independent HTML titles and descriptions.
- Contribution task acceptance criteria. Geometry engines unchanged.

## 0.32.0
- Alpha release preparation, corrected version and launcher, publication instructions and dependency inventory. No geometry changes.

## 0.33.0
- Bounded SVG path, core 3MF scene import, standalone cubic/gyroid lattice.

## 0.34.0
- Experimental central pin and magnet pocket generation.
- Bounded advanced hole repair with topology and sampled deviation gate.
