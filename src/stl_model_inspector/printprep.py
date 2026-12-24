"""Bounded print preparation candidates, not a slicer or print certification."""
import numpy as np
from .core import inspect, MAX_FACES


def overhangs(t, angle=45):
    t=np.asarray(t,dtype=float)
    if t.ndim!=3 or t.shape[1:]!=(3,3) or not 0<len(t)<=MAX_FACES or not np.isfinite(t).all(): raise ValueError('Invalid mesh')
    if not np.isfinite(angle) or not 0<angle<90: raise ValueError('Angle must be between 0 and 90 degrees')
    cross=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]); norm=np.linalg.norm(cross,axis=1)
    bed=t[:,:,2].min(); eps=max(float(np.ptp(t[:,:,2]))*1e-9,1e-8)
    mask=(cross[:,2]<-norm*np.sin(np.deg2rad(angle))) & (t[:,:,2].max(axis=1)>bed+eps) & (norm>0)
    return dict(face_ids=np.flatnonzero(mask).tolist(),area=float(norm[mask].sum()/2),bed=float(bed),angle=float(angle))


def orient(t, angle=45):
    t=np.asarray(t,dtype=float); before=inspect(t)
    if not before['closed_consistent_edges'] or before['signed_volume_candidate'] is None or before['signed_volume_candidate']<=0: raise ValueError('Orientation requires closed consistently oriented positive-volume mesh')
    candidates=[]
    for axis in np.eye(3):
        for z in (axis,-axis):
            helper=np.eye(3)[np.argmin(abs(z))]; x=np.cross(helper,z); y=np.cross(z,x)
            m=np.stack((x,y,z)); q=t@m.T; q[:,:,2]-=q[:,:,2].min()
            r=overhangs(q,angle); candidates.append((r['area'],float(np.ptp(q[:,:,2])),m))
    area,height,m=min(candidates,key=lambda a:(a[0],a[1])); q=t@m.T; q[:,:,2]-=q[:,:,2].min()
    return q,dict(operation='orient',before=before,after=inspect(q),overhang_area=area,height=height,rotation=m.tolist(),orientations_tested=6)


def _support_candidates(triangles, face_ids, budget):
    """Generate area-adaptive deterministic candidate points inside target faces."""
    from .support_checks import _triangle_samples

    ids = np.asarray(face_ids, dtype=int)
    if not len(ids):
        return np.empty((0, 3), dtype=float), ids
    if type(budget) is not int or not 1 <= budget <= 100000:
        raise ValueError("Candidate budget must be an integer from 1 to 100000")

    faces = np.asarray(triangles, dtype=float)[ids]
    areas = np.linalg.norm(
        np.cross(faces[:, 1] - faces[:, 0], faces[:, 2] - faces[:, 0]), axis=1
    ) / 2
    valid = np.isfinite(areas) & (areas > 0) & np.isfinite(faces).all(axis=(1, 2))
    ids, faces, areas = ids[valid], faces[valid], areas[valid]
    if not len(ids):
        return np.empty((0, 3), dtype=float), np.empty(0, dtype=int)

    # Canonical geometry order makes the allocation deterministic even when a
    # caller reorders faces in the source STL.
    centers = faces.mean(axis=1)
    canonical_vertices = np.sort(faces, axis=1).reshape(len(faces), 9)
    sort_keys = np.column_stack((centers, areas, canonical_vertices))
    canonical_order = np.lexsort(
        tuple(sort_keys[:, column] for column in reversed(range(sort_keys.shape[1])))
    )
    ids, faces, areas = ids[canonical_order], faces[canonical_order], areas[canonical_order]

    # Preserve several contact alternatives per ordinary face when possible.
    # Remaining samples are apportioned by area, so large facets are not given
    # the same candidate density as tiny facets.
    if len(ids) <= budget:
        base = min(4, max(1, budget // len(ids)))
        counts = np.full(len(ids), base, dtype=np.int64)
        remaining = budget - int(counts.sum())
        if remaining:
            total = float(areas.sum())
            quotas = remaining * areas / total
            extra = np.floor(quotas).astype(np.int64)
            counts += extra
            left = remaining - int(extra.sum())
            if left:
                order = np.argsort(-(quotas - extra), kind="stable")
                counts[order[:left]] += 1
    else:
        # More faces than the candidate budget: systematic area-weighted face
        # selection avoids dropping large facets simply because of their IDs.
        cumulative = np.cumsum(areas)
        targets = (np.arange(budget, dtype=float) + 0.5) * areas.sum() / budget
        selected = np.searchsorted(cumulative, targets, side="left")
        counts = np.bincount(selected, minlength=len(ids))

    point_parts = []
    source_parts = []
    for face_index, count in enumerate(counts):
        if count < 1:
            continue
        q = _triangle_samples(faces[face_index], int(count))
        point_parts.append(q)
        source_parts.append(np.full(len(q), ids[face_index], dtype=int))
    points = np.concatenate(point_parts, axis=0)
    source_faces = np.concatenate(source_parts)

    # Geometry-based ordering and midpoint-first traversal reduce dependence
    # on original STL facet order and spread accepted columns over the model.
    spatial = np.lexsort((points[:, 2], points[:, 1], points[:, 0]))
    ordered = []
    pending = [(0, len(spatial))]
    while pending:
        following = []
        for lo, hi in pending:
            if lo >= hi:
                continue
            mid = (lo + hi) // 2
            ordered.append(mid)
            following.extend(((lo, mid), (mid + 1, hi)))
        pending = following
    order = spatial[np.asarray(ordered, dtype=int)]
    return points[order], source_faces[order]


def supports(
    t,
    angle=45,
    radius=1.0,
    gap=0.2,
    max_columns=64,
    style="normal",
    custom=None,
    candidate_budget=8192,
    coverage_budget=16384,
    angled_route_budget=64,
    allow_model_base=True,
    spacing=None,
    attempt_budget=None,
    cancel_event=None,
):
    """Generate separate bed-to-overhang support candidates.

    Candidate placement is spatially stratified and tests multiple interior
    points per target face. Collision rejection uses a reusable VTK spatial
    locator rather than rescanning every model triangle for every column.
    Coverage is area-weighted sampling only; output is not print certification.
    """
    def check_cancel():
        if cancel_event is not None and cancel_event.is_set():
            raise RuntimeError("Support generation cancelled")
    check_cancel()
    from .support_profiles import PROFILES, pin_column, profile_mesh_between
    from .support_network import NETWORKS
    if style == 'custom':
        from .support_designer import design
        design(**{**(custom or {}), 'height': 10 * radius, 'radius': radius})  # validates the parameters
    if style not in (*PROFILES, *NETWORKS, "auto", "custom", "pin"):
        raise ValueError("Unknown support profile")
    t = np.asarray(t, dtype=float)
    before = inspect(t)
    if not before['closed_consistent_edges'] or not before['signed_volume_candidate'] or before['signed_volume_candidate'] <= 0:
        raise ValueError('Supports require closed positive-volume mesh')
    if not np.isfinite([radius, gap]).all() or radius <= 0 or gap <= 0:
        raise ValueError('Radius and gap must be positive and finite')
    spacing = 2 * radius if spacing is None else spacing
    if not np.isfinite(spacing) or spacing < 2 * radius:
        raise ValueError('Spacing must be at least twice the radius')
    if type(max_columns) is not int or not 1 <= max_columns <= 1024:
        raise ValueError('max_columns must be an integer from 1 to 1024')
    if type(candidate_budget) is not int or not 1 <= candidate_budget <= 100000:
        raise ValueError('candidate_budget must be an integer from 1 to 100000')
    if type(coverage_budget) is not int or not 1 <= coverage_budget <= 100000:
        raise ValueError('coverage_budget must be an integer from 1 to 100000')
    if type(angled_route_budget) is not int or not 0 <= angled_route_budget <= 512:
        raise ValueError('angled_route_budget must be an integer from 0 to 512')

    r = overhangs(t, angle)
    bed = r['bed']
    face_ids = np.asarray(r['face_ids'], dtype=int)
    if not len(face_ids):
        raise ValueError(f'No overhangs steeper than {angle:g} degrees were found; this orientation needs no supports')
    points, source_faces = _support_candidates(t, face_ids, candidate_budget)
    face_normals = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    face_normals /= np.maximum(np.linalg.norm(face_normals, axis=1), 1e-300)[:, None]
    contact = 0.25 * radius
    import vtk
    from .optimize import polydata
    enclosure = vtk.vtkSelectEnclosedPoints()
    enclosure.SetTolerance(1e-8)
    enclosure.Initialize(polydata(t))

    def contact_drop(face_id):
        """Vertical room a contact disc needs on this face, or None if too steep."""
        nz = abs(face_normals[face_id][2])
        slope = np.sqrt(max(0.0, 1.0 - nz * nz)) / nz if nz > 1e-9 else np.inf
        return contact * slope if slope <= 2.0 else None

    def surface_below(x, y, z):
        """First model surface under a point, or None when the bed is reached."""
        fraction = vtk.mutable(0.0); where = [0.0] * 3; pcoords = [0.0] * 3
        sub_id = vtk.mutable(0); cell = vtk.reference(0)
        if locator.IntersectWithLine((x, y, z), (x, y, bed - radius), 1e-9, fraction, where, pcoords, sub_id, cell):
            return float(where[2]), int(cell)
        return None

    from .support_checks import collision_index, surface_collision
    locator = collision_index(t)

    from .support_styles import NETWORK_BODY, add_arches, merge_trees, styled_column
    body = NETWORK_BODY.get(style, style)
    # Slightly wider than any decorated column, so one fast test covers them all.
    margin = 1.0 / np.cos(np.pi / 16)

    def is_clear(mesh):
        check_cancel()
        # Unknown or budget-exhausted checks are never treated as safe.
        return surface_collision(t, mesh, locator=locator)['status'] == 'no-surface-intersection-detected'

    def column(x, y, bottom, top, kind, **ends):
        envelope = pin_column(x, y, bottom, top, radius * margin, contact * margin, **ends)
        if not is_clear(envelope):
            return None
        return styled_column(x, y, bottom, top, radius, contact, kind, custom=custom, **ends)

    def floor_at(x, y, z):
        if enclosure.IsInsideSurface(x, y, z):
            return None
        below = surface_below(x, y, z)
        if below is None:
            return bed, False
        drop = contact_drop(below[1]) if allow_model_base else None
        return None if drop is None else (below[0] + gap + drop, True)

    columns = []
    centers = []
    rejected = 0
    angled_route_attempts = 0
    processed = attempts = 0
    for point, source_face_id in zip(points, source_faces):
        check_cancel()
        processed += 1
        x, y, z = point
        tip = z - gap
        if tip <= bed or (centers and np.min(np.linalg.norm(np.asarray(centers) - point[:2], axis=1)) <= spacing):
            rejected += 1
            continue
        # Overlapping shells hide some overhangs inside solid material.
        if enclosure.IsInsideSurface(x, y, z - min(gap, 1e-3)):
            rejected += 1
            continue
        if attempt_budget is not None and attempts >= attempt_budget:
            processed -= 1
            break
        attempts += 1
        chosen = body if body != 'auto' else (
            'normal' if tip - bed > 12 * radius else
            'snap' if tip - bed > 4 * radius else 'honeycomb'
        )
        # Order: straight up from the bed, an angled path from a nearby bed point,
        # then a column standing on the model itself (inside holes, above ledges).
        drop = contact_drop(source_face_id)
        below = surface_below(x, y, tip)
        mesh, route, base_xy, base = None, 'vertical', point[:2].copy(), bed
        if drop is not None and below is None and tip - drop - bed > 2 * contact:
            for foot in (2.0 * radius, None):
                mesh = column(x, y, bed, tip - drop, chosen, foot=foot)
                if mesh is not None:
                    break
        target = np.array([x, y, tip], dtype=float)
        for distance in (2.0 * radius, 4.0 * radius, 8.0 * radius, 12.0 * radius):
            if mesh is not None or angled_route_attempts >= angled_route_budget:
                break
            for direction_index in range(8):
                if angled_route_attempts >= angled_route_budget:
                    break
                heading = direction_index * np.pi / 4.0
                candidate_base = point[:2] + distance * np.array([np.cos(heading), np.sin(heading)])
                if any(np.linalg.norm(candidate_base - center) <= 2.0 * radius for center in centers):
                    continue
                angled_route_attempts += 1
                candidate = profile_mesh_between(
                    np.array([candidate_base[0], candidate_base[1], bed]), target, radius,
                    chosen if chosen in PROFILES else 'normal')
                if is_clear(candidate):
                    mesh, route, base_xy = candidate, 'angled', candidate_base
                    break
        if mesh is None and allow_model_base and drop is not None and below is not None:
            floor_drop = contact_drop(below[1])
            if floor_drop is not None:
                base = below[0] + gap + floor_drop
                if tip - drop - base > 2 * contact:
                    mesh = column(x, y, base, tip - drop, chosen, pointed_base=True)
                    route = 'on-model'
        # A column may touch no surface yet sit entirely inside the model.
        if mesh is None or enclosure.IsInsideSurface(*mesh[0, 0]):
            rejected += 1
            continue
        centers.append(base_xy)
        columns.append(dict(mesh=mesh, x=float(x), y=float(y), top=float(tip - (drop or 0)), bottom=float(base), style=chosen, route=route, tips=[[x, y, tip]], faces=[int(source_face_id)]))
        if len(columns) >= max_columns:
            break

    if not columns:
        raise ValueError(
            f'No support column fits: all {processed} sampled spots were blocked. '
            'Try a smaller radius or gap, or change the print orientation')

    arches = 0
    straight = [c for c in columns if c['route'] != 'angled']
    if style in ('tree-network', 'adaptive-network'):
        columns = merge_trees(straight, radius, contact, floor_at, is_clear) + [c for c in columns if c['route'] == 'angled']
    elif style == 'cathedral-network':
        arches = add_arches(straight, radius, is_clear)

    out = [c['mesh'] for c in columns]
    selected = [c['style'] for c in columns]
    selected_routes = [c['route'] for c in columns]
    tips = [tip for c in columns for tip in c['tips']]
    accepted_face_ids = [f for c in columns for f in c['faces']]
    accepted = len(accepted_face_ids)
    enclosure.Complete()
    q = np.concatenate(out)
    after = inspect(q)
    if not after['closed_consistent_edges']:
        raise ValueError('Support geometry failed edge checks')
    from .support_checks import sampled_coverage, swallowed_shell
    check_cancel()
    coverage = sampled_coverage(t, q, face_ids, gap, radius, budget=coverage_budget)
    # Each part was tested on its own: it cuts no model surface and does not start
    # inside the model. Overlap is then only possible if a part swallows a whole
    # loose shell. A single test over all parts misfires where support feet meet.
    if before['edge_connected_components'] > 1 and swallowed_shell(t, out):
        raise ValueError('Support candidate was not accepted because it may enclose a small loose part of the model')
    collision = dict(status='no-solid-overlap-detected', pairs=None)
    return q, dict(
        surface_collision=collision,
        coverage=coverage,
        operation='supports',
        before=before,
        after=after,
        columns=len(out),
        sampled_candidates=len(points),
        candidate_budget=candidate_budget,
        coverage_budget=coverage_budget,
        angled_route_budget=angled_route_budget,
        rejected=rejected,
        overhang_faces=len(face_ids),
        separate_supports=True,
        tips=[[float(v) for v in tip] for tip in tips],
        style=style,
        selected_profiles=selected,
        selected_routes=selected_routes,
        angled_route_count=selected_routes.count('angled'),
        pin_count=len(columns) - selected_routes.count('angled'),
        arch_count=arches,
        on_model_count=selected_routes.count('on-model'),
        angled_route_attempts=angled_route_attempts,
        processed_candidates=processed,
        unprocessed_candidates=len(points) - processed,
        collision_method='VTK static-cell spatial locator with bounded triangle tests',
        coverage_certified=False,
        accepted_targets=accepted,
        sampled_target_fraction=len(set(accepted_face_ids)) / max(1, len(face_ids)),
        sampled_candidate_acceptance_fraction=accepted / max(1, len(points)),
        support_volume=after['signed_volume_candidate'],
    )

