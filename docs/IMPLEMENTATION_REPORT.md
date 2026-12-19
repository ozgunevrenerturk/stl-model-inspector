# Implementation report — 0.24.1

This report separates code changes that were made in the supplied archive from release and validation work that requires the maintainer, hosted infrastructure, external models or physical equipment.

## Implemented in this revision

- Reworked ASCII STL parsing to accept mixed-case STL keywords and multiple `solid` blocks; added clear malformed/truncated input errors and binary trailing-metadata handling.
- Added regression fixtures for uppercase ASCII, multi-solid ASCII, truncated binary, trailing binary metadata and invalid ASCII records.
- Made the no-VTK thickness fallback return a consistent, explicitly non-certified diagnostic schema. VTK-dependent tests now skip cleanly in core-only installations.
- Reworked support candidate sampling to generate interior points per overhang face, exposed a bounded candidate budget (8,192 by default; configurable up to 100,000), and replaced repeated full-mesh AABB scans with a reusable VTK static-cell locator.
- Reworked sampled support coverage to select faces by deterministic cumulative surface area rather than uniform face-index spacing. The output remains a sample estimate and is always marked uncertified.
- Added profile text validation, optional profile metadata, a JSON Schema, and a pull-request workflow that checks changed profile `author` values against the authenticated GitHub actor.
- Made topology and detailed diagnostic face limits configurable through environment variables while retaining conservative defaults.
- Added package metadata, `dev` extras, a supported Python CI matrix, a distinct Linux desktop-render job, and a core-only fallback test path.
- Rewrote the README around the actual 0.24.x capabilities and limitations; moved the synthetic 500-case profile sweep out of the generically named `research.py` into `benchmarks/profile_geometry_sweep.py`.

## Local verification performed

The maintainer should replace this section with hosted CI evidence after the workflows run. The archive was checked locally with both VTK available and a simulated core-only environment that rejects imports of `vtk` and `vtkmodules`.

- Full local desktop-enabled suite under Xvfb: 134 tests run, 133 passed, 1 skipped.
- Core-only suite with imports of VTK, vtkmodules and tkinter blocked: 134 tests run, 86 passed, 48 optional-dependency tests skipped.
- pytest: 130 passed, 4 skipped, 112 subtests passed.
- `compileall` completed; package installation and wheel build completed locally without network-isolated build dependencies.
- CLI policy validation, community profile catalog validation and the analytic benchmark were executed against the bundled fixtures. The analytic benchmark reported 50/50 bundled cases passing.
- Exact commands, environment and scope limitations are recorded in `TEST_RESULTS.txt`.

## Still requires owner or external validation

These items cannot be truthfully marked complete from source-code edits alone:

1. **License and publication rights.** There is no approved license. The owner must verify rights to the code, fixtures and assets and explicitly approve the license. No `LICENSE` file was fabricated.
2. **Hosted CI.** GitHub Actions must run after the branch is pushed. Local tests do not establish hosted macOS, Windows or Linux success.
3. **Desktop platform checks.** Interactive macOS and Windows clean installs, actual 3D rendering, file dialogs and display/GPU behavior need those platforms.
4. **Real-model dataset and stress tests.** The repository still contains only three tiny bundled STL fixtures. Million- and multi-million-face end-to-end memory/performance needs representative, rights-cleared files and documented hardware.
5. **Support quality.** Candidate selection and sample coverage were improved, but the support algorithm remains bounded and experimental. Full overhang coverage, watertight solid intersection, mechanical strength, slicer comparison and safe support removal are not certified.
6. **Physical evidence.** No physical print tests, material measurements, print-time measurements, removal-force tests or surface-damage measurements were created. The CSV and protocol are templates only.
7. **Advanced mesh operations.** General non-manifold repair, exact self-intersection repair, lossless adaptive remeshing, global thickness guarantees and region-preserving voxel reconstruction remain incomplete or explicitly lossy.
8. **Product features.** Full manual support placement/editing, undo/redo for support operations, a visual support gallery, live parameter regeneration, Blender integration and an independently installable algorithm plugin ecosystem remain roadmap work.
9. **External eligibility and impact claims.** Claude access, EB-2 NIW eligibility, independent contribution, community use and traffic cannot be established by this code archive.

The project is technically improved and locally tested, but it is **not legally cleared for open-source publication and is not physically validated as a professional support-generation or print-preparation system**.
