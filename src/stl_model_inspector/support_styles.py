"""Decorative support bodies that keep a narrow contact tip on any slope.

``web/prep.js`` holds the same shapes for the browser. Every body stays inside
the round envelope returned by ``support_profiles.pin_column``, so testing that
envelope for collisions also covers the decorated shape.
"""
import numpy as np

SIDES = 24
# Networks start as single columns in these styles and are joined afterwards.
NETWORK_BODY = {'tree-network': 'tree', 'adaptive-network': 'tree', 'cathedral-network': 'cathedral', 'gyroid-tpms': 'gyroid'}

# Offered to people, in gallery order. Older names stay valid in the API.
GALLERY = {
    'normal': 'Simple', 'tree-network': 'Tree', 'cathedral-network': 'Cathedral', 'snap': 'Snap-off',
    'honeycomb': 'Honeycomb', 'spiral': 'Spiral', 'gyroid': 'Gyroid', 'origami': 'Origami',
    'accordion': 'Accordion', 'ribcage': 'Ribcage', 'diamond': 'Diamond', 'hybrid': 'Hybrid',
}


def _polygon(sides, angle):
    step = 2 * np.pi / sides
    return np.cos(step / 2) / np.cos(np.mod(angle, step) - step / 2)


def _zigzag(v):
    return np.abs(np.mod(v, 1.) * 2 - 1)


def outline(style, a, s, u, left, custom=None):
    """Radius share (0-1) at angle ``a``; ``s`` and ``left`` are radii from the ends."""
    if style == 'snap':
        return np.full_like(a, .45 if .4 < left < 1.1 else 1.)
    if style == 'honeycomb':
        return _polygon(6, a)
    if style == 'cathedral':
        return np.ones_like(a) if np.mod(s, 6.) < .8 else .62 + .3 * np.abs(np.cos(3 * a))
    if style == 'tree':
        return (1 - .35 * u) * (.88 + .12 * np.cos(5 * a + s * .4))
    if style == 'accordion':
        return np.full_like(a, .55 + .45 * _zigzag(s / 1.6))
    if style == 'origami':
        return _polygon(4, a + _zigzag(s / 4) * np.pi / 4)
    if style == 'ribcage':
        return np.full_like(a, .5 + .5 * np.sqrt(np.abs(np.sin(np.pi * s / 1.6))))
    if style == 'gyroid':
        return .7 + .15 * np.sin(3 * a + 1.6 * s) + .15 * np.cos(3 * a - 1.1 * s)
    if style == 'hybrid':
        return (1 - .25 * u) * (.8 + .2 * np.cos(6 * a + s))
    if style == 'spiral':
        return .68 + .32 * np.cos(2 * (a - .7 * s))
    if style == 'diamond':
        return _polygon(4, a) * (.6 + .4 * _zigzag(s / 3))
    if style == 'custom':
        c = dict(sides=12, twist=0., taper=1.) | (custom or {})
        return _polygon(int(c['sides']), a - np.deg2rad(c['twist']) * u) * (1 + (c['taper'] - 1) * u)
    return np.ones_like(a)


def _loft(x, y, heights, radii):
    """Closed solid from rings; ``radii`` has one row of SIDES values per height."""
    n = radii.shape[1]
    a = np.arange(n) * 2 * np.pi / n
    rings = np.stack((x + radii * np.cos(a), y + radii * np.sin(a), np.repeat(np.asarray(heights)[:, None], n, axis=1)), axis=2)
    nxt = np.roll(rings, -1, axis=1)
    sides = np.concatenate((np.stack((rings[:-1], nxt[:-1], nxt[1:]), axis=2), np.stack((rings[:-1], nxt[1:], rings[1:]), axis=2))).reshape(-1, 3, 3)
    low, high = np.broadcast_to([x, y, heights[0]], (n, 3)), np.broadcast_to([x, y, heights[-1]], (n, 3))
    return np.concatenate((sides, np.stack((low, nxt[0], rings[0]), axis=1), np.stack((high, rings[-1], nxt[-1]), axis=1)))


def styled_column(x, y, bottom, top, radius, contact, style, *, pointed_base=False, foot=None, custom=None):
    """Same outline as pin_column, with the decorated body between its ends."""
    height = top - bottom
    cone = min(2. * radius, height * (.4 if pointed_base else .7))
    body = min(radius, contact + cone / 2)
    a = np.arange(SIDES) * 2 * np.pi / SIDES
    ends, start = [], bottom
    if pointed_base:
        ends, start = [(bottom, contact)], bottom + cone
    elif foot and height > 1.5:
        ends, start = [(bottom, foot), (bottom + min(.6, .15 * height), foot)], bottom + min(1.6, .28 * height)
    stop = top - cone
    heights, radii = [z for z, _ in ends], [np.full(SIDES, r) for _, r in ends]
    span = max(stop - start, 0.)
    steps = 1 if style in ('normal', 'honeycomb') else int(np.clip(np.ceil(span / (.25 * radius)), 1, 80))
    for z in np.linspace(start, stop, steps + 1) if span > 1e-9 else [start]:
        heights.append(z)
        radii.append(body * outline(style, a, (z - start) / radius, (z - start) / (span or 1.), (stop - z) / radius, custom))
    heights.append(top)
    radii.append(np.full(SIDES, contact))
    return _loft(x, y, heights, np.asarray(radii))


def tube(p, q, r0, r1, sides=12):
    """Closed straight branch between two points."""
    p, q = np.asarray(p, float), np.asarray(q, float)
    axis = (q - p) / np.linalg.norm(q - p)
    u = np.cross(axis, [0., 0., 1.] if abs(axis[2]) < .9 else [1., 0., 0.])
    u /= np.linalg.norm(u)
    v = np.cross(axis, u)
    a = np.arange(sides) * 2 * np.pi / sides
    ring = np.cos(a)[:, None] * u + np.sin(a)[:, None] * v
    low, high = p + r0 * ring, q + r1 * ring
    low2, high2 = np.roll(low, -1, axis=0), np.roll(high, -1, axis=0)
    ends = np.broadcast_to(p, low.shape), np.broadcast_to(q, low.shape)
    return np.concatenate([np.stack(f, axis=1) for f in ((low, low2, high2), (low, high2, high), (ends[0], low2, low), (ends[1], high, high2))])


def merge_trees(columns, radius, contact, floor_at, clear):
    """Join neighbouring columns into branching trees where the room allows it.

    ``floor_at(x, y, z)`` returns (base height, stands on model) or None and
    ``clear(mesh)`` tells whether a mesh stays off the model.
    """
    out, waiting = [], list(columns)
    while waiting:
        seed = waiting.pop(0)
        near = [c for c in waiting if np.hypot(c['x'] - seed['x'], c['y'] - seed['y']) < 14 * radius and abs(c['top'] - seed['top']) < 8 * radius]
        near.sort(key=lambda c: np.hypot(c['x'] - seed['x'], c['y'] - seed['y']))
        tree, group = None, [seed, *near[:6]]
        while len(group) > 1 and tree is None:
            tree = _tree(group, radius, contact, floor_at, clear)
            if tree is None:
                group.pop()
        if tree is None:
            out.append(seed)
            continue
        waiting = [c for c in waiting if not any(c is g for g in group)]
        out.append(tree)
    return out


def _tree(group, radius, contact, floor_at, clear):
    x, y = np.mean([c['x'] for c in group]), np.mean([c['y'] for c in group])
    starts = []
    for c in group:
        stub = min(3 * radius, .3 * (c['top'] - c['bottom']))
        starts.append(np.array([c['x'], c['y'], c['top'] - stub]))
    joint = min(s[2] - np.hypot(s[0] - x, s[1] - y) for s in starts) - .5 * radius
    base = floor_at(x, y, joint)
    if base is None or joint - base[0] < 3 * radius:
        return None
    bottom, on_model = base
    trunk = 1.3 * radius
    if on_model:
        rings = [(bottom, contact), (bottom + 2 * trunk, trunk)] if joint - bottom > 3 * trunk else [(bottom, contact), (bottom + .6 * (joint - bottom), .6 * trunk)]
    else:
        rings = [(bottom, 2.2 * trunk), (bottom + .6, 2.2 * trunk), (bottom + min(2., .5 * (joint - bottom)), trunk)]
    rings.append((joint + .4 * radius, .8 * trunk))
    a = np.arange(SIDES) * 2 * np.pi / SIDES
    parts = [_loft(x, y, [z for z, _ in rings], np.array([r * (np.ones(SIDES) if i in (0, len(rings) - 1) else .92 + .08 * np.cos(5 * a)) for i, (_, r) in enumerate(rings)]))]
    for k, (c, s) in enumerate(zip(group, starts)):
        parts.append(_loft(c['x'], c['y'], [s[2], c['top'] - min(1.5 * radius, .7 * (c['top'] - s[2])), c['top']], np.outer([.6 * radius, .6 * radius, contact], np.ones(SIDES))))
        way = s - [x, y, joint]
        far = np.linalg.norm(way)
        parts.append(tube([x, y, joint], s + way / far * .4 * radius, (.75 - .012 * k) * radius, .55 * radius))  # unequal starts: opposite branches must not share an edge
    mesh = np.concatenate(parts)
    if not clear(mesh):
        return None
    return dict(mesh=mesh, x=x, y=y, top=joint, bottom=bottom, style='tree-network', route='on-model' if on_model else 'pin', tips=[t for c in group for t in c['tips']], faces=[f for c in group for f in c['faces']])


def add_arches(columns, radius, clear):
    """Brace neighbouring columns with pointed arches; skip any that would touch."""
    count = 0
    links = [0] * len(columns)
    pairs = sorted((np.hypot(a['x'] - b['x'], a['y'] - b['y']), i, j) for i, a in enumerate(columns) for j, b in enumerate(columns[:i]))
    for gap, i, j in pairs:
        if gap > 9 * radius or max(links[i], links[j]) >= 3:
            continue
        a, b = columns[i], columns[j]
        low = max(a['bottom'], b['bottom']) + 1.6
        high = min(a['top'], b['top']) - 2.2 * radius
        if high - low < gap * .8:
            continue
        peak = np.array([(a['x'] + b['x']) / 2, (a['y'] + b['y']) / 2, high])
        parts = []
        for side, c in enumerate((a, b)):
            w = radius * (1 - .0007 * ((2 * count + side) % 150))  # unequal: arms must not share an edge
            foot = np.array([c['x'], c['y'], high - gap * .8])
            bend = np.array([foot[0] * .7 + peak[0] * .3, foot[1] * .7 + peak[1] * .3, high - gap * .3])
            top = peak + (peak - bend) / np.linalg.norm(peak - bend) * .2 * radius
            parts += [tube(foot, bend, .45 * w, .42 * w), tube(bend - (bend - foot) * .05, top, .43 * w, .38 * w)]
        mesh = np.concatenate(parts)
        if clear(mesh):
            a['mesh'] = np.concatenate((a['mesh'], mesh))
            links[i] += 1
            links[j] += 1
            count += 1
    return count
