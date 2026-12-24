"""Bounded planar splitting using the existing VTK mesh adapter."""
import numpy as np
from .core import inspect, MAX_FACES
from .optimize import polydata, triangles
from .repair import export_stl, repair


def validate(t):
    r=inspect(t,topology_only=True)
    if not r['closed_consistent_edges'] or r.get('non_manifold_vertices') != 0 or not (r['signed_volume_candidate'] or 0)>0:
        raise ValueError('Split requires a closed, positive-volume, vertex-manifold mesh within topology limits')
    return r


def split(t, axis, position):
    import vtk
    t=np.asarray(t,dtype=float)
    before=validate(t)
    if axis not in (0,1,2) or not np.isfinite(position): raise ValueError('Invalid cutting plane')
    lo,hi=t[:,:,axis].min(),t[:,:,axis].max()
    if not lo+1e-5<position<hi-1e-5: raise ValueError('Plane must be inside model bounds')
    out=[]
    for sign in (-1,1):
        plane=vtk.vtkPlane(); origin=[0.,0.,0.]; origin[axis]=float(position); plane.SetOrigin(origin)
        normal=[0.,0.,0.]; normal[axis]=sign; plane.SetNormal(normal)
        planes=vtk.vtkPlaneCollection(); planes.AddItem(plane)
        op=vtk.vtkClipClosedSurface(); op.SetInputData(polydata(t)); op.SetClippingPlanes(planes); op.SetTolerance(1e-7); op.GenerateFacesOn(); op.Update()
        q=triangles(op.GetOutput()); q,_=repair(q,fill_holes=True); r=validate(q); out.append((q,r))
    total=sum(r['signed_volume_candidate'] for _,r in out)
    if abs(total-before['signed_volume_candidate'])>max(1e-8,abs(before['signed_volume_candidate'])*1e-5): raise ValueError('Split failed volume conservation check')
    return [q for q,_ in out]


def fit_parts(t, dimensions, max_parts=64):
    dims=np.asarray(dimensions,dtype=float)
    if dims.shape!=(3,) or not np.isfinite(dims).all() or (dims<=0).any(): raise ValueError('Positive XYZ build dimensions required')
    validate(t)
    # Try alternate axis orders when a cap triangulation fails on a later cut.
    import itertools
    for order in itertools.permutations(range(3)):
        pending=[np.asarray(t)]; done=[]
        try:
            while pending:
                q=pending.pop(); lo=q.min(axis=(0,1)); hi=q.max(axis=(0,1)); ratio=(hi-lo)/dims
                axes=[a for a in order if ratio[a]>1+1e-9]
                if not axes: done.append(q); continue
                if len(done)+len(pending)+2>max_parts: raise ValueError('Part budget exceeded')
                for axis in axes:
                    for fraction in (.5,.49,.51,.47,.53,.4,.6):
                        try: children=split(q,axis,lo[axis]+fraction*(hi[axis]-lo[axis])); break
                        except ValueError: continue
                    else: continue
                    break
                else: raise ValueError('No validated cut found')
                pending.extend(children)
                if sum(len(x) for x in pending+done)>MAX_FACES: raise ValueError('Total face budget exceeded')
            return done
        except ValueError:
            continue
    raise ValueError('No validated build-volume partition found within retry budget')


def scale(t, factors):
    f=np.asarray(factors,dtype=float)
    if f.shape!=(3,) or not np.isfinite(f).all() or (f<=0).any(): raise ValueError('Positive XYZ scale required')
    q=np.asarray(t,dtype=float)*f
    if not np.isfinite(q).all(): raise ValueError('Scale overflow')
    return q


def export_parts(folder, parts):
    from pathlib import Path
    import tempfile, shutil
    target=Path(folder)
    if target.exists(): raise FileExistsError(str(target))
    stage=Path(tempfile.mkdtemp(prefix='.split-',dir=target.parent))
    try:
        for i,q in enumerate(parts,1): export_stl(stage/f'part-{i:03d}.stl',q)
        if target.exists(): raise FileExistsError(str(target))
        stage.chmod(0o755); stage.rename(target)
    finally:
        if stage.exists(): shutil.rmtree(stage)
    return target
