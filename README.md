# STL Model Inspector

**Version 0.32.0 (alpha release candidate)** · Local STL inspection and conservative print-preparation diagnostics.

STL Model Inspector helps you understand a mesh before deciding what to repair or change. Files are processed locally; the application has no account, telemetry, or upload workflow. It is an inspection and candidate-generation tool, not a slicer or a manufacturing certification system.

## Capabilities

| Area | Status | What is supported |
|---|---|---|
| STL loading and basic mesh analysis | Stable core | ASCII and binary STL, bounds, area, components, duplicate/degenerate faces, boundary and non-manifold edges, winding conflicts |
| CLI and CI validation | Stable core | JSON reports, comparison, section inspection, opt-in policy gates and a composite GitHub Action |
| Basic repair candidates | Experimental | Duplicate/degenerate cleanup, vertex welding, winding reconciliation and simple planar boundary-loop filling |
| Optimize and remesh | Experimental | VTK-based hole fill, reduction, smoothing and voxel reconstruction; candidates require reinspection |
| Support generation | Experimental | Area-adaptive contact candidates, bounded alternate angled carrier paths, conservative collision checks and multi-sample area-weighted coverage estimates |
| Support profiles and community library | Experimental | Data-only JSON profiles and prototype profile/network geometries; no executable third-party plugins |
| Physical print validation | Not implemented | No verified strength, filament, print-time, removal-force or surface-damage results |

Support shape names are descriptive prototypes, not claims of mechanical performance. In particular, profile generation does not guarantee complete overhang coverage, support strength, collision-free solid geometry or successful print removal. Reports retain `coverage_certified: false`.

## Quick start

Python 3.10 or newer is required. The core package depends on NumPy.

```sh
python -m venv .venv
```

Activate the environment, then install and inspect the bundled example:

```sh
python -m pip install .
stl-inspect datasets/tetrahedron.stl
```

Useful commands:

```sh
stl-inspect --require-watertight --fail-on-non-manifold --fail-on-degenerate model.stl
stl-inspect --compare original.stl candidate.stl
stl-inspect --section Z 0.5 model.stl
python -m stl_model_inspector.community_library community
```

For the desktop viewer, install the optional VTK dependency and ensure Tk is available in your Python installation:

```sh
python -m pip install '.[desktop]'
stl-inspector-gui
```

On macOS, `run_mac.sh` selects a Python build with Tk where available. On Debian/Ubuntu, install the operating-system Tk package for the Python interpreter in use. A GUI toolkit being importable does not by itself verify rendering on a particular GPU or display server.

## Development

```sh
python -m pip install -e '.[dev]'
python -m unittest discover -s tests -v
```

The core CI matrix covers Python 3.10–3.13 on Linux and selected Python versions on macOS and Windows. The separate Linux desktop job installs VTK and runs rendering tests under Xvfb. A green local test run is not a substitute for a successful hosted workflow; check the Actions page for the actual run results.

To run the synthetic profile sweep (50 geometry settings × 10 parameterized profiles, not real models or print tests):

```sh
PYTHONPATH=src python benchmarks/profile_geometry_sweep.py
```

The stored output is [`benchmarks/profile_geometry_sweep_results.json`](benchmarks/profile_geometry_sweep_results.json).

To run the analytic benchmark:

```sh
PYTHONPATH=src python benchmarks/run.py
```

It uses synthetic geometry. It is not a benchmark of third-party slicers, real-world STL diversity, support strength or physical print outcomes.

## Limits and interpretation

- STL does not define units. The default loader limits are 2 million triangles and 512 MiB; use `STL_INSPECTOR_MAX_FACES` and `STL_INSPECTOR_MAX_BYTES` only when the machine has suitable memory. The topology and detailed-diagnostic face limits default to 600,000 and can be adjusted with `STL_INSPECTOR_TOPOLOGY_MAX_FACES` and `STL_INSPECTOR_DETAILED_MAX_FACES`; increasing them can sharply increase runtime and RAM use.
- ASCII STL parsing accepts case-insensitive facet keywords and requires every `solid` block to close with its own `endsolid`. Binary STL payload length is checked against the declared triangle count; a binary header beginning with `solid` is distinguished from text by full grammar validation, and trailing vendor metadata is ignored.
- Vertex-link topology, detailed triangle intersections and inward-distance diagnostics are bounded. A skipped or unresolved check is not a pass.
- Sampled inward distances are not a certified minimum wall thickness. Sampled surface distances are not exact Hausdorff distances. Signed volume is conditional on edge consistency and does not prove a valid solid.
- Voxel remeshing/reconstruction and thickening are lossy and can alter cavities, dimensions and local detail. Thickening accepts a requested offset but rounds it upward to a bounded grid-cell radius; the report states the nominal grid offset and explicitly marks the operation as non-exact. A candidate is saved separately; source files are not overwritten.
- Support planning samples up to 8,192 area-adaptive candidate contact points by default and may try a bounded set of alternate angled carrier paths when vertical columns are blocked. The coverage result uses up to 16,384 deterministic low-discrepancy barycentric vertical-ray samples by default; it is still an estimate, not an exact contact-area computation or complete-coverage certification. Collision/containment checks use floating-point VTK predicates and finite budgets; an `unknown` result blocks support acceptance rather than being treated as safe.
- The current STL test corpus is small and synthetic. Multi-million-face desktop workflows, unusual real-world exporters and platform-specific rendering still require external validation.

## Community profiles

Profiles are JSON data only; importing them does not run contributor code. The schema is in [`community/schema/profile.schema.json`](community/schema/profile.schema.json). Schema v1 keeps the seven bounded parametric design values and optionally accepts `description`, `license` and `tags`. The `author` field is a display claim when used locally. For new profiles CI checks the author field against the PR login; edits preserve the original author. This is a consistency check, not identity authentication.

Start with [`community/example.json`](community/example.json) and [`community/README.md`](community/README.md). Geometry checks are not mechanical or printability tests.

## Project documents

- [Roadmap](ROADMAP.md)
- [Changelog](CHANGELOG.md)
- [Release checklist](docs/RELEASE_CHECKLIST.md)
- [Starter tasks](docs/STARTER_TASKS.md)
- [Security policy](SECURITY.md)
- [0.25.0 geometric-integrity implementation report](docs/IMPLEMENTATION_REPORT_025.md)
- [0.24.1 implementation report](docs/IMPLEMENTATION_REPORT.md)
- [Development history](docs/DEVELOPMENT_HISTORY.md)

## Author

Ozgun Evren Erturk · [Portfolio and other tools](https://ozgunevrenerturk.com/)

## License

Released under the MIT License. Copyright (c) 2026 Ozgun Evren Erturk. See [LICENSE](LICENSE).

### Split (0.26.0)
Open a closed mesh, choose Split, select Plane, Fit build volume or Scale, and generate numbered STL files in a new folder. Units are unspecified STL units. Cuts are axis aligned; validation checks topology and volume, not physical printability. Complex multi-axis recursive cuts can still fail; no connector sockets, preview or arbitrary cutting plane yet.

## Create (0.27.0)
Open Create without an STL, choose a local image, select relief, lithophane or shade, set millimetre dimensions and export a new STL. Shade is an open-ended variable-thickness cylinder, not an optical shadow projector. Height zero follows image aspect ratio. Pillow is required for image loading. No thermal or electrical safety validation.

### Create tools (0.28)
Choose SVG (polygon, rectangle, circle only; no paths or transforms), a local TTF/OTF font for text, or an image for a dark silhouette cookie cutter. Width sets the silhouette scale; Height sets extrusion depth (zero uses defaults); Minimum thickness sets cutter wall. Stamp relief is an image relief candidate, not a mirrored or validated stamp. Text is rasterized and disconnected letters remain separate solids. No food-contact or print certification.

### Convert / Combine
Desktop Convert panel reads STL, OBJ, PLY and a limited 3MF subset and writes new geometry-only files. Materials and scene data are not preserved. Combine concatenates triangles, not Boolean union.

### 0.30 experimental tools
- Fit build volume retries alternative axis orders; complex cuts can still fail safely.
- Optimize > Hollow creates a sealed voxel cavity. Not suitable for resin printing without appropriate drainage; nominal wall thickness is approximate.
- Convert supports a single untransformed 3MF mesh in the standard model path; exports interpret coordinates as millimetres. No materials, components or scene transforms.
- Connectors, true shadow projection, full SVG, Boolean union and Voronoi remain open development tasks.

### Browser utilities (31)
Open `web/index.html` locally for the print cost calculator and six-axis bounding-box fit checker. No server or uploads needed. These are arithmetic utilities, not browser ports of the mesh engine. See `docs/community/CONTRIBUTION_TASKS.md` for proposed contribution tasks. Public deployment and licensing remain pending.

### 0.33.0 experimental additions
Create supports cubic and gyroid lattice (width = XY size, height = Z size, minimum thickness = radius parameter, maximum thickness = pitch). SVG filled paths support curve flattening and fill rules; transforms and styling remain unsupported. 3MF import flattens nested core components and build transforms into millimetre geometry; export remains single mesh. No material or scene preservation. Connectors and general mesh repair remain pending.

### 0.34.0 experimental additions
- Split → Pin joint / Magnet pockets: select axis and plane percentage, enter radius, depth, clearance in the XYZ field (source units). One central circular connector; voxel reconstruction changes the entire part surface. Clearance must be at least one grid cell. Physical fit, strength and exact dimensions are not validated. Use ordinary Plane for geometry-preserving splits.
- Optimize → Advanced hole repair: maximum hole radius and sampled deviation limit; rejects candidates without closed positive manifold topology. Not a general self-intersection or nonmanifold repair algorithm.
- Existing SVG, 3MF and lattice limitations remain unchanged.
