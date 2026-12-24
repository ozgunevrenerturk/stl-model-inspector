"""Bounded support checks; estimates are not collision or print certification."""

import numpy as np


def collision_index(model):
    """Build a reusable VTK cell locator for model-surface broadphase tests."""
    import vtk

    from .optimize import polydata

    mesh = polydata(model)
    locator = vtk.vtkStaticCellLocator()
    locator.SetDataSet(mesh)
    locator.BuildLocator()
    return locator


def surface_collision(model, support, budget=200000, *, locator=None):
    """Check support triangles against model triangles under a fixed pair budget."""
    import vtk

    model = np.asarray(model, dtype=float)
    support = np.asarray(support, dtype=float)
    if model.ndim != 3 or model.shape[1:] != (3, 3):
        raise ValueError("Model must have shape (N, 3, 3)")
    if support.ndim != 3 or support.shape[1:] != (3, 3):
        raise ValueError("Support must have shape (N, 3, 3)")
    if type(budget) is not int or budget < 1:
        return {"status": "unknown-budget", "pairs": 0}
    if not len(model) or not len(support):
        return {"status": "unknown-empty-geometry", "pairs": 0}

    loc = locator if locator is not None else collision_index(model)
    ids = vtk.vtkIdList()
    tested = 0
    for tri in support:
        lo = tri.min(axis=0)
        hi = tri.max(axis=0)
        bounds = tuple(np.column_stack((lo, hi)).ravel())
        loc.FindCellsWithinBounds(bounds, ids)
        for j in range(ids.GetNumberOfIds()):
            if tested >= budget:
                return {"status": "unknown-budget", "pairs": tested}
            tested += 1
            if vtk.vtkTriangle.TrianglesIntersect(*tri, *model[ids.GetId(j)]):
                return {"status": "intersection", "pairs": tested}
    return {"status": "no-surface-intersection-detected", "pairs": tested}


def _radical_inverse(index, base=2):
    value = 0.0
    factor = 1.0 / base
    while index:
        index, digit = divmod(index, base)
        value += digit * factor
        factor /= base
    return value


def _triangle_samples(face, count):
    """Return deterministic, low-discrepancy samples uniform over a triangle."""
    if count < 1:
        return np.empty((0, 3), dtype=float)
    if count == 1:
        return face.mean(axis=0, keepdims=True)

    # Include the centroid because it is a useful first diagnostic, then use a
    # Hammersley-like sequence with sqrt mapping for uniform area distribution.
    samples = [face.mean(axis=0)]
    for i in range(1, count):
        u = (i - 0.5) / (count - 1)
        v = _radical_inverse(i, 2)
        root_u = np.sqrt(u)
        weights = np.array([1.0 - root_u, root_u * (1.0 - v), root_u * v])
        samples.append(weights @ face)
    return np.asarray(samples, dtype=float)


def _area_stratified_plan(areas, budget):
    """Plan sample counts and represented area without favoring STL face order."""
    total_area = float(areas.sum())
    face_count = len(areas)
    if face_count <= budget:
        counts = np.ones(face_count, dtype=np.int64)
        remaining = budget - face_count
        if remaining:
            quotas = remaining * areas / total_area
            extra = np.floor(quotas).astype(np.int64)
            counts += extra
            left = remaining - int(extra.sum())
            if left:
                order = np.argsort(-(quotas - extra), kind="stable")
                counts[order[:left]] += 1
        return [(i, int(count), float(areas[i]) / int(count))
                for i, count in enumerate(counts)]

    # Systematic probability-proportional-to-area selection. Every selected
    # ray represents an equal slice of the total overhang area.
    cumulative = np.cumsum(areas)
    targets = (np.arange(budget, dtype=float) + 0.5) * total_area / budget
    selected = np.searchsorted(cumulative, targets, side="left")
    return [(int(index), 1, total_area / budget) for index in selected]


def sampled_coverage(model, support, ids, gap, radius, budget=16384):
    """Estimate overhang area intersected by vertical support rays.

    Unlike centroid-only sampling, each face receives multiple deterministic
    barycentric samples in proportion to its area. The result is a statistical
    estimate: it is neither an exact projected contact-area calculation nor a
    certification of support coverage.
    """
    import vtk

    model = np.asarray(model, dtype=float)
    support = np.asarray(support, dtype=float)
    ids = np.asarray(ids, dtype=int)
    if model.ndim != 3 or model.shape[1:] != (3, 3):
        raise ValueError("Model must have shape (N, 3, 3)")
    if support.ndim != 3 or support.shape[1:] != (3, 3):
        raise ValueError("Support must have shape (N, 3, 3)")
    if ids.ndim != 1 or (len(ids) and (ids.min() < 0 or ids.max() >= len(model))):
        raise ValueError("Invalid overhang face IDs")
    if type(budget) is not int or not 1 <= budget <= 100000:
        raise ValueError("Coverage budget must be an integer from 1 to 100000")
    if not np.isfinite([gap, radius]).all() or gap <= 0 or radius <= 0:
        raise ValueError("Gap and radius must be positive and finite")
    if not len(ids):
        return {
            "samples": 0,
            "hits": 0,
            "sampled_area_fraction": None,
            "estimated_covered_area_fraction": None,
            "sampled_area": 0.0,
            "covered_sampled_area": 0.0,
            "sampling_method": "area-stratified low-discrepancy barycentric rays",
            "certified": False,
        }
    if not len(support) or not np.isfinite(support).all():
        return {
            "samples": 0,
            "hits": 0,
            "sampled_area_fraction": 0.0,
            "estimated_covered_area_fraction": 0.0,
            "sampled_area": 0.0,
            "covered_sampled_area": 0.0,
            "sampling_method": "area-stratified low-discrepancy barycentric rays",
            "certified": False,
            "status": "no-valid-support-geometry",
        }

    faces = model[ids]
    areas = np.linalg.norm(
        np.cross(faces[:, 1] - faces[:, 0], faces[:, 2] - faces[:, 0]), axis=1
    ) / 2
    valid = np.isfinite(areas) & (areas > 0) & np.isfinite(faces).all(axis=(1, 2))
    faces = faces[valid]
    areas = areas[valid]
    if not len(faces):
        return {
            "samples": 0,
            "hits": 0,
            "sampled_area_fraction": None,
            "estimated_covered_area_fraction": None,
            "sampled_area": 0.0,
            "covered_sampled_area": 0.0,
            "sampling_method": "area-stratified low-discrepancy barycentric rays",
            "certified": False,
        }

    from .optimize import polydata

    mesh = polydata(support)
    locator = vtk.vtkStaticCellLocator()
    locator.SetDataSet(mesh)
    locator.BuildLocator()

    hits = 0
    tested = 0
    covered_area = 0.0
    represented_area = 0.0
    max_samples_per_face = 0
    for face_index, sample_count, represented_per_sample in _area_stratified_plan(areas, budget):
        face = faces[face_index]
        points = _triangle_samples(face, sample_count)
        max_samples_per_face = max(max_samples_per_face, sample_count)
        for point in points:
            end = point.copy()
            end[2] -= gap + radius
            fraction = vtk.mutable(0.0)
            intersection = [0.0, 0.0, 0.0]
            pcoords = [0.0, 0.0, 0.0]
            sub_id = vtk.mutable(0)
            tested += 1
            represented_area += represented_per_sample
            if locator.IntersectWithLine(
                point, end, 1e-8, fraction, intersection, pcoords, sub_id
            ):
                hits += 1
                covered_area += represented_per_sample

    estimate = covered_area / represented_area if represented_area else None
    return {
        "samples": tested,
        "hits": hits,
        "sampled_area_fraction": estimate,
        "estimated_covered_area_fraction": estimate,
        "sampled_area": represented_area,
        "covered_sampled_area": covered_area,
        "ray_depth": gap + radius,
        "max_samples_per_face": max_samples_per_face,
        "sampling_method": "area-stratified low-discrepancy barycentric vertical rays",
        "certified": False,
        "status": "estimate-only",
    }


def solid_collision(model, support, budget=200000, *, surface_result=None):
    """Surface check followed by bidirectional containment for closed meshes.

    VTK numerical predicates are not certified exact solid booleans. Any
    unresolved topology or budget condition is explicitly returned as unknown.
    """
    import vtk

    from .core import inspect
    from .optimize import polydata

    # Callers that already tested every support part may pass that result, so a
    # dense model does not exhaust one pair budget shared by all parts.
    result = surface_result if surface_result is not None else surface_collision(model, support, budget)
    if result["status"] != "no-surface-intersection-detected":
        return result
    for mesh in (model, support):
        report = inspect(mesh, topology_only=True)
        if (
            not report["closed_consistent_edges"]
            or "vertex_manifoldness" in report["not_checked"]
            or report.get("non_manifold_vertices") != 0
        ):
            return dict(result, status="unknown-topology")

    first, second = polydata(model), polydata(support)
    for points, shell in ((first, second), (second, first)):
        query = vtk.vtkSelectEnclosedPoints()
        query.SetInputData(points)
        query.SetSurfaceData(shell)
        query.SetTolerance(1e-8)
        query.Update()
        from vtk.util.numpy_support import vtk_to_numpy

        flags = query.GetOutput().GetPointData().GetArray("SelectedPoints")
        if flags is None:
            return dict(result, status="unknown-containment")
        if vtk_to_numpy(flags).any():
            return dict(result, status="containment")
    return dict(result, status="no-solid-overlap-detected")


def swallowed_shell(model, parts):
    """True if the bounds of any separate model shell fit inside one part's bounds."""
    import vtk
    from vtk.util.numpy_support import vtk_to_numpy
    from .optimize import polydata

    clean = vtk.vtkCleanPolyData()
    clean.SetInputData(polydata(model))
    regions = vtk.vtkPolyDataConnectivityFilter()
    regions.SetInputConnection(clean.GetOutputPort())
    regions.SetExtractionModeToAllRegions()
    regions.ColorRegionsOn()
    regions.Update()
    mesh = regions.GetOutput()
    points = vtk_to_numpy(mesh.GetPoints().GetData())
    label = vtk_to_numpy(mesh.GetPointData().GetArray('RegionId')).astype(int)
    order = np.argsort(label, kind='stable')
    starts = np.flatnonzero(np.r_[True, np.diff(label[order]) > 0])
    low = np.minimum.reduceat(points[order], starts)
    high = np.maximum.reduceat(points[order], starts)
    return any(((low >= part.min(axis=(0, 1))) & (high <= part.max(axis=(0, 1)))).all(axis=1).any() for part in parts)
