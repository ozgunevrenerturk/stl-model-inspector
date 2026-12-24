"""Explicit candidate repair; never overwrite source or certify printability."""
from pathlib import Path
import os
import struct
import tempfile
import numpy as np
from ._files import publish_new
from .core import inspect, MAX_FACES


def _orient_disjoint_closed_components(vertices, faces, tolerance):
    """Orient independent, AABB-disjoint closed shells to positive volume.

    Overlapping component bounds are deliberately left unchanged because a
    nested shell may represent a cavity and requires containment semantics.
    """
    edge_owners = {}
    for face_index, face in enumerate(faces):
        for a, b in zip(face, np.roll(face, -1)):
            a, b = int(a), int(b)
            edge_owners.setdefault(tuple(sorted((a, b))), []).append(face_index)

    adjacency = [[] for _ in faces]
    for owners in edge_owners.values():
        if len(owners) == 2:
            first, second = owners
            adjacency[first].append(second)
            adjacency[second].append(first)

    components = []
    visited = set()
    for start in range(len(faces)):
        if start in visited:
            continue
        stack = [start]
        visited.add(start)
        group = []
        while stack:
            current = stack.pop()
            group.append(current)
            for neighbor in adjacency[current]:
                if neighbor not in visited:
                    visited.add(neighbor)
                    stack.append(neighbor)
        components.append(np.asarray(group, dtype=int))

    component_ids = np.empty(len(faces), dtype=int)
    for component_id, group in enumerate(components):
        component_ids[group] = component_id

    closed = [True] * len(components)
    for owners in edge_owners.values():
        owner_components = {int(component_ids[owner]) for owner in owners}
        if len(owners) != 2 or len(owner_components) != 1:
            for component_id in owner_components:
                closed[component_id] = False

    bounds = []
    volumes = []
    for component_id, group in enumerate(components):
        tri = vertices[faces[group]]
        points = tri.reshape(-1, 3)
        bounds.append((points.min(axis=0), points.max(axis=0)))
        shifted = tri - tri[0, 0]
        volume = float(
            np.einsum(
                "ij,ij->i",
                shifted[:, 0],
                np.cross(shifted[:, 1], shifted[:, 2]),
            ).sum() / 6
        )
        volumes.append(volume)

    pairwise_disjoint_bounds = True
    for first in range(len(bounds)):
        for second in range(first + 1, len(bounds)):
            lo_a, hi_a = bounds[first]
            lo_b, hi_b = bounds[second]
            separated = np.any((hi_a < lo_b - tolerance) | (hi_b < lo_a - tolerance))
            if not separated:
                pairwise_disjoint_bounds = False
                break
        if not pairwise_disjoint_bounds:
            break

    flipped_components = []
    if pairwise_disjoint_bounds and all(closed):
        for component_id, (group, volume) in enumerate(zip(components, volumes)):
            if volume < 0:
                faces[group] = faces[group][:, ::-1]
                flipped_components.append(component_id)
        status = "independent_disjoint_shells_oriented_positive"
    elif len(components) == 1 and all(closed):
        # The single-shell case has no nesting ambiguity.
        if volumes[0] < 0:
            faces[components[0]] = faces[components[0]][:, ::-1]
            flipped_components.append(0)
        status = "single_shell_oriented_positive"
    elif len(components) > 1:
        status = "overlapping_or_nested_component_bounds_preserved"
    else:
        status = "open_or_non_manifold_components_preserved"

    return faces, {
        "component_count": len(components),
        "component_closed": closed,
        "component_signed_volumes_before": volumes,
        "flipped_components": flipped_components,
        "status": status,
    }


def _boundary_loops(vertices, faces, edges):
    """Trace each hole rim as a vertex loop; return loops and unusable edge runs.

    Holes that touch at a single vertex share it. There the rim continues along
    the sharpest turn towards the hole, which keeps neighbouring holes apart.
    """
    rim=[(i,a,b) for owners in edges.values() if len(owners)==1 for i,a,b in owners]
    outgoing={}; incoming={}
    for k,(_,a,b) in enumerate(rim): outgoing.setdefault(a,[]).append(k); incoming.setdefault(b,[]).append(k)
    following={}
    for v,arrivals in incoming.items():
        free=list(outgoing.get(v,[]))
        if len(free)!=len(arrivals): continue
        if len(free)==1: following[arrivals[0]]=free[0]; continue
        turns=[]
        for k in arrivals:
            i,a,b=rim[k]; corner=vertices[faces[i]]; normal=np.cross(corner[1]-corner[0],corner[2]-corner[0]); normal/=max(np.linalg.norm(normal),1e-300)
            d=vertices[b]-vertices[a]
            for m in free:
                e=vertices[rim[m][2]]-vertices[v]
                turns.append((float(np.arctan2(normal@np.cross(d,e),d@e)),k,m))
        left=set(free)
        for _,k,m in sorted(turns):
            if k not in following and m in left: following[k]=m; left.remove(m)
    loops=[]; rejected=0; seen=set()
    for start in range(len(rim)):
        if start in seen: continue
        path=[]; k=start
        while k is not None and k not in seen: seen.add(k); path.append(rim[k][1]); k=following.get(k)
        if k!=start: rejected+=1; continue
        # A rim that still passes one vertex twice is split into simple loops.
        stack=[]
        for v in path:
            if v in stack:
                at=stack.index(v); loops.append(stack[at:]); del stack[at:]
            stack.append(v)
        if stack: loops.append(stack)
    return loops,rejected


def repair(triangles, tolerance=1e-5, *, fill_holes=True, max_hole_edges=64, curved=False):
    t=np.asarray(triangles,dtype=float)
    before=inspect(t,tolerance)
    removed=set(sum((before['issues'][k] for k in ('invalid_faces','degenerate_faces','duplicate_faces')),[]))
    t=t[[i not in removed for i in range(len(t))]].copy()
    if not len(t): raise ValueError('No usable faces remain')
    # Weld using the same grid as inspection, retaining representative coordinates.
    flat=t.reshape(-1,3); q=np.rint((flat-np.asarray(before["bounds_min"]))/tolerance).astype(np.int64)
    _,first,inv=np.unique(q,axis=0,return_index=True,return_inverse=True)
    vertices=flat[first]; faces=inv.reshape(-1,3).copy()
    def edges():
        e={}
        for i,f in enumerate(faces):
            for a,b in zip(f,np.roll(f,-1)):
                a,b=int(a),int(b); e.setdefault(tuple(sorted((a,b))),[]).append((i,a,b))
        return e
    e=edges(); adj=[[] for _ in faces]
    for owners in e.values():
        if len(owners)==2:
            (i,a,b),(j,c,d)=owners; flip=a==c
            adj[i].append((j,flip)); adj[j].append((i,flip))
    signs={}; conflicts=0
    for i in range(len(faces)):
        if i in signs: continue
        signs[i]=False; stack=[i]; group=[]; conflict=False
        while stack:
            j=stack.pop(); group.append(j)
            for k,f in adj[j]:
                wanted=signs[j]^f
                if k not in signs: signs[k]=wanted; stack.append(k)
                elif signs[k]!=wanted: conflict=True
        if conflict:
            conflicts+=1
            for j in group: signs[j]=False
    flipped=[i for i,v in signs.items() if v]; faces[flipped]=faces[flipped][:,::-1]
    # Fill only simple, isolated, planar directed boundary loops.
    filled=0; triangular=0; rejected=0
    if fill_holes and max_hole_edges>=3:
        from .holefill import triangulate_curved, triangulate_loop
        added=[]; known=edges(); taken=set(known)
        loops,rejected=_boundary_loops(vertices,faces,known)
        for loop in loops:
            cap=triangulate_loop(vertices,loop[::-1],tolerance) if 3<=len(loop)<=max_hole_edges else None
            if cap is None and curved and 3<=len(loop)<=max_hole_edges: cap=triangulate_curved(vertices,loop[::-1],taken)
            if cap is None: rejected+=1; continue
            taken.update(tuple(sorted((int(f[k]),int(f[(k+1)%3])))) for f in cap for k in range(3))
            added.extend(cap); filled+=1; triangular+=len(loop)==3
        if added: faces=np.concatenate((faces,np.asarray(added)))
    candidate=vertices[faces]
    after=inspect(candidate,tolerance)
    # Welding can collapse previously usable faces; remove them explicitly.
    bad=set(sum((after['issues'][k] for k in ('degenerate_faces','duplicate_faces')),[]))
    if bad:
        candidate=candidate[[i not in bad for i in range(len(candidate))]]
        after=inspect(candidate,tolerance)
    # Orient disjoint closed shells independently. If component bounds overlap,
    # preserve their winding because nested shells may encode cavity semantics.
    unique_vertices, inverse = np.unique(
        candidate.reshape(-1, 3), axis=0, return_inverse=True
    )
    oriented_faces, shell_report = _orient_disjoint_closed_components(
        unique_vertices, inverse.reshape(-1, 3), tolerance
    )
    candidate = unique_vertices[oriented_faces]
    after = inspect(candidate, tolerance)
    return candidate,dict(
        before=before,
        after=after,
        removed_faces=len(removed),
        flipped_faces=len(flipped),
        filled_triangular_holes=triangular,
        filled_holes=filled,
        rejected_boundary_paths=rejected,
        orientation_conflicts=conflicts,
        weld_cleanup_faces=len(bad),
        reversed_shell=bool(shell_report["flipped_components"]),
        shell_orientation=shell_report,
    )


def export_stl(path, triangles, *, max_relative_area_loss=0.25):
    """Atomically create a binary STL after validating float32 quantization.

    Binary STL stores float32 coordinates. The export is rejected when that
    conversion collapses a triangle or changes any positive face area beyond
    ``max_relative_area_loss``. Existing targets are never overwritten.
    """
    t = np.asarray(triangles, dtype=float)
    if (
        t.ndim != 3
        or t.shape[1:] != (3, 3)
        or not 0 < len(t) <= MAX_FACES
        or not np.isfinite(t).all()
    ):
        raise ValueError("Invalid export geometry")
    if (
        not np.isfinite(max_relative_area_loss)
        or not 0 <= max_relative_area_loss < 1
    ):
        raise ValueError("max_relative_area_loss must be in [0, 1)")

    with np.errstate(over="ignore", invalid="ignore"):
        f = t.astype("<f4")
    if not np.isfinite(f).all():
        raise ValueError("STL float32 overflow")

    original_cross = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    roundtrip = f.astype(float)
    roundtrip_cross = np.cross(
        roundtrip[:, 1] - roundtrip[:, 0],
        roundtrip[:, 2] - roundtrip[:, 0],
    )
    original_area = np.linalg.norm(original_cross, axis=1)
    roundtrip_area = np.linalg.norm(roundtrip_cross, axis=1)
    if np.any(original_area <= 0):
        raise ValueError("Export geometry contains degenerate source triangles")
    collapsed = (
        (original_area > 0)
        & (
            (roundtrip_area <= 0)
            | (roundtrip[:, 0] == roundtrip[:, 1]).all(axis=1)
            | (roundtrip[:, 1] == roundtrip[:, 2]).all(axis=1)
            | (roundtrip[:, 2] == roundtrip[:, 0]).all(axis=1)
            | (np.einsum("ij,ij->i", original_cross, roundtrip_cross) <= 0)
        )
    )
    if collapsed.any():
        raise ValueError(
            "STL float32 conversion would collapse "
            f"{int(collapsed.sum())} previously non-degenerate triangle(s)"
        )

    positive = original_area > 0
    relative_area_change = np.zeros(len(t), dtype=float)
    relative_area_change[positive] = np.abs(
        roundtrip_area[positive] - original_area[positive]
    ) / original_area[positive]
    excessive = positive & (relative_area_change > max_relative_area_loss)
    if excessive.any():
        worst = float(relative_area_change[excessive].max())
        raise ValueError(
            "STL float32 conversion changes face area beyond the allowed "
            f"{max_relative_area_loss:.1%} (worst {worst:.1%}); export rejected"
        )

    dt = np.dtype([
        ("normal", "<f4", 3),
        ("vertices", "<f4", (3, 3)),
        ("attribute", "<u2"),
    ])
    data = np.zeros(len(t), dtype=dt)
    data["vertices"] = f
    normals = roundtrip_cross
    lengths = np.linalg.norm(normals, axis=1)
    good = lengths > 0
    data["normal"][good] = normals[good] / lengths[good, None]

    validation = inspect(roundtrip)
    report = dict(validation)
    report["export_validation"] = {
        "coordinate_format": "IEEE-754 float32",
        "collapsed_faces": int(collapsed.sum()),
        "maximum_relative_face_area_change": float(relative_area_change.max(initial=0.0)),
        "maximum_allowed_relative_face_area_change": float(max_relative_area_loss),
        "certified": False,
    }

    target = Path(path)
    if not target.parent.exists():
        raise FileNotFoundError(f"Output directory does not exist: {target.parent}")
    fd, temporary_name = tempfile.mkstemp(
        prefix=f".{target.name}.", suffix=".tmp", dir=str(target.parent)
    )
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(b"STL Model Inspector candidate".ljust(80, b"\0"))
            stream.write(struct.pack("<I", len(t)))
            stream.write(data.tobytes())
            stream.flush()
            os.fsync(stream.fileno())
        publish_new(temporary_name, target)
    finally:
        try:
            os.unlink(temporary_name)
        except FileNotFoundError:
            pass
    return report


def advanced_repair(t, *, hole_radius, max_sampled_deviation):
    """Try bounded nonplanar hole filling; reject residual topology defects."""
    from .optimize import transform
    q, report = transform(t, 'fill', hole_radius=hole_radius, max_sampled_deviation=max_sampled_deviation)
    after=inspect(q,topology_only=True)
    if not after['closed_consistent_edges'] or after.get('non_manifold_vertices')!=0 or not (after['signed_volume_candidate'] or 0)>0:
        raise ValueError('Advanced repair did not establish closed positive manifold topology')
    report['after']=after
    return q,report
