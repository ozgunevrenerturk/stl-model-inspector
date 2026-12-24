"""Experimental support profiles sharing the conservative column planner.
All profiles fit inside the original collision envelope. No print certification.
"""
import numpy as np

PROFILES=('normal','snap','honeycomb','cathedral','tree')

def profile_mesh(x,y,bed,tip,radius,style):
    """Closed ring loft; honeycomb is a hexagonal cell with an open axial bore.
    Tree and cathedral are single-stem prototypes, not merged branch networks.
    """
    if style not in PROFILES: raise ValueError('Unknown support profile')
    n=6 if style=='honeycomb' else 16
    profiles={'normal':[(0,1),(1,1)],'snap':[(0,1),(.8,1),(.9,.35),(1,.35)],'tree':[(0,1),(.35,.65),(.75,.45),(1,.25)],'cathedral':[(0,1),(.25,.85),(.5,.65),(.75,.4),(1,.18)],'honeycomb':[(0,1),(1,1)]}
    a=np.arange(n)*2*np.pi/n; xy=np.stack([np.cos(a),np.sin(a)],axis=1)
    rings=[np.column_stack([xy*radius*r+[x,y],np.full(n,bed+(tip-bed)*z)]) for z,r in profiles[style]]
    faces=[]
    def join(a,b):
        for i in range(n):
            j=(i+1)%n; faces.extend([[a[i],a[j],b[j]],[a[i],b[j],b[i]]])
    for a,b in zip(rings,rings[1:]):join(a,b)
    if style=='honeycomb':
        inner=[np.column_stack([xy*radius*.55+[x,y],np.full(n,z)]) for z in (bed,tip)]
        join(inner[1],inner[0]);join(rings[-1],inner[1]);join(inner[0],rings[0])
    else:
        for i in range(n):
            j=(i+1)%n;faces.extend([[[x,y,bed],rings[0][j],rings[0][i]],[[x,y,tip],rings[-1][i],rings[-1][j]]])
    return np.asarray(faces,dtype=float)

# Continuous closed wall profiles, bounded by the same collision envelope.
PROFILES += ('accordion','origami','ribcage','gyroid','hybrid','spiral','diamond')
_legacy_profile = profile_mesh

def profile_mesh(x,y,bed,tip,radius,style):
    if style not in PROFILES: raise ValueError('Unknown support profile')
    if not np.isfinite([x,y,bed,tip,radius]).all() or tip<=bed or radius<=0: raise ValueError('Invalid profile dimensions')
    if style in PROFILES[:5]: return _legacy_profile(x,y,bed,tip,radius,style)
    if style in ('spiral','diamond'):
        from .support_designer import design
        q,_=design(height=tip-bed,radius=radius,wall=.22*radius,sides=6 if style=='spiral' else 4,twist=360 if style=='spiral' else 90,levels=65 if style=='spiral' else 17)
        return q+[x,y,bed]
    n=8 if style=='origami' else 32
    levels=17 if style!='gyroid' else 33
    a=np.arange(n)*2*np.pi/n
    outer=[]; inner=[]
    for k,z in enumerate(np.linspace(0,1,levels)):
        if style=='accordion': r=np.full(n,.72+.22*(-1)**k)
        elif style=='origami': r=.76+.18*np.cos(4*a+k*np.pi)
        elif style=='ribcage': r=.78+.15*np.cos(8*a)*np.cos(4*np.pi*z)
        elif style=='gyroid': r=.76+.16*np.sin(3*a+4*np.pi*z)
        else: r=.88-.25*z+.08*np.cos(6*a+2*np.pi*z)
        for rings,rr in ((outer,r),(inner,r-.22)):
            rings.append(np.column_stack((x+radius*rr*np.cos(a),y+radius*rr*np.sin(a),np.full(n,bed+(tip-bed)*z))))
    faces=[]
    def join(a,b):
        for i in range(n):
            j=(i+1)%n; faces.extend([[a[i],a[j],b[j]],[a[i],b[j],b[i]]])
    for k in range(levels-1):
        join(outer[k],outer[k+1]);join(inner[k+1],inner[k])
    join(outer[-1],inner[-1]);join(inner[0],outer[0])
    return np.asarray(faces)


def profile_mesh_between(base, tip, radius, style="normal"):
    """Create a closed, straight angled support from a bed point to a tip.

    This is an experimental alternate carrier path. It is collision-checked
    against the source model before it is retained and is not a mechanically
    validated or slicer-generated support.
    """
    base = np.asarray(base, dtype=float)
    tip = np.asarray(tip, dtype=float)
    if (
        base.shape != (3,)
        or tip.shape != (3,)
        or not np.isfinite(base).all()
        or not np.isfinite(tip).all()
        or not np.isfinite(radius)
        or radius <= 0
    ):
        raise ValueError("Invalid angled support dimensions")
    axis_vector = tip - base
    length = float(np.linalg.norm(axis_vector))
    if length <= 0:
        raise ValueError("Angled support length must be positive")
    axis = axis_vector / length
    world_up = np.array([0.0, 0.0, 1.0])
    rotation_axis = np.cross(world_up, axis)
    axis_sine = float(np.linalg.norm(rotation_axis))
    axis_cosine = float(np.clip(np.dot(world_up, axis), -1.0, 1.0))
    if axis_sine > 1e-12:
        rotation_axis /= axis_sine
    else:
        rotation_axis = np.array([1.0, 0.0, 0.0])

    if style not in PROFILES:
        raise ValueError("Unknown support profile")
    n = 6 if style == "honeycomb" else 16
    if style == "normal":
        profile = [(0.0, 1.0), (0.75, 0.75), (1.0, 0.25)]
    elif style == "honeycomb":
        profile = [(0.0, 1.0), (1.0, 1.0)]
    elif style == "snap":
        profile = [(0.0, 1.0), (0.8, 1.0), (0.9, 0.35), (1.0, 0.35)]
    elif style == "tree":
        profile = [(0.0, 1.0), (0.35, 0.65), (0.75, 0.45), (1.0, 0.25)]
    elif style == "cathedral":
        profile = [(0.0, 1.0), (0.25, 0.85), (0.5, 0.65), (0.75, 0.4), (1.0, 0.18)]
    else:
        profile = [(0.0, 1.0), (0.35, 0.82), (0.7, 0.7), (1.0, 0.55)]

    angles = np.arange(n) * 2 * np.pi / n
    rings = []
    for fraction, scale in profile:
        rotation_angle = np.arctan2(axis_sine, axis_cosine) * fraction
        c = np.cos(rotation_angle)
        si = np.sin(rotation_angle)
        kx, ky, kz = rotation_axis
        rotation = np.array([
            [c + kx * kx * (1 - c), kx * ky * (1 - c) - kz * si, kx * kz * (1 - c) + ky * si],
            [ky * kx * (1 - c) + kz * si, c + ky * ky * (1 - c), ky * kz * (1 - c) - kx * si],
            [kz * kx * (1 - c) - ky * si, kz * ky * (1 - c) + kx * si, c + kz * kz * (1 - c)],
        ])
        u = rotation @ np.array([1.0, 0.0, 0.0])
        v = rotation @ np.array([0.0, 1.0, 0.0])
        radial = np.cos(angles)[:, None] * u + np.sin(angles)[:, None] * v
        rings.append(base + fraction * axis_vector + radial * (radius * scale))
    faces = []
    for first, second in zip(rings, rings[1:]):
        for index in range(n):
            following = (index + 1) % n
            faces.extend([
                [first[index], first[following], second[following]],
                [first[index], second[following], second[index]],
            ])
    for index in range(n):
        following = (index + 1) % n
        faces.extend([
            [base, rings[0][following], rings[0][index]],
            [tip, rings[-1][index], rings[-1][following]],
        ])
    result = np.asarray(faces, dtype=float)
    from .core import inspect

    report = inspect(result)
    if not report["closed_consistent_edges"]:
        raise ValueError("Angled support failed closed-edge validation")
    if report["signed_volume_candidate"] is not None and report["signed_volume_candidate"] < 0:
        result = result[:, ::-1].copy()
    return result


def pin_column(x, y, bottom, top, radius, contact, *, pointed_base=False, foot=None):
    """Round column with a narrow contact cone; optionally cone-ended at the base.

    A full-width flat top cannot get within ``gap`` of a sloped or curved
    surface without cutting into it. Tapering to ``contact`` radius can.
    """
    height = top - bottom
    if not np.isfinite([x, y, bottom, top, radius, contact]).all() or height <= 0 or not 0 < contact <= radius:
        raise ValueError('Invalid pin column dimensions')
    cone = min(2.0 * radius, height * (0.4 if pointed_base else 0.7))
    # Short columns get slimmer so the cone keeps its 2:1 slope or steeper.
    body = min(radius, contact + cone / 2)
    levels = [(bottom, contact), (bottom + cone, body)] if pointed_base else [(bottom, body)]
    if foot and not pointed_base and height > 1.5:  # wider first layers for grip
        levels = [(bottom, foot), (bottom + min(.6, .15 * height), foot), (bottom + min(1.6, .28 * height), body)]
    levels += [(top - cone, body), (top, contact)]
    n = 16
    a = np.arange(n) * 2 * np.pi / n
    rings = [np.column_stack((x + r * np.cos(a), y + r * np.sin(a), np.full(n, z))) for z, r in levels]
    faces = []
    for low, high in zip(rings, rings[1:]):
        for i in range(n):
            j = (i + 1) % n
            faces.extend([[low[i], low[j], high[j]], [low[i], high[j], high[i]]])
    for i in range(n):
        j = (i + 1) % n
        faces.extend([[[x, y, bottom], rings[0][j], rings[0][i]], [[x, y, top], rings[-1][i], rings[-1][j]]])
    return np.asarray(faces, dtype=float)
