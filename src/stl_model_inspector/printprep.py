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
):
    """Generate separate bed-to-overhang support candidates.

    Candidate placement is spatially stratified and tests multiple interior
    points per target face. Collision rejection uses a reusable VTK spatial
    locator rather than rescanning every model triangle for every column.
    Coverage is area-weighted sampling only; output is not print certification.
    """
    from .support_profiles import PROFILES, profile_mesh, profile_mesh_between
    from .support_network import NETWORKS, network
    if style not in (*PROFILES, *NETWORKS, "auto", "custom"):
        raise ValueError("Unknown support profile")
    t = np.asarray(t, dtype=float)
    before = inspect(t)
    if not before['closed_consistent_edges'] or not before['signed_volume_candidate'] or before['signed_volume_candidate'] <= 0:
        raise ValueError('Supports require closed positive-volume mesh')
    if not np.isfinite([radius, gap]).all() or radius <= 0 or gap <= 0:
        raise ValueError('Radius and gap must be positive and finite')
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
    points, source_faces = _support_candidates(t, face_ids, candidate_budget)
    from .support_checks import collision_index, surface_collision
    locator = collision_index(t)

    out = []
    centers = []
    tips = []
    tip_face_ids = []
    accepted_face_ids = []
    rejected = 0
    selected = []
    selected_routes = []
    angled_route_attempts = 0
    processed = 0
    for point, source_face_id in zip(points, source_faces):
        processed += 1
        x, y, z = point
        tip = z - gap
        if tip <= bed or any(np.linalg.norm(point[:2] - center) <= 2 * radius for center in centers):
            rejected += 1
            continue
        chosen = style if style != "auto" else (
            "normal" if tip - bed > 12 * radius else
            "snap" if tip - bed > 4 * radius else "honeycomb"
        )
        if chosen == 'custom':
            from .support_designer import design
            params = dict(custom or {})
            params.update(height=tip - bed, radius=radius)
            q, _ = design(**params)
            q = q + [x, y, bed]
        elif chosen in NETWORKS:
            q = None
        else:
            q = profile_mesh(x, y, bed, tip, radius, chosen)

        # First try a vertical column. If its footprint is blocked, try a small
        # deterministic family of angled carrier paths from nearby bed points.
        # Unknown/budget-exhausted collision checks are never treated as safe.
        probe = q if q is not None else profile_mesh(x, y, bed, tip, radius, 'normal')
        collision = surface_collision(t, probe, locator=locator)
        base_xy = point[:2].copy()
        route_kind = 'vertical'
        if collision['status'] != 'no-surface-intersection-detected':
            if chosen not in PROFILES:
                rejected += 1
                continue
            found = False
            target = np.array([x, y, tip], dtype=float)
            for distance in (2.0 * radius, 4.0 * radius, 8.0 * radius, 12.0 * radius):
                for direction_index in range(8):
                    if angled_route_attempts >= angled_route_budget:
                        break
                    angle = direction_index * np.pi / 4.0
                    offset = distance * np.array([np.cos(angle), np.sin(angle)])
                    candidate_base = point[:2] + offset
                    if any(
                        np.linalg.norm(candidate_base - center) <= 2.0 * radius
                        for center in centers
                    ):
                        continue
                    angled_route_attempts += 1
                    candidate = profile_mesh_between(
                        np.array([candidate_base[0], candidate_base[1], bed]),
                        target,
                        radius,
                        chosen,
                    )
                    candidate_collision = surface_collision(t, candidate, locator=locator)
                    if candidate_collision['status'] == 'no-surface-intersection-detected':
                        q = candidate
                        base_xy = candidate_base
                        route_kind = 'angled'
                        found = True
                        break
                if found or angled_route_attempts >= angled_route_budget:
                    break
            if not found:
                rejected += 1
                continue

        out.append(q)
        centers.append(base_xy)
        selected.append(chosen)
        selected_routes.append(route_kind)
        tips.append([x, y, tip])
        tip_face_ids.append(int(source_face_id))
        if len(out) >= max_columns:
            break

    if not out:
        raise ValueError('No collision-free sampled support columns found')

    if style in NETWORKS:
        groups = []
        remaining = list(zip(np.asarray(tips), tip_face_ids))
        while remaining:
            anchor, anchor_face_id = remaining.pop(0)
            group = [anchor]
            group_face_ids = [anchor_face_id]
            rest = []
            for point, face_id in remaining:
                if len(group) < 8 and np.linalg.norm(anchor[:2] - point[:2]) <= 6 * radius and abs(anchor[2] - point[2]) <= .1 * radius:
                    group.append(point)
                    group_face_ids.append(face_id)
                else:
                    rest.append((point, face_id))
            remaining = rest
            groups.append((group, group_face_ids))
        meshes = []
        accepted = 0
        rejected_groups = 0
        for group, group_face_ids in groups:
            try:
                q, _ = network(group, bed, radius, style)
            except (ValueError, ImportError):
                rejected_groups += 1
                continue
            if surface_collision(t, q, locator=locator)['status'] != 'no-surface-intersection-detected':
                rejected_groups += 1
                continue
            low, high = q.min(axis=(0, 1)), q.max(axis=(0, 1))
            overlaps_existing = any(
                (low <= mesh.max(axis=(0, 1))).all() and
                (high >= mesh.min(axis=(0, 1))).all()
                for mesh in meshes
            )
            if overlaps_existing:
                rejected_groups += 1
                continue
            meshes.append(q)
            accepted += len(group)
            accepted_face_ids.extend(group_face_ids)
        if not meshes:
            raise ValueError('No network passed conservative collision and geometry checks')
        out = meshes
    else:
        accepted = len(out)
        accepted_face_ids.extend(tip_face_ids)
        rejected_groups = 0

    q = np.concatenate(out)
    after = inspect(q)
    if not after['closed_consistent_edges']:
        raise ValueError('Support geometry failed edge checks')
    from .support_checks import sampled_coverage, solid_collision
    coverage = sampled_coverage(t, q, face_ids, gap, radius, budget=coverage_budget)
    collision = (
        solid_collision(t, q)
        if len(q) <= 100000
        else dict(status='unknown-face-budget', pairs=0)
    )
    if collision['status'] != 'no-solid-overlap-detected':
        raise ValueError(
            'Support candidate was not accepted because model/support separation '
            f'could not be established ({collision["status"]})'
        )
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
        style=style,
        selected_profiles=selected,
        selected_routes=selected_routes,
        angled_route_count=selected_routes.count('angled'),
        angled_route_attempts=angled_route_attempts,
        processed_candidates=processed,
        unprocessed_candidates=len(points) - processed,
        collision_method='VTK static-cell spatial locator with bounded triangle tests',
        coverage_certified=False,
        accepted_targets=accepted,
        rejected_network_groups=rejected_groups,
        sampled_target_fraction=len(set(accepted_face_ids)) / max(1, len(face_ids)),
        sampled_candidate_acceptance_fraction=accepted / max(1, len(points)),
        support_volume=after['signed_volume_candidate'],
    )

