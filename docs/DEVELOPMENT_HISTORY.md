# STL Model Inspector 0.11.0
Local read-only STL diagnostics by Ozgun Evren Erturk. Source development release, not a public release candidate.

## macOS
Run `bash run_mac.sh`. The launcher selects Python with Tk, preferring Homebrew Python 3.13. If missing, install `brew install python@3.13 python-tk@3.13`. First setup requires NumPy and VTK for desktop; subsequent launches use the existing environment. CLI: `bash run_mac.sh datasets/tetrahedron.stl`.

## Scope
ASCII/binary STL, bounds, surface area, edge topology, duplicate and degenerate faces, connected components, conditional signed volume, summary comparison, batch and JSON/CSV/HTML exports. No source mutation. Units unspecified. Preview renders every finite face using VTK OpenGL offscreen rendering and a Tk framebuffer. Hardware acceleration depends on the platform. Left drag orbits; shift-left or right drag pans; wheel or Zoom buttons zoom; Fit resets the selected view. Full analysis uses all accepted faces. Default resource limits: 2,000,000 faces and 512 MiB; override via STL_INSPECTOR_MAX_FACES and STL_INSPECTOR_MAX_BYTES at your own risk. These maximums have not been benchmarked. Binary input uses a read-only memory map and a float64 copy; ASCII input is still read in full. Self-intersection, thickness, vertex manifoldness, component orientation, physical printability and geometric comparison remain unchecked. No progress percentage or mid-stage cancellation yet.

## Tests
`PYTHONPATH=src python -m unittest discover -s tests -v`. See TEST_RESULTS.txt for Linux results, including synthetic 525,502-face binary STL. Linux rendering test covers 525,502 synthetic faces and camera controls. Actual user STL and macOS VTK launcher not tested here.

## Author
https://ozgunevrenerturk.com/ — https://github.com/ozgunevrenerturk

Public release pending ownership, licensing, IP and active application review. No manufacturing certification.

## 0.5 performance changes
Initial model is read once; preview arrays are prepared in the analysis worker. Capture and Tk image objects are reused; redundant capture-triggered rendering and multisampling are disabled. Terminal prints read, analysis, preparation, viewer setup and first-frame seconds. Indeterminate progress and cooperative cancellation between stages are provided. Subsequent batch selections still reload their files; VTK setup and framebuffer rendering remain on the UI thread. No guarantee of a responsive UI during those stages. macOS timing not measured.

## 0.6 development update
Visual section clipping (X/Y/Z and position), readable diagnostic labels, explicit unchecked diagnostics, and background preparation for selected batch previews. Section clipping does not alter the source or analysis. Native direct rendering, drag/drop and immediate cancellation are not implemented. The framebuffer path remains; macOS latency is not yet measured.

### 0.7.0 diagnostics
Vertex links and signed component orientation are checked for up to 100,000 usable faces without duplicate faces. Open or inconsistent components have no signed volume. Positive/negative signs do not establish cavity semantics. CLI/API comparison includes quantized triangle multiset equality (ignores winding, not surface equivalence); desktop comparison remains summary-only. Self-intersection and wall thickness remain unchecked. The 2 million default input cap remains unchanged.

## 0.8 detailed diagnostics
Enable Detailed in the desktop toolbar or use `stl-inspect --detailed model.stl`. Detailed topology limit is 600000 usable faces (default remains 100000). Transverse intersection candidates are limited to 20000 faces and 200000 candidate pairs; shared vertices, coplanar and other ambiguous contacts are unresolved. Sampled inward ray distances (up to 128 faces) are not certified wall thickness. Both full checks remain in `not_checked`. Desktop comparison now includes quantized triangle multiset equality, not remeshed surface equivalence. `stl-inspect --section Z 10 model.stl` returns transverse segments and their summed lengths, not a deduplicated perimeter. All units remain unspecified. No public release authorization.

### 0.9 additions
`--section Z 0.5` now includes closed-loop counts, unsigned loop areas and perimeter where unambiguous. Material area is deliberately unknown. `--compare --detailed` adds sampled bidirectional surface distances with the optional desktop VTK dependency. These are not exact Hausdorff distances. Existing intersection and thickness limits remain. macOS viewer setup performance is not fixed by this release.

### 09a
Selective VTK imports and separate viewer import/mesh timings. Detailed inspection uses a VTK spatial locator for up to 2048 centroid rays when VTK is installed, otherwise the existing 128-ray NumPy implementation. Neither is exhaustive wall thickness. Intersection and topology limits remain unchanged. macOS timings require device verification.

### 09b
Bounded intersection diagnostics now detect positive-area coplanar triangle overlap as well as transverse hits. Edge-only contacts are not positive-area overlaps. Existing candidate and face limits remain; unresolved contacts are not certified clear. The legacy `transverse_intersection_diagnostics` key is retained for compatibility and includes a method description.

## 09c changes
Spatial candidate indexing (VTK optional), detailed intersection cap 600000 faces / 1000000 pairs; sampled inward distance up to 8192 rays, coverage and percentiles. Neither is exhaustive physical validation. Viewer uses retained NumPy buffers for shallow transfer. Report panel has scroll and nested summaries; full data remains in exports. macOS performance and direct GPU surface are not verified. See TEST_RESULTS.txt.

### 09d
Rendering modules preload in the background; launcher checks installed package metadata instead of importing the renderer in a separate process. The file analysis worker waits for preload; macOS timing is unverified. File and view controls have separate rows. Inward distance uses additional off-centre rays when the 8192-ray budget permits; `ray_count` and `ray_hit_count` distinguish probes from sampled faces. Large meshes may still use centroid probes only. Not a minimum wall thickness guarantee.

### 09e wall-distance diagnostics
Detailed analysis reserves rays for off-centre probes, uses spatial ranks and area quantiles, rejects first hits with incompatible normals, and exports the minimum sampled location and optional thin-face locations. Example: `./run_mac.sh datasets/tetrahedron.stl --detailed --thickness-threshold 0.5 --thickness-samples 8192` (STL units unspecified; install desktop VTK dependency for accelerated analysis). Face IDs are zero-based. No exact minimum thickness, adaptive refinement, heatmap or physical validity guarantee. The legacy NumPy fallback explicitly reports that custom threshold and budget are not applied.

### 09f
Section candidate filtering and bounded even-odd planar area (`even_odd_area`, `loop_nesting_depths`, `area_status`). Touching/crossing contours or pair budget exhaustion leave area unknown. This is not certified material area. Sampled surface comparison now reports p95, worst sample and closest point, and face coverage. No native renderer or thickness changes.

### 09g
Desktop thin threshold is optional and in unspecified STL units; enable Detailed for thickness and sampled surface comparison. Plane-separated candidates are resolved without ray testing. Section loop area uses translated coordinates to reduce cancellation. Native rendering and comprehensive thickness/topology validation remain outstanding.

## 0.10.0 feature freeze
This is the 09g engine and GUI with synchronized version metadata and a separate launcher environment. Earlier sections are historical development notes, not current feature specifications. No new algorithms or maturity claims. Current limitations: bounded intersection and topology, sampled thickness and surface distance, even-odd section area only for supported contours, offscreen framebuffer, cooperative cancellation. Real macOS performance and public release clearance remain pending. Not a public release authorization.

## 0.11.0
Compact desktop layout, Results summary and Advanced full report. No analysis algorithm changes.
