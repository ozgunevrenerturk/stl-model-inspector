"""One-step print preparation: repair, orient, supports, one 3MF for a slicer.

Units are treated as millimetres. The result is a slicer input, not G-code and
not a guarantee that a print succeeds.
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np

from .core import inspect, load_stl
from .support_styles import GALLERY

PRINTERS = {
    'Bambu Lab A1, P1, X1': (256., 256., 256.),
    'Bambu Lab A1 mini': (180., 180., 180.),
    'Creality Ender 3': (220., 220., 250.),
    'Prusa MK4': (250., 210., 220.),
}


UNITS = {'mm': 1., 'cm': 10., 'in': 25.4, 'm': 1000.}
# Below this share of the overhang, the slicer must finish the job.
ENOUGH_SUPPORT = .9
SPACING = 3.
REACH = 4.


def _closed(report):
    return report['closed_consistent_edges'] and (report['signed_volume_candidate'] or 0) > 0


def _basis(down):
    z = -np.asarray(down, dtype=float)
    x = np.cross(np.eye(3)[0 if abs(z[0]) <= abs(z[1]) else 1], z)
    x /= np.linalg.norm(x)
    return np.stack((x, np.cross(z, x), z))


def lay_down(t, angle=45):
    """Turn the model to the side needing least support; keep it if already good."""
    cross = np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0])
    length = np.linalg.norm(cross, axis=1)
    area, total = length / 2, length.sum() / 2
    normals = cross / np.maximum(length, 1e-300)[:, None]
    _, group = np.unique(np.rint(normals * 12).astype(int), axis=0, return_inverse=True)
    group = group.reshape(-1)
    weight = np.bincount(group, area)
    summed = np.stack([np.bincount(group, cross[:, k]) for k in range(3)], axis=1)
    summed = summed[np.argsort(-weight, kind='stable')[:20]]
    summed = summed[np.linalg.norm(summed, axis=1) > 0]
    downs = [(0, 0, -1), (0, 0, 1), (1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0)]
    downs += [tuple(v / np.linalg.norm(v)) for v in summed]
    points = t.reshape(-1, 3)
    limit = np.sin(np.deg2rad(angle))

    def score(down):
        depth = points @ down
        low, height = depth.max(), np.ptp(depth)
        steep = normals @ down > limit
        on_bed = depth.reshape(-1, 3).min(axis=1) > low - max(height * 1e-4, 1e-6)
        over, bed = area[steep & ~on_bed].sum(), area[steep & on_bed].sum()
        x, y, _ = _basis(down)
        turns = np.arange(8) * np.pi / 8
        slim = min(np.ptp(points @ (x * np.cos(a) + y * np.sin(a))) for a in turns)
        # Tall parts on a narrow or tiny base wobble and tip over.
        wobble = (.15 if bed < .02 * height**2 else 0) + min(.4, .15 * max(0, height / max(slim, 1e-9) - 1))
        return over - .5 * bed + .08 * height * np.sqrt(total) + wobble * total

    scores = [score(np.asarray(d, dtype=float)) for d in downs]
    best = int(np.argmin(scores))
    turned = scores[best] < scores[0] - .02 * total
    return _ground(t @ _basis(downs[best]).T if turned else t), bool(turned)


def _ground(t):
    lo, hi = t.min(axis=(0, 1)), t.max(axis=(0, 1))
    return t - [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]]


def buried(model, points):
    """True for points inside solid material, also where several solids overlap.

    Going straight down from inside, more surfaces are left than entered.
    """
    import vtk
    from .support_checks import collision_index
    locator = collision_index(model)
    up = np.cross(model[:, 1] - model[:, 0], model[:, 2] - model[:, 0])[:, 2]
    bottom = model[:, :, 2].min() - 1
    hits, cells = vtk.vtkPoints(), vtk.vtkIdList()
    out = np.zeros(len(points), dtype=bool)
    for i, (x, y, z) in enumerate(points):
        x, y = x + 1.37e-5, y + 2.11e-5  # step off shared edges
        locator.IntersectWithLine((x, y, z - 1e-4), (x, y, bottom), 1e-9, hits, cells)
        ids = {cells.GetId(k) for k in range(cells.GetNumberOfIds())}
        out[i] = -sum(np.sign(up[j]) for j in ids) > 0
    return out


def overhang_samples(model, faces, *, hidden=False):
    """Area samples (points, weights) of the overhang that a support could serve.

    Large faces are split, so one tip cannot vouch for a whole ceiling. The
    lowest 1.5 mm carry themselves; ``hidden`` drops surfaces inside a solid.
    """
    points, weights = [], []
    for tri in model[faces]:
        longest = max(np.linalg.norm(tri - tri[[1, 2, 0]], axis=1))
        k = int(np.clip(np.ceil(longest / REACH), 1, 24))
        i, j = np.meshgrid(np.arange(k), np.arange(k), indexing='ij')
        up = i + j < k
        down = i + j < k - 1
        u = np.concatenate((i[up] + 1 / 3, i[down] + 2 / 3)) / k
        v = np.concatenate((j[up] + 1 / 3, j[down] + 2 / 3)) / k
        points.append(tri[0] + u[:, None] * (tri[1] - tri[0]) + v[:, None] * (tri[2] - tri[0]))
        area = np.linalg.norm(np.cross(tri[1] - tri[0], tri[2] - tri[0])) / 2
        weights.append(np.full(len(u), area / len(u)))
    points, weights = np.concatenate(points), np.concatenate(weights)
    keep = points[:, 2] > 1.5  # the lowest layers carry themselves
    points, weights = points[keep], weights[keep]
    if hidden and len(points):
        try:
            keep = ~buried(model, points)
            points, weights = points[keep], weights[keep]
        except ImportError:
            pass  # without VTK a hidden overhang only leads to extra caution
    return points, weights


def support_reach(points, weights, tips):
    """Area share of the samples with a support tip within REACH.

    This measures spacing, not strength or print success.
    """
    if not len(points) or weights.sum() <= 0:
        return 1.
    if not len(tips):
        return 0.
    tips = np.asarray(tips, dtype=float)
    good = 0.
    for start in range(0, len(points), 4096):
        p = points[start:start + 4096, None]
        near = (np.hypot(p[..., 0] - tips[:, 0], p[..., 1] - tips[:, 1]) < REACH) & (abs(p[..., 2] - tips[:, 2]) < 2 * REACH)
        good += weights[start:start + 4096][near.any(axis=1)].sum()
    return float(good / weights.sum())


def crossing_faces(model):
    """Faces cutting through other faces, or None when this was not fully checked."""
    try:
        import vtk  # noqa: F401 - the unaccelerated search is too slow here
    except ImportError:
        return None
    report = inspect(model, detailed=True)
    found = len(report['issues'].get('transverse_intersection_faces', ()))
    if found:
        return found
    return 0 if report.get('transverse_intersection_diagnostics', {}).get('broadphase_completed') else None


def make_ready(triangles, bed=(220., 220., 250.), *, add_supports=True, turn=True, angle=45, units='mm', style='normal'):
    """Return (model, supports or None, report). Raise ValueError if not repairable."""
    from .printprep import overhangs, supports
    from .repair import repair
    bed = tuple(float(v) for v in bed)
    if len(bed) != 3 or not np.isfinite(bed).all() or min(bed) <= 0:
        raise ValueError('Printer size must be three positive numbers')
    if style not in GALLERY:
        raise ValueError('Support style must be one of: ' + ', '.join(GALLERY))
    if units not in UNITS:
        raise ValueError('Units must be one of: ' + ', '.join(UNITS))
    t = np.asarray(triangles, dtype=float) * UNITS[units]
    before = inspect(t)
    fix = dict(removed_faces=0, flipped_faces=0, filled_holes=0)
    if not _closed(before):
        t, result = repair(t, curved=True)
        fix = {k: result[k] for k in fix}
        after = result['after']
        if not _closed(after):
            raise ValueError(
                f"The surface could not be closed safely ({after['boundary_edges']} open edges left). "
                'Try Optimize, Watertight, which rebuilds it approximately')
    model, turned = lay_down(t, angle) if turn else (_ground(t), False)
    size = np.ptp(model.reshape(-1, 3), axis=0)
    if (size > bed).any() and (size[[1, 0, 2]] <= bed).all():
        model = model @ np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1]], float).T
        turned = True
    crossings = crossing_faces(model)
    longest = float(size.max())
    columns = None
    support_report = None
    faces = overhangs(model, angle)['face_ids']
    several = inspect(model)['edge_connected_components'] > 1
    samples = overhang_samples(model, faces, hidden=several) if faces else (np.empty((0, 3)), np.empty(0))
    needed = bool(len(samples[0]))
    reason = None
    if needed and add_supports:
        try:
            columns, support_report = supports(model, angle=angle, style=style, radius=1. if style == 'normal' else 1.5, spacing=SPACING if style == 'normal' else 4., max_columns=1024, angled_route_budget=0, attempt_budget=2500)
        except ImportError:
            raise ValueError("Supports need the desktop extra: pip install '.[desktop]', or use --no-supports") from None
        except ValueError as error:
            reason = str(error)
    # A sphere or a sharp corner barely touches the bed and needs a brim.
    low = model[model[:, :, 2].max(axis=1) < max(1e-4 * size[2], 1e-6)]
    contact = np.linalg.norm(np.cross(low[:, 1] - low[:, 0], low[:, 2] - low[:, 0]), axis=1).sum() / 2
    brim = bool(contact < .02 * size[0] * size[1])
    whole = model if columns is None else np.concatenate((model, columns))
    size = np.ptp(whole.reshape(-1, 3), axis=0)
    reach = 1. if not needed else support_reach(*samples, support_report['tips'] if support_report else ())
    state = 'not-needed' if not needed else 'left-to-slicer' if not add_supports else 'missing' if columns is None else 'enough' if reach >= ENOUGH_SUPPORT else 'partial'
    fits = bool((size <= np.asarray(bed) + 1e-6).all())
    attention = []
    if not fits:
        attention.append('too-big')
    if state in ('missing', 'partial'):
        attention.append('supports')
    if crossings:
        attention.append('crossing-surfaces')
    if longest < 3 or longest > 1500:
        attention.append('units')
    return model, columns, dict(
        attention=attention, support_state=state, support_reach=reach, crossing_faces=crossings, units=units,
        **fix, turned=turned, brim_advised=brim, supports_needed=needed, supports=0 if columns is None else support_report['columns'],
        support_style=style if columns is not None else None, supports_on_model=0 if columns is None else support_report['on_model_count'], support_problem=reason,
        size=size.tolist(), bed=list(bed), fits=fits)


def write_ready(path, model, columns, bed):
    """Write model and supports as one object, so a slicer cannot separate them."""
    from .three_mf import write
    path = Path(path)
    whole = model if columns is None else np.concatenate((model, columns))
    whole = whole + [bed[0] / 2, bed[1] / 2, 0]
    if path.suffix.lower() == '.3mf':
        write(path, whole)
    elif path.suffix.lower() == '.stl':
        from .repair import export_stl
        export_stl(path, whole)
    else:
        raise ValueError('Choose a .3mf or .stl file name')


def describe(r):
    size = ' x '.join(f'{v:.4g}' for v in r['size'])
    fixes = [f'{r[k]} {name}' for k, name in (('filled_holes', 'holes filled'), ('flipped_faces', 'faces turned'), ('removed_faces', 'bad faces removed')) if r[k]]
    lines = ['Repaired: ' + ', '.join(fixes) if fixes else 'Surface was already closed',
             'Turned to a better side' if r['turned'] else 'Already on a good side']
    share = f"{min(99, int(r['support_reach'] * 100)) if r['support_reach'] < 1 else 100}%"
    lines.append({
        'not-needed': 'No supports needed',
        'left-to-slicer': 'Has overhangs: turn on supports in your slicer',
        'missing': 'CHECK: overhangs found but no support fits. Turn on supports in your slicer',
        'partial': f"CHECK: {r['supports']} supports reach only {share} of the overhang. Keep slicer supports on for the rest, or use --no-supports",
        'enough': f"{r['supports']} {GALLERY.get(r['support_style'], '').lower()} supports reach {share} of the overhang. Review layer preview in your slicer; these are experimental",
    }[r['support_state']])
    if r['crossing_faces']:
        lines.append(f"CHECK: {r['crossing_faces']} faces cut through each other. Slicers usually merge them; look at the layer preview")
    elif r['crossing_faces'] is None:
        lines.append('Not checked: surfaces that cut through each other')
    if 'units' in r['attention']:
        lines.append(f"CHECK: the longest side is {max(r['size']):.4g} mm. If that is wrong, set the file units")
    if r['brim_advised']:
        lines.append('Little of it touches the bed: turn on a brim in your slicer')
    lines.append(f"{'Fits' if r['fits'] else 'TOO BIG for'} the printer: {size} mm")
    return lines


def find_slicer():
    """Return the command of an installed slicer, or None."""
    for name in ('bambu-studio', 'orca-slicer', 'OrcaSlicer', 'prusa-slicer', 'PrusaSlicer', 'cura'):
        if shutil.which(name):
            return [shutil.which(name)]
    if sys.platform == 'darwin':
        for name in ('BambuStudio', 'OrcaSlicer', 'PrusaSlicer', 'Original Prusa Drivers/PrusaSlicer', 'UltiMaker Cura'):
            app = Path('/Applications') / f'{name}.app'
            if app.exists():
                return ['open', '-a', str(app)]
    if sys.platform == 'win32':
        base = Path('C:/Program Files')
        for name in ('Bambu Studio/bambu-studio.exe', 'OrcaSlicer/orca-slicer.exe', 'Prusa3D/PrusaSlicer/prusa-slicer.exe'):
            if (base / name).exists():
                return [str(base / name)]
    return None


def open_in_slicer(path):
    command = find_slicer()
    if command is None:
        return False
    subprocess.Popen([*command, str(Path(path).resolve())], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True


def main(argv=None):
    p = argparse.ArgumentParser(description='Turn an STL into a repaired, oriented and supported 3MF for your slicer',
                                epilog='Exit codes: 0 ready, 1 saved but something needs checking, 2 no file was made')
    p.add_argument('input')
    p.add_argument('output', nargs='?', help='.3mf or .stl; default: INPUT-ready.3mf')
    p.add_argument('--bed', nargs=3, type=float, metavar=('X', 'Y', 'Z'), default=(220., 220., 250.), help='printer size in mm (default 220 220 250)')
    p.add_argument('--no-supports', action='store_true')
    p.add_argument('--style', choices=list(GALLERY), default='normal', help='support design (default normal)')
    p.add_argument('--keep-orientation', action='store_true')
    p.add_argument('--units', choices=list(UNITS), default='mm', help='units of the STL file (default mm)')
    p.add_argument('--open', action='store_true', help='open the result in an installed slicer')
    a = p.parse_args(argv)
    source = Path(a.input)
    output = Path(a.output) if a.output else source.with_name(source.stem + '-ready.3mf')
    try:
        if output.suffix.lower() not in ('.3mf', '.stl'):
            raise ValueError('Choose a .3mf or .stl file name')
        if output.exists():
            raise ValueError(f'{output} already exists; choose another name')
        model, columns, report = make_ready(load_stl(source), a.bed, add_supports=not a.no_supports, turn=not a.keep_orientation, units=a.units, style=a.style)
        write_ready(output, model, columns, a.bed)
    except (ValueError, OSError) as error:
        print(error, file=sys.stderr)
        return 2
    print('\n'.join(describe(report)))
    print(f'Saved {output}')
    if a.open and not open_in_slicer(output):
        print('No slicer found; open the file yourself', file=sys.stderr)
    return 1 if report['attention'] else 0


if __name__ == '__main__':
    raise SystemExit(main())
