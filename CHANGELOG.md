# 0.25.1 — release candidate

- Correct launcher environment name and check VTK rendering import.
- Allow community profile edits preserving original attribution and profile deletions.
- Clarify release limitations.

# Changelog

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
