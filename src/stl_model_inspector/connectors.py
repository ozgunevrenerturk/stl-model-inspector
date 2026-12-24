"""Experimental voxel connectors for planar splits; dimensions in source units."""
import numpy as np
from .split import split, validate
from .optimize import polydata, triangles
from .repair import repair


def _solid_center(solid, plane_axes, origin, step, preferred, needed):
    """Keep the preferred centre if it fits; otherwise use the roomiest solid spot.

    ``solid`` marks cut-plane cells backed by material on both sides. A model
    whose middle is a hole or an empty corner still gets a usable location.
    """
    u,v=plane_axes  # solid is indexed [v, u]
    inside=np.argwhere(solid)
    if not len(inside): raise ValueError('No solid material on both sides of this cut; move the plane')
    padded=np.pad(solid,1)
    edge=~padded&(np.roll(padded,1,0)|np.roll(padded,-1,0)|np.roll(padded,1,1)|np.roll(padded,-1,1))
    border=np.argwhere(edge)-1
    clear=np.empty(len(inside))
    for start in range(0,len(inside),512):
        d=inside[start:start+512,None,:]-border[None]
        clear[start:start+512]=np.sqrt((d*d).sum(axis=2).min(axis=1))*step
    where=np.column_stack((origin[u]+inside[:,1]*step,origin[v]+inside[:,0]*step))
    away=np.hypot(where[:,0]-preferred[u],where[:,1]-preferred[v])
    near=int(np.argmin(away))
    result=np.array(preferred,float)
    if away[near]<=step and clear[near]>needed+step: return result
    best=int(np.argmax(clear-1e-6*away))
    if clear[best]<=needed+step:
        raise ValueError(f'Connector does not fit at this cut: it needs {needed+step:.3g} units of solid material around its axis, the widest spot has {clear[best]:.3g}. Use a smaller radius or move the plane')
    result[u],result[v]=where[best]
    return result


def connected_split(t, axis, position, radius, depth, clearance, *, mode='pin', resolution=128):
    import vtk
    from vtk.util.numpy_support import vtk_to_numpy
    if mode not in ('pin','magnet') or not isinstance(resolution,int) or not 32<=resolution<=256:
        raise ValueError('Invalid connector mode or resolution')
    if not np.isfinite([radius,depth,clearance]).all() or min(radius,depth)<=0 or clearance<0:
        raise ValueError('Positive radius/depth and nonnegative clearance required')
    t=np.asarray(t,float); parts=split(t,axis,position)
    lo=t.min(axis=(0,1)); hi=t.max(axis=(0,1)); center=(lo+hi)/2
    step=max(hi-lo)/resolution
    if min(radius,depth)<4*step or clearance<step:
        raise ValueError('Connector undersampled: increase resolution or dimensions; clearance needs at least one cell')
    if min(position-lo[axis],hi[axis]-position)<depth+clearance+3*step:
        raise ValueError('Insufficient material depth')
    origin=lo-3*step; dims=np.ceil((hi-lo)/step).astype(int)+7
    grids=np.ogrid[tuple(slice(0,int(n)) for n in dims[::-1])][::-1]
    coords=[origin[i]+grids[i]*step for i in range(3)]
    axial=coords[axis]-position
    ordered=sorted(parts,key=lambda p:p[:,:,axis].mean())
    masks=[]; solid=None
    for index,part in enumerate(ordered):
        image=vtk.vtkImageData(); image.SetOrigin(*origin); image.SetSpacing(step,step,step); image.SetDimensions(*map(int,dims)); image.AllocateScalars(vtk.VTK_UNSIGNED_CHAR,1)
        vtk_to_numpy(image.GetPointData().GetScalars()).fill(1)
        stencil=vtk.vtkPolyDataToImageStencil(); stencil.SetInputData(polydata(part)); stencil.SetOutputOrigin(*origin); stencil.SetOutputSpacing(step,step,step); stencil.SetOutputWholeExtent(image.GetExtent()); stencil.Update()
        mask=vtk.vtkImageStencil(); mask.SetInputData(image); mask.SetStencilConnection(stencil.GetOutputPort()); mask.SetBackgroundValue(0); mask.Update()
        data=vtk_to_numpy(mask.GetOutput().GetPointData().GetScalars()).reshape(tuple(dims[::-1]))
        inward=np.ravel(-axial if index==0 else axial)
        layers=np.flatnonzero((inward>=2*step)&(inward<=depth+clearance+2*step))
        if not len(layers): raise ValueError('Insufficient material depth')
        deep=np.take(data,layers,axis=2-axis).all(axis=2-axis)
        solid=deep if solid is None else solid&deep
        masks.append((mask,data))
    center=_solid_center(solid,[a for a in (0,1,2) if a!=axis],origin,step,center,radius+clearance+2*step)
    radial=sum((coords[i]-center[i])**2 for i in range(3) if i!=axis)
    out=[]
    for index,(mask,data) in enumerate(masks):
        lower=index==0
        inward=-axial if lower else axial
        # Require a complete sampled collar and depth, not merely a centroid hit.
        collar=(radial<=(radius+clearance+2*step)**2)&(inward>=2*step)&(inward<=depth+clearance+2*step)
        if not collar.any() or not data[collar].all(): raise ValueError('Connector lacks solid material at the cut')
        if lower and mode=='pin':
            feature=(radial<=radius**2)&(axial>=-2*step)&(axial<=depth)
            data[feature]=1
        else:
            feature=(radial<=(radius+clearance)**2)&(inward>=-2*step)&(inward<=depth+clearance)
            data[feature]=0
        mask.GetOutput().GetPointData().GetScalars().Modified()
        op=vtk.vtkFlyingEdges3D(); op.SetInputConnection(mask.GetOutputPort()); op.SetValue(0,.5); op.Update()
        q,_=repair(triangles(op.GetOutput()),fill_holes=False); validate(q); out.append(q)
    return out
