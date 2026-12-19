"""Experimental voxel connectors for planar splits; dimensions in source units."""
import numpy as np
from .split import split, validate
from .optimize import polydata, triangles
from .repair import repair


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
    radial=sum((coords[i]-center[i])**2 for i in range(3) if i!=axis)
    axial=coords[axis]-position
    out=[]
    for part in sorted(parts,key=lambda p:p[:,:,axis].mean()):
        lower=part[:,:,axis].mean()<position
        image=vtk.vtkImageData(); image.SetOrigin(*origin); image.SetSpacing(step,step,step); image.SetDimensions(*map(int,dims)); image.AllocateScalars(vtk.VTK_UNSIGNED_CHAR,1)
        vtk_to_numpy(image.GetPointData().GetScalars()).fill(1)
        stencil=vtk.vtkPolyDataToImageStencil(); stencil.SetInputData(polydata(part)); stencil.SetOutputOrigin(*origin); stencil.SetOutputSpacing(step,step,step); stencil.SetOutputWholeExtent(image.GetExtent()); stencil.Update()
        mask=vtk.vtkImageStencil(); mask.SetInputData(image); mask.SetStencilConnection(stencil.GetOutputPort()); mask.SetBackgroundValue(0); mask.Update()
        data=vtk_to_numpy(mask.GetOutput().GetPointData().GetScalars()).reshape(tuple(dims[::-1]))
        inward=-axial if lower else axial
        # Require a complete sampled collar and depth, not merely a centroid hit.
        collar=(radial<=(radius+clearance+2*step)**2)&(inward>=2*step)&(inward<=depth+clearance+2*step)
        if not collar.any() or not data[collar].all(): raise ValueError('Connector lacks solid material at the central cut location')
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
