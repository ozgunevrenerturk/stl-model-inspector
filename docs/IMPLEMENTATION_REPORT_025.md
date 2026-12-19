# Implementation report — 0.25.0

This release implements the geometric-integrity priorities from the supplied 0.24.1 audit. It does not claim that every item in the audit's later 0.26–0.28 phases is complete, or that experimental geometry algorithms are physically validated.

## Implemented in 0.25.0

### STL parsing and safe export

- ASCII parsing now tracks each `SOLID`/`ENDSOLID` pair independently. A second solid left open at EOF is rejected rather than accepted because an earlier block was closed.
- Binary STL detection no longer assumes that the first five header bytes cannot be `solid`. A complete ASCII grammar is attempted first for `solid`-prefixed input; plausible binary records are used only if the input is not a valid ASCII STL and the binary header is structurally plausible.
- Binary vertex coordinates are checked for non-finite values.
- Binary STL export checks the float32 round-trip before writing. Newly collapsed or orientation-reversed faces and excessive relative face-area changes cause a clear error.
- Exports are written to a same-directory temporary file and linked into place atomically. Existing files are not overwritten, and a failed export leaves no partial destination file.

### Support candidate placement and coverage diagnostics

- Candidate contact points are allocated by triangle area, with multiple alternatives per ordinary face and a deterministic geometry-based ordering.
- When a vertical support column collides with the source surface, the planner can try a bounded set of angled carrier paths from nearby bed locations. The angled geometry keeps a flat bed foot and is checked against the source model before acceptance.
- The final support/model intersection and containment check must return `no-solid-overlap-detected`. An `unknown-*`, budget-exhausted or unresolved result now blocks acceptance instead of being treated as safe.
- Coverage estimation samples multiple deterministic low-discrepancy barycentric points over target triangles, with sample allocation proportional to face area. The default budget is 16,384 rays; candidate generation defaults to 8,192 points and the angled-route search is capped at 64 route attempts.
- Coverage remains an estimate only. It is not an exact projected contact-area calculation, complete overhang coverage, strength analysis or physical print certification.

### Repair and thickening diagnostics

- Repair now orients separate, closed shells independently when their axis-aligned bounds are disjoint. If component bounds overlap (including potentially nested shells), winding is preserved and the ambiguity is reported rather than guessing whether a shell represents a cavity.
- Voxel thickening accepts arbitrary positive requested offsets within a 64-grid-cell safety limit. The radius is rounded upward to grid cells, extra volume padding prevents clipping, and the report states the requested and nominal grid offsets. It explicitly marks this as voxel-grid dilation, not an exact geometric surface offset.

### Regression tests

New tests cover: per-solid ASCII closure; binary STL with a `solid`-prefixed header; float32 face collapse rejection; area-adaptive support candidate allocation; a tiny support contact on a large triangle; support acceptance blocked by unknown collision status; independent versus nested shell orientation; angled-support flat bed feet; and grid-quantized thickening offsets.

## Local validation

The exact test totals, command lines, package build result, and synthetic sphere support diagnostic are recorded in `TEST_RESULTS.txt`. These are local results in the current Linux container with VTK available; they are not hosted GitHub Actions results and do not validate macOS or Windows hardware.

## Not completed — do not describe these as solved

1. **General non-manifold repair:** the repair engine can reconcile winding, remove duplicates/degenerates, weld vertices and cap simple planar loops. It does not yet reconstruct arbitrary non-manifold junctions into a guaranteed manifold solid.
2. **General self-intersection repair:** current detailed intersection diagnostics are bounded and partial. There is no general automatic self-intersection reconstruction algorithm.
3. **Exact offset and adaptive remesh:** thickening is still voxel-grid dilation and remesh/reconstruction remains voxel-based and lossy. A true continuous surface offset, adaptive edge-length remesher and exact region-preserving thickening are not implemented.
4. **Support quality:** alternative angled paths increase the candidate set but the support planner remains experimental and bounded. It does not guarantee complete coverage, collision-free solid geometry under exact predicates, structural stability, ease of removal or successful prints. Low-coverage cases must remain visible in the report.
5. **Large-model evidence:** no rights-cleared 50-model dataset or million-face VTK stress benchmark was added. The three bundled STL fixtures remain small synthetic examples.
6. **Physical validation:** no physical print, material, duration, support-removal force, strength or surface-damage measurements were performed.
7. **Later product phases:** full manual support editing, before/after UI, Undo/Redo, live Support Designer, visual profile gallery, general plugin SDK, Blender integration, printer/material profiles and Community Library search/filtering remain future work.
8. **Publication gates:** the project still has no owner-approved `LICENSE`. Hosted CI, clean macOS/Windows desktop tests, dependency notices, ownership/IP review, PyPI publication and GitHub Release remain external steps.

## Release interpretation

0.25.0 is a more conservative and testable geometric-integrity milestone, not a professional slicer, a general-purpose automatic mesh repair product, or a physically validated support-generation system. Unknown results remain unknown, sampled metrics remain estimates, and source models are not overwritten by repair/export operations.
