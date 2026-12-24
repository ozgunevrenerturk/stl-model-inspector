> History of product decisions. The current rules are in [PRODUCT_RULES.md](PRODUCT_RULES.md).

# Product constitution
Read-only local STL inspection, reproducible diagnostics and developer integration. Not CAD, repair, slicing, CAM, rendering or manufacturing certification. Preserve source bytes, report unknowns, never silently repair or assume STL units. One Python analysis engine for API, CLI and future GUI. No accounts, network, ads or telemetry. Simple open/analyze/report workflow; advanced thresholds optional. Keep GcoWorks, Formaxis and SurfaceLab proprietary implementations separate. No public release before ownership, dependency license, IP and active application review. Author identity: Ozgun Evren Erturk.

Version 03: full topology analysis is independent of bounded preview. Resource limits must be explicit; never claim physical printability or unchecked geometry. Default 2 million faces and 512 MiB; larger overrides are unvalidated. No public publication authorized by this source release.

Version 04: render all finite faces through a separate VTK visualization layer, never modify or substitute the analysis engine. Hardware acceleration is platform-dependent. Explicit zoom, orbit, pan and fit controls; no silent sampling.

Version 05: preserve full finite-face rendering and unchanged core. Prepare initial preview in worker, reuse capture, report measured stages. Cancellation is cooperative between stages, not inside core or render. No claim of native direct rendering.

Version 06: preserve the analysis engine and all finite faces. Section is a visual clipping plane, not a geometric measurement. Selected batch previews prepare in a worker. The Tk framebuffer remains until a direct surface can be validated. Never describe untested platform behavior as verified.

Version 07: bounded vertex-link topology and per-component signed orientation diagnostics; signs do not establish cavity semantics or physical validity. Triangle multiset comparison is quantized and ignores winding; it is not surface equivalence. Preserve the existing edge closure and volume candidate semantics. Advanced topology is skipped above 100000 usable faces or with duplicates; report this explicitly.

Version 08: optional detailed diagnostics extend topology to 600000 usable faces; bounded transverse intersection candidates and sampled inward distances are not exhaustive intersection or wall-thickness validation. Keep unknowns explicit. Section segment lengths are not closed contour perimeter. No automatic repair.

Version 09: optional VTK sampled bidirectional surface distances and section loop diagnostics are not certified equivalence or material area. Keep previous bounded intersection and thickness limitations explicit. No public release.

Version 09a: selective VTK rendering imports and separate viewer import/mesh timings; spatially accelerated sampled inward distances remain estimates, not wall-thickness certification. Preserve bounded intersection and topology semantics. No public release.

Version 09b: positive-area coplanar triangle overlap is included in bounded intersection diagnostics. Legacy report key retained for compatibility; no exhaustive self-intersection or physical validity claim.

Version 09c: native spatial candidate index when VTK is available, bounded at 600000 usable faces and 1000000 tested pairs. Unknown contacts and budget exhaustion remain explicit. Sampled inward distance up to 8192 centroid rays with coverage and percentiles, not minimum thickness certification. Retain framebuffer and NumPy buffers for shallow VTK transfer; no macOS speed claim. Report summaries retain complete export data.

Version 09d: preload rendering imports in worker, keep render objects on GUI thread; report preload separately. Bounded off-centre inward rays supplement centroid probes when budget permits; not certified thickness. Preserve existing report keys and full geometry. No public release.

Version 09e: reserve off-centre ray budget, spatial/area stratification and first-boundary orientation checks. Report sampled thin face locations with optional threshold; never certify minimum thickness. No change to other geometry or renderer. No public release.

Version 09f: bounded planar even-odd area for non-touching simple section loops; not certified material area. Preserve legacy contour_area unknown. Surface comparison reports sampled worst location and percentile, not certified equivalence. No public release.

Version 09g: reject plane-separated intersection candidates, validate thickness options, preserve original face IDs, expose threshold and detailed comparison in desktop. Preserve framebuffer and bounded diagnostics; no public release or native rendering claim.

Version 10: feature freeze of 09g. No algorithm or GUI changes. Version metadata and launcher environment updated; public release remains blocked pending review.

Version 11: compact desktop layout only; preserve analysis and report semantics, unknowns, full finite-face preview and local read-only scope.

Version 12: publication preparation only. Preserve version 11 algorithms and GUI. Community documents are drafts until the owner clears public release and licensing. Do not imply external contributors, endorsements or completed platform tests.

Version 13: opt-in CLI validation and composite Action reuse the existing engine. Edge closure is not physical validity. Benchmark expectations are analytic, with Python traced allocation peaks, not process RSS. Reanalysis reuses the existing GUI workflow. Public release remains blocked.

Version 14: compact light UI, rounded keyboard-operable action controls; preserve analysis engine and existing workflows. Public release remains blocked.

Version 15: owner-approved scope change supersedes read-only/no-repair restrictions above. Inspection remains read-only; explicit repair produces a separate candidate file, never overwrites existing files. Preserve analysis engine, report remaining defects, no manufacturing certification. No proprietary GcoWorks code. No public release authorized.

Version 16: explicit bounded VTK hole filling, topology-preserving decimation, smoothing and voxel reconstruction candidates. Reconstruction is lossy and may change cavities and thin features; edge closure is not physical watertightness. Preserve original files, report sampled deviation, reject reconstruction with detected edge defects. No slicer or proprietary code; public release remains blocked.

Version 17: explicit six-axis orientation candidates, bounded separate support-column geometry, and global voxel expansion candidates. No slicer, no automatic print certification, no guaranteed local wall thickness. Support columns are separate STL geometry and conservative sampled candidates, not complete supports. Preserve source files and existing analysis engine.

Version 18: experimental support profiles share the existing conservative column planner. Normal, snap-neck and hollow hexagonal cell are closed individual supports; tree and cathedral labels denote single-stem profile prototypes only, not branching or arch networks. No physical strength, coverage or printability certification. Preserve source files and analysis engine.

Version 19: adds bounded closed corrugated, faceted, ribbed, wave and mixed wall profiles. The gyroid label is a wave-inspired shell, not a TPMS gyroid; hybrid is a mixed shell, not adaptive selection. Tree and cathedral remain single-stem prototypes. No physical certification or public release.

Version 20: geometric profile benchmark, explicit candidate accounting, profile selector and experimental height-based automatic profile choice. Auto is not a mechanical optimizer. Existing single-stem and wave-shell limitations remain. No public release or physical certification.

Version 21: conservative planar simple-loop repair (bounded by edge count), single closed shell orientation correction, and explicit watertight reconstruction candidate using the existing voxel engine. Reject unknown vertex manifoldness in watertight mode; optional sampled deviation limit is not a certified bound. Preserve all support profiles and source files. No physical certification or public release.

Version 22: bounded data-only parametric hollow support designer with explicit STL export and projected wireframe preview. Existing planner and experimental profiles unchanged. No physical certification or public release.

Version 22a: preserve legacy profiles and add explicitly experimental implicit network modes, bounded TPMS sheet geometry, custom profile placement and region-limited voxel expansion. Conservative bounding-box rejection is not exact collision detection; sampled target acceptance is not surface coverage. No physical certification or public release.

Version 22b: retain conservative AABB rejection and add bounded VTK triangle surface intersection diagnostics and sampled downward centroid rays. Unknown budgets remain unknown; no containment or print certification. Spiral and diamond are twisted hollow polygon profiles. Designer drag rotates a projected wireframe, not a native renderer. Remove the separate 200k input cap, retaining global face and candidate budgets; large-model performance not certified. No public release.

Version 22c: reconstruction rejects unknown vertex manifoldness and nonpositive volume; local-thicken explicitly reports exterior preservation false. Bounded surface collision plus bidirectional VTK containment is numerical, not exact certification. No public release.

Version 22d: model-aligned blue support actor in existing VTK scene, explicit regeneration, visibility and model opacity, separate STL export. No new planner or physical certification. Standalone designer remains available without a model. No public release.

Version 22e: docked support panel and explicit repair/rebuild copy workflow; original source never overwritten. Voxel rebuild is lossy and opt-in. Existing support planner remains conservative. No physical certification or public release.

Version 22f: use one in-window operation parameter form, no private Tk modal API. Local rotating diagnostic log, visible version, explicit sampled deviation input. Preserve geometry engines and source files. No public release or macOS verification claim.

Version 22f1: AABB overlap triggers bounded triangle checks with a reused spatial index. Reconstruction may request topology-only validation up to 600000 faces. Coverage remains sampled; no physical certification or public release.

Version 22f2: spatially interleaved bounded support candidates, smoothing passband, exported candidate history and data-only community JSON profiles. No executable plugin loading. No physical certification or public release.

Version 23: local community catalog uses existing data-only profile schema and geometry engine. Contributor identity is self-declared, not verified. No automatic executable plugin loading, network, physical certification or public release. Existing model operations remain unchanged.

Version 24: reproducible geometric profile trials and physical experiment protocol. Retain failures and unknowns; no fabricated physical measurements or public release authorization. Existing geometry and UI remain unchanged.


Version 24.1: improve ASCII and binary STL input compatibility, isolate optional Tk/VTK imports from core tests, replace support candidate full-mesh rescans with a reusable spatial locator, add deterministic area-weighted sampled coverage, and introduce bounded support candidate configuration. Community profile metadata and pull-request author checks are tightened. These remain experimental diagnostics and candidate generators; physical printability and license/publication approval are still not established.

Version 25a (0.25.1): release candidate; preserve geometry and UI, fix launcher and community attribution checks. No physical certification or publication until ownership, license and active application review.

Version 26: owner-approved explicit planar splitting and scaling candidates using existing VTK mesh adapters. Numbered separate exports; preserve original files. Build-volume splitting is bounded and may reject valid inputs. No connectors or physical certification. No public release before existing review gates.

Version 27: explicit local image-to-STL relief, flat lithophane and variable-thickness cylindrical shade candidates. Dimensions in mm; no optical shadow projection, electrical or thermal safety certification. Pillow is an optional desktop dependency. Preserve all previous modules and source files. Publication gates unchanged.

Version 28: local SVG primitive subset extrusion, raster font silhouettes, outline cutters and relief stamp candidates within existing Create workflow. Explicit unsupported SVG rejection; no full SVG rendering, food-contact certification or physical validation. Shapely desktop dependency; preserve previous engines and publication gates.

Version 29: local geometry-only STL/OBJ/PLY conversion and mesh concatenation. Concatenation is not Boolean union. Preserve existing files and prior engines. No public release authorized; hollow, Voronoi, 3MF and web tools remain pending.

Version 30: bounded alternative axis ordering for validated build-volume splits; voxel hollowing creates sealed cavities, not exact wall offsets or drain holes. Geometry-only single-mesh 3MF subset; export explicitly assumes millimetres. Preserve all prior tools. Unsupported algorithms remain community tasks, not advertised as implemented. Publication gates unchanged.

Version 31: compact two-row desktop toolbar and local community catalog filtering. Static browser calculators are separate arithmetic utilities, not a second mesh engine. No uploads, analytics or network dependencies; public deployment remains gated. Preserve all geometry and existing operations.

Version 32: alpha release preparation only. Preserve geometry and desktop behavior. Community tasks are proposed, not external contributions. Public release remains gated by owner license approval, rights and active application review, and release verification. No claim of physical certification or hosted CI success.

Version 33: bounded SVG path contour flattening, geometry-only core 3MF scene import with nested transforms, and standalone cubic/gyroid lattice candidates. No structural certification, full SVG rendering, scene-preserving export, connector or general repair completion. FontTools desktop dependency. Publication gates unchanged.

Version 34: experimental central circular pin joints and paired magnet pockets on planar splits, using bounded voxel reconstruction; dimensions and fit approximate, no physical certification. Advanced hole repair uses existing VTK fill and sampled deviation with closed positive manifold topology gate. Preserve original files and all previous tools. Publication gates unchanged.
