"""Explicit mesh candidates using VTK (desktop extra); no physical sealing guarantee."""
import numpy as np
from .core import inspect, MAX_FACES, MAX_TOPOLOGY_FACES
from .repair import repair


def polydata(t):
    import vtk
    from vtk.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
    v,f=np.unique(np.asarray(t).reshape(-1,3),axis=0,return_inverse=True)
    p=vtk.vtkPoints(); p.SetData(numpy_to_vtk(v,deep=True))
    cells=vtk.vtkCellArray(); cells.SetData(numpy_to_vtkIdTypeArray(np.arange(0,len(f)+1,3,dtype=np.int64),deep=True),numpy_to_vtkIdTypeArray(f.astype(np.int64),deep=True))
    mesh=vtk.vtkPolyData(); mesh.SetPoints(p); mesh.SetPolys(cells); return mesh


def triangles(mesh):
    import vtk
    from vtk.util.numpy_support import vtk_to_numpy
    tr=vtk.vtkTriangleFilter(); tr.SetInputData(mesh); tr.PassLinesOff(); tr.PassVertsOff(); tr.Update(); m=tr.GetOutput()
    n=m.GetNumberOfPolys()
    if not 0<n<=MAX_FACES: raise ValueError('Candidate face count outside supported limits')
    return vtk_to_numpy(m.GetPoints().GetData())[vtk_to_numpy(m.GetPolys().GetConnectivityArray()).reshape(-1,3)].astype(float)


def transform(t, mode, *, tolerance=1e-5, reduction=.5, resolution=128, hole_radius=None, iterations=10, passband=.1, offset=None, max_sampled_deviation=None, region=None):
    if mode=='advanced-repair':
        from .repair import advanced_repair
        return advanced_repair(t,hole_radius=hole_radius,max_sampled_deviation=max_sampled_deviation)
    import vtk
    if max_sampled_deviation is not None and (not np.isfinite(max_sampled_deviation) or max_sampled_deviation<0): raise ValueError('Invalid deviation limit')
    before=inspect(t,tolerance)
    clean,_=repair(t,tolerance,fill_holes=False)
    mesh=polydata(clean)
    if mode=='fill':
        if hole_radius is None or not np.isfinite(hole_radius) or hole_radius<=0: raise ValueError('Positive maximum hole radius required')
        op=vtk.vtkFillHolesFilter(); op.SetInputData(mesh); op.SetHoleSize(hole_radius); op.Update()
    elif mode=='reduce':
        if not 0<reduction<1: raise ValueError('Reduction must be between 0 and 1')
        op=vtk.vtkDecimatePro(); op.SetInputData(mesh); op.SetTargetReduction(reduction); op.PreserveTopologyOn(); op.SplittingOff(); op.BoundaryVertexDeletionOff(); op.Update()
    elif mode=='smooth':
        if not np.isfinite(passband) or not 0<passband<=2: raise ValueError('Passband must be in (0, 2]')
        if not isinstance(iterations,int) or not 1<=iterations<=100: raise ValueError('Iterations must be 1–100')
        op=vtk.vtkWindowedSincPolyDataFilter(); op.SetInputData(mesh); op.SetNumberOfIterations(iterations); op.SetPassBand(passband); op.BoundarySmoothingOff(); op.FeatureEdgeSmoothingOff(); op.NonManifoldSmoothingOff(); op.NormalizeCoordinatesOn(); op.Update()
    elif mode in ('remesh','thicken','watertight','local-thicken','hollow'):
        if not isinstance(resolution,int) or not 16<=resolution<=256: raise ValueError('Grid resolution must be 16–256')
        lo=clean.min(axis=(0,1)); hi=clean.max(axis=(0,1)); step=float(max(hi-lo)/resolution)
        if not np.isfinite(step) or step<=0: raise ValueError('Invalid grid spacing')
        radius_steps = None
        margin_steps = 3
        if mode in ('thicken', 'local-thicken','hollow'):
            if not before['closed_consistent_edges'] or not before['signed_volume_candidate'] or before['signed_volume_candidate']<=0:
                raise ValueError('Thickening requires closed positive-volume mesh')
            if offset is None or not np.isfinite(offset) or offset <= 0:
                raise ValueError('Offset must be positive and finite')
            radius_steps = int(np.ceil(float(offset) / step))
            if radius_steps > 64:
                raise ValueError('Offset exceeds the 64-cell safety limit for voxel thickening')
            margin_steps = radius_steps + 3
        origin=lo-margin_steps*step; dims=np.ceil((hi-lo)/step).astype(int)+2*margin_steps+1
        image=vtk.vtkImageData(); image.SetOrigin(*origin); image.SetSpacing(step,step,step); image.SetDimensions(*map(int,dims)); image.AllocateScalars(vtk.VTK_UNSIGNED_CHAR,1)
        from vtk.util.numpy_support import vtk_to_numpy
        vtk_to_numpy(image.GetPointData().GetScalars()).fill(1)
        stencil=vtk.vtkPolyDataToImageStencil(); stencil.SetInputData(mesh); stencil.SetOutputOrigin(*origin); stencil.SetOutputSpacing(step,step,step); stencil.SetOutputWholeExtent(image.GetExtent()); stencil.Update()
        mask=vtk.vtkImageStencil(); mask.SetInputData(image); mask.SetStencilConnection(stencil.GetOutputPort()); mask.SetBackgroundValue(0); mask.Update()
        port=mask.GetOutputPort()
        if mode in ('thicken','local-thicken'):
            k = 2 * radius_steps + 1
            dilate=vtk.vtkImageDilateErode3D(); dilate.SetInputConnection(port); dilate.SetDilateValue(1); dilate.SetErodeValue(0); dilate.SetKernelSize(k,k,k); dilate.Update(); port=dilate.GetOutputPort()
            if mode=='local-thicken':
                bounds=np.asarray(region,dtype=float)
                if bounds.shape!=(2,3) or not np.isfinite(bounds).all() or not (bounds[1]>bounds[0]).all(): raise ValueError('Region requires two ordered XYZ corners')
                original=vtk_to_numpy(mask.GetOutput().GetPointData().GetScalars()).reshape(tuple(dims[::-1]))
                expanded=vtk_to_numpy(dilate.GetOutput().GetPointData().GetScalars()).reshape(tuple(dims[::-1]))
                zz,yy,xx=np.ogrid[:dims[2],:dims[1],:dims[0]]
                inside=np.ones(tuple(dims[::-1]),dtype=bool)
                for axis,grid in enumerate((xx,yy,zz)):
                    coord=origin[axis]+grid*step;inside &= (coord>=bounds[0,axis])&(coord<=bounds[1,axis])
                expanded[~inside]=original[~inside]
                dilate.GetOutput().GetPointData().GetScalars().Modified()
        if mode=='hollow':
            original=vtk_to_numpy(mask.GetOutput().GetPointData().GetScalars())
            erode=vtk.vtkImageDilateErode3D(); erode.SetInputConnection(port); erode.SetDilateValue(0); erode.SetErodeValue(1)
            k=2*radius_steps+1; erode.SetKernelSize(k,k,k); erode.Update()
            inner=vtk_to_numpy(erode.GetOutput().GetPointData().GetScalars())
            if not inner.any(): raise ValueError('No cavity remains at this wall thickness')
            original[inner!=0]=0; mask.GetOutput().GetPointData().GetScalars().Modified()
        op=vtk.vtkFlyingEdges3D(); op.SetInputConnection(port); op.SetValue(0,.5); op.Update()
    else: raise ValueError('Unknown mesh operation')
    candidate,details=repair(triangles(op.GetOutput()),tolerance,fill_holes=False)
    after=details['after']
    if mode in ('remesh','thicken','watertight','local-thicken','hollow') and after['signed_volume_candidate'] is not None and after['signed_volume_candidate']<0:
        candidate=candidate[:,::-1].copy(); after=inspect(candidate,tolerance)
    if mode in ('reduce','smooth') and any(after[k]>before[k] for k in ('boundary_edges','non_manifold_edges','winding_conflict_edges')): raise ValueError('Candidate introduces edge defects; rejected')
    if mode in ('remesh','thicken','watertight','local-thicken','hollow') and (not after['closed_consistent_edges'] or after.get('non_manifold_vertices',0)>0): raise ValueError('Reconstruction did not produce closed consistent topology')
    from .advanced import sampled_surface_distance
    distance=sampled_surface_distance(clean,candidate)
    if max_sampled_deviation is not None and any(distance[k]['maximum']>max_sampled_deviation for k in ('first_to_second','second_to_first')): raise ValueError('Candidate exceeds sampled deviation limit')
    if mode in ('remesh','thicken','watertight','local-thicken','hollow') and 'vertex_manifoldness' in after['not_checked'] and len(candidate)<=MAX_TOPOLOGY_FACES:
        after=inspect(candidate,tolerance,topology_only=True)
    if mode in ('remesh','thicken','watertight','local-thicken','hollow') and ('vertex_manifoldness' in after['not_checked'] or after.get('non_manifold_vertices',0)!=0): raise ValueError('Vertex manifoldness not established; candidate rejected')
    if mode in ('remesh','thicken','watertight','local-thicken','hollow') and not (after['signed_volume_candidate'] is not None and after['signed_volume_candidate']>0): raise ValueError('Positive reconstructed volume not established')
    thickening = None
    if mode in ('thicken', 'local-thicken'):
        radius_steps = int(np.ceil(float(offset) / step))
        thickening = {
            'method': 'voxel-grid cubic dilation',
            'requested_offset': float(offset),
            'grid_radius_steps': radius_steps,
            'nominal_axis_offset': float(radius_steps * step),
            'grid_spacing': step,
            'exact_surface_offset': False,
            'region_exterior_preserved': False if mode == 'local-thicken' else None,
        }
    return candidate,dict(
        region_exterior_preserved=False if mode=='local-thicken' else None,
        before=before,
        after=after,
        operation=mode,
        sampled_surface_distance=distance,
        grid_spacing=step if mode in ('remesh','thicken','watertight','local-thicken','hollow') else None,
        thickening=thickening,
        hollowing={"method":"voxel erosion", "nominal_wall":radius_steps*step,"sealed_cavity":True,"exact_wall":False} if mode=="hollow" else None,
    )
