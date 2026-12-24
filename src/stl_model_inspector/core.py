"""Read-only triangle inspection; topology uses explicit grid quantization."""
import struct
from pathlib import Path
import os
import numpy as np
from .geometry import intersection_candidates, sampled_thickness, accelerated_inward_distance
from .advanced import topology, triangle_set_comparison

MAX_FACES = int(os.environ.get("STL_INSPECTOR_MAX_FACES", "2000000"))
MAX_BYTES = int(os.environ.get("STL_INSPECTOR_MAX_BYTES", str(512 * 1024**2)))
MAX_TOPOLOGY_FACES = int(os.environ.get("STL_INSPECTOR_TOPOLOGY_MAX_FACES", "600000"))
MAX_DETAILED_FACES = int(os.environ.get("STL_INSPECTOR_DETAILED_MAX_FACES", "600000"))
if min(MAX_FACES, MAX_BYTES, MAX_TOPOLOGY_FACES, MAX_DETAILED_FACES) < 1:
    raise RuntimeError("STL_INSPECTOR limits must be positive integers")


def _load_ascii_stl(data):
    """Parse ASCII STL with a balanced SOLID/ENDSOLID state machine.

    Keywords are case-insensitive, blank lines are ignored, and a file may
    contain multiple complete solid blocks. Names on SOLID/ENDSOLID records
    are metadata and are intentionally not interpreted.
    """
    # Only SOLID names may contain non-ASCII text (for example "Parça"). They are
    # metadata, so unknown encodings are tolerated; the grammar stays strict.
    text = data.decode("utf-8-sig", errors="replace")
    if "\0" in text:
        raise ValueError("Input is neither a valid binary STL nor ASCII STL")

    lines = [
        (number, line.strip().split())
        for number, line in enumerate(text.splitlines(), start=1)
        if line.strip()
    ]
    if not lines:
        raise ValueError("Empty STL file")

    faces = []
    in_solid = False
    saw_solid = False
    completed_solids = 0

    def malformed(number, message):
        raise ValueError(f"Malformed ASCII STL at line {number}: {message}")

    i = 0
    while i < len(lines):
        number, tokens = lines[i]
        keyword = tokens[0].casefold()

        if keyword == "solid":
            if in_solid:
                malformed(number, "nested SOLID before ENDSOLID")
            in_solid = True
            saw_solid = True
            i += 1
            continue

        if keyword == "endsolid":
            if not in_solid:
                malformed(number, "ENDSOLID without an open SOLID block")
            in_solid = False
            completed_solids += 1
            i += 1
            continue

        if keyword != "facet" or len(tokens) != 5 or tokens[1].casefold() != "normal":
            malformed(number, "expected SOLID, FACET NORMAL, or ENDSOLID")
        if not in_solid:
            malformed(number, "FACET outside a SOLID block")

        try:
            normal = np.asarray([float(value) for value in tokens[2:5]], dtype=float)
        except ValueError:
            malformed(number, "invalid facet normal")
        if not np.isfinite(normal).all():
            malformed(number, "non-finite facet normal")
        i += 1

        if i >= len(lines):
            malformed(number, "missing OUTER LOOP")
        line_no, tokens = lines[i]
        if len(tokens) != 2 or tokens[0].casefold() != "outer" or tokens[1].casefold() != "loop":
            malformed(line_no, "expected OUTER LOOP")
        i += 1

        vertices = []
        for _ in range(3):
            if i >= len(lines):
                malformed(number, "incomplete facet; expected three vertices")
            line_no, tokens = lines[i]
            if len(tokens) != 4 or tokens[0].casefold() != "vertex":
                malformed(line_no, "expected VERTEX x y z")
            try:
                vertex = [float(value) for value in tokens[1:4]]
            except ValueError:
                malformed(line_no, "invalid vertex coordinate")
            if not np.isfinite(vertex).all():
                malformed(line_no, "non-finite vertex coordinate")
            vertices.append(vertex)
            i += 1

        for expected in ("endloop", "endfacet"):
            if i >= len(lines):
                malformed(number, f"missing {expected.upper()}")
            line_no, tokens = lines[i]
            if len(tokens) != 1 or tokens[0].casefold() != expected:
                malformed(line_no, f"expected {expected.upper()}")
            i += 1

        faces.append(vertices)
        if len(faces) > MAX_FACES:
            raise ValueError(f"Triangle count exceeds configured limit {MAX_FACES:,}")

    if not saw_solid:
        raise ValueError("ASCII STL must begin with a SOLID record")
    if in_solid:
        raise ValueError("ASCII STL has an unclosed SOLID block: missing ENDSOLID")
    if completed_solids == 0:
        raise ValueError("ASCII STL contains no completed SOLID block")
    if not faces:
        raise ValueError("ASCII STL contains no facets")
    return np.asarray(faces, dtype=float)


def _binary_stl_records(path, count):
    dtype = np.dtype([
        ("normal", "<f4", 3),
        ("vertices", "<f4", (3, 3)),
        ("attribute", "<u2"),
    ])
    vertices = np.memmap(path, dtype=dtype, mode="r", offset=84, shape=(count,))["vertices"].astype(float)
    if not np.isfinite(vertices).all():
        raise ValueError("Binary STL contains non-finite vertex coordinates")
    return vertices


def load_stl(path):
    """Load ASCII or binary STL, including binary files whose header starts SOLID.

    The binary triangle count and 50-byte record structure are authoritative.
    Trailing vendor metadata is tolerated after a complete payload; truncated
    records are rejected. A SOLID-prefixed binary header is distinguished from
    ASCII by parsing the complete ASCII grammar before falling back to records.
    """
    path = Path(path)
    size = path.stat().st_size
    if size > MAX_BYTES:
        raise ValueError(f"STL exceeds configured {MAX_BYTES:,} byte limit")
    if size < 1:
        raise ValueError("Empty STL file")

    with path.open("rb") as stream:
        header = stream.read(84)

    starts_solid = header.removeprefix(b"\xef\xbb\xbf").lstrip()[:5].lower() == b"solid"
    binary_count = None
    expected_size = None
    if len(header) >= 84:
        binary_count = struct.unpack_from("<I", header, 80)[0]
        expected_size = 84 + 50 * binary_count

    # If the file looks like ASCII, validate the complete grammar first. A
    # malformed text file must not be reinterpreted as binary just because four
    # text bytes at offset 80 happen to decode to a small triangle count.
    ascii_error = None
    if starts_solid:
        with path.open("rb") as stream:
            data = stream.read()
        try:
            return _load_ascii_stl(data)
        except ValueError as exc:
            ascii_error = exc

        header_is_text = all(byte in (9, 10, 13) or (byte >= 32 and byte != 127) for byte in header)
        binary_header = (
            len(header) >= 84
            and binary_count is not None
            and binary_count > 0
            and not header_is_text
        )
        if binary_header and binary_count > MAX_FACES:
            raise ValueError(
                f"Triangle count {binary_count:,} outside supported range 1–{MAX_FACES:,}"
            )
        if binary_header and expected_size is not None and expected_size > size:
            raise ValueError(
                f"Truncated binary STL: expected {expected_size:,} bytes, found {size:,}"
            ) from ascii_error
        if binary_header and expected_size is not None and expected_size <= size:
            return _binary_stl_records(path, binary_count)
        raise ValueError(f"Malformed or unsupported STL: {ascii_error}") from ascii_error

    if len(header) >= 84:
        if binary_count and binary_count > MAX_FACES:
            raise ValueError(
                f"Triangle count {binary_count:,} outside supported range 1–{MAX_FACES:,}"
            )
        if binary_count and expected_size is not None and expected_size > size:
            raise ValueError(
                f"Truncated binary STL: expected {expected_size:,} bytes, found {size:,}"
            )
        if binary_count and expected_size is not None and expected_size <= size:
            return _binary_stl_records(path, binary_count)

    with path.open("rb") as stream:
        data = stream.read()
    try:
        return _load_ascii_stl(data)
    except ValueError as exc:
        raise ValueError(f"Malformed or unsupported STL: {exc}") from exc


def inspect(triangles, tolerance=1e-5, *, detailed=False, thickness_threshold=None, thickness_samples=8192, topology_only=False):
    if not isinstance(thickness_samples,int) or thickness_samples<1: raise ValueError('Invalid ray budget')
    if thickness_threshold is not None and (not np.isfinite(thickness_threshold) or thickness_threshold<=0): raise ValueError('Invalid thickness threshold')
    t = np.asarray(triangles, dtype=float)
    if t.ndim!=3 or t.shape[1:]!=(3,3) or not 0<len(t)<=MAX_FACES:
        raise ValueError(f'Expected 1–{MAX_FACES:,} triangles of shape (N,3,3)')
    if not np.isfinite(tolerance) or tolerance<=0:
        raise ValueError('Tolerance must be positive and finite')
    finite = np.isfinite(t).all(axis=(1,2))
    ids = np.flatnonzero(finite)
    valid = t[finite]
    if not len(valid):
        raise ValueError('No finite triangles')
    origin = valid.reshape(-1,3).min(axis=0)
    q = (valid-origin)/tolerance
    if not np.isfinite(q).all() or q.max()>2**52:
        raise ValueError('Coordinate range exceeds quantization precision')
    _, inverse = np.unique(np.rint(q).astype(np.int64).reshape(-1,3),axis=0,return_inverse=True)
    v = inverse.reshape(-1,3)
    cross = np.cross(valid[:,1]-valid[:,0],valid[:,2]-valid[:,0])
    area = np.linalg.norm(cross,axis=1)/2
    if not np.isfinite(area).all():
        raise ValueError('Area overflow')
    deg = (area<=tolerance**2) | (v[:,0]==v[:,1]) | (v[:,1]==v[:,2]) | (v[:,2]==v[:,0])
    face_ids = ids[~deg]
    faces = v[~deg]
    n = len(faces)
    issues = {'invalid_faces': np.flatnonzero(~finite).tolist(), 'degenerate_faces': ids[deg].tolist(), 'duplicate_faces': []}
    counts = dict(boundary_edges=0, non_manifold_edges=0, winding_conflict_edges=0)
    for name in counts: issues[name[:-6]+'_faces'] = []
    components = 0
    if n:
        _, first = np.unique(np.sort(faces, axis=1), axis=0, return_index=True)
        duplicate = np.ones(n, dtype=bool); duplicate[first] = False
        issues['duplicate_faces'] = face_ids[duplicate].tolist()
        x = faces.ravel(); y = faces[:, [1,2,0]].ravel()
        direction = x < y
        lo, hi = np.minimum(x,y), np.maximum(x,y)
        order = np.lexsort((hi,lo))
        lo, hi = lo[order], hi[order]
        starts = np.r_[0, np.flatnonzero((lo[1:] != lo[:-1]) | (hi[1:] != hi[:-1]))+1]
        lengths = np.diff(np.r_[starts, len(order)])
        owner = order // 3
        same = np.zeros(len(starts), dtype=bool)
        pair = starts[lengths == 2]
        same[lengths == 2] = direction[order[pair]] == direction[order[pair+1]]
        for name, mask in [('boundary',lengths==1),('non_manifold',lengths>2),('winding_conflict',same)]:
            counts[name+'_edges'] = int(mask.sum())
            issues[name+'_faces'] = face_ids[np.unique(owner[np.repeat(mask,lengths)])].tolist()
        # Union adjacent owners in each edge group; no per-edge Python objects.
        parent = list(range(n)); rank = bytearray(n)
        def root(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]; i = parent[i]
            return i
        join = np.ones(len(owner)-1, dtype=bool); join[starts[1:]-1] = False
        components = n
        for a,b in zip(owner[:-1][join].tolist(), owner[1:][join].tolist()):
            a,b = root(a),root(b)
            if a != b:
                if rank[a] < rank[b]: a,b = b,a
                parent[b] = a
                if rank[a] == rank[b]: rank[a] += 1
                components -= 1
    closed = bool(n) and not any(counts.values()) and not any(issues.values())
    # Edge closure is not proof of vertex manifoldness or intersection-free geometry.
    signed=None
    if closed:
        p=valid-origin
        signed=float(np.einsum('ij,ij->i',p[:,0],np.cross(p[:,1],p[:,2])).sum()/6)
        if not np.isfinite(signed): raise ValueError('Volume overflow')
    report = {'triangle_count':len(t),'units':'unspecified STL units','tolerance':float(tolerance),'bounds_min':origin.tolist(),'bounds_max':valid.reshape(-1,3).max(axis=0).tolist(),'surface_area':float(area.sum()),'edge_connected_components':components,'closed_consistent_edges':closed,'signed_volume_candidate':signed,'issues':issues,**counts,'not_checked':['self_intersections','wall_thickness','vertex_manifoldness','component_orientation','physical_printability']}
    topology_limit = MAX_TOPOLOGY_FACES if detailed or topology_only else min(100000, MAX_TOPOLOGY_FACES)
    if n and n <= topology_limit and not issues['duplicate_faces']:
        result = topology(faces, face_ids, valid[~deg], origin, limit=topology_limit)
        report['non_manifold_vertices'], report['issues']['non_manifold_vertex_faces'], report['component_signed_orientation'] = result
        report['not_checked'].remove('vertex_manifoldness')
        report['not_checked'].remove('component_orientation')
    else:
        report['advanced_topology_status'] = 'skipped: no usable faces, duplicate faces, or above selected topology limit'
    if detailed and n:
        if n <= MAX_DETAILED_FACES:
            pairs, checked, unresolved, complete = intersection_candidates(valid[~deg], face_ids, tolerance, budget=1000000)
            report['transverse_intersection_diagnostics'] = dict(pairs=pairs, candidate_pairs_checked=checked, unresolved_pairs=unresolved, broadphase_completed=complete, method="transverse interior hits and positive-area coplanar overlap; other contacts unresolved")
            report['issues']['transverse_intersection_faces'] = sorted({i for pair in pairs for i in pair})
        else:
            report['transverse_intersection_status'] = f'skipped: more than {MAX_DETAILED_FACES:,} usable faces'
        if closed and signed is not None and signed > 0 and n <= MAX_DETAILED_FACES:
            try:
                report['sampled_inward_distance'] = accelerated_inward_distance(valid[~deg], tolerance, thickness_samples, threshold=thickness_threshold)
                thickness=report['sampled_inward_distance']
                for record in ([thickness['minimum_sample']] if thickness['minimum_sample'] else []) + thickness['thin_sampled_faces']:
                    # Minimum and thin records may share the same dictionary.
                    if 'usable_face_id' not in record:
                        record['usable_face_id']=record['face_id']; record['face_id']=int(face_ids[record['face_id']])
            except ImportError:
                report['sampled_inward_distance'] = sampled_thickness(valid[~deg], tolerance)
                report['sampled_inward_distance'].update({
                    'status': 'legacy fallback: VTK unavailable; threshold and custom ray budget not applied',
                    'threshold': None,
                    'minimum_sample': None,
                    'thin_sampled_faces': [],
                    'ray_count': report['sampled_inward_distance']['sample_count'],
                    'ray_hit_count': report['sampled_inward_distance']['hit_count'],
                    'certified': False,
                })
    return report


def compare(a,b,tolerance=1e-5):
    """Compare reports, not geometric equivalence or surface distance."""
    x,y=inspect(a,tolerance),inspect(b,tolerance)
    return {'first':x,'second':y,'triangle_count_delta':y['triangle_count']-x['triangle_count'],'surface_area_delta':y['surface_area']-x['surface_area'],'comparison_kind':'summary_and_quantized_triangle_multiset','quantized_triangle_multiset_equal':triangle_set_comparison(np.asarray(a),np.asarray(b),tolerance)}
