"""Bounded standalone periodic lattice, not a structural optimizer."""
import numpy as np
from .optimize import triangles
from .split import validate

def lattice(dimensions, pitch=5., radius=.8, style='cubic'):
    import vtk
    from vtk.util.numpy_support import numpy_to_vtk
    d=np.asarray(dimensions,float)
    if d.shape!=(3,) or not np.isfinite([*d,pitch,radius]).all() or min(d)<=0 or not 0<radius<pitch/3 or style not in ('cubic','gyroid'): raise ValueError('Invalid lattice parameters')
    step=radius/4; counts=np.ceil(d/step)+5
    if np.prod(counts)>3000000: raise ValueError('Lattice grid budget exceeded')
    nx,ny,nz=counts.astype(int); z,y,x=np.ogrid[:nz,:ny,:nx]; x=(x-2)*step;y=(y-2)*step;z=(z-2)*step
    if style=='cubic':
        a,b,c=[abs((v+pitch/2)%pitch-pitch/2) for v in (x,y,z)]
        field=radius-np.minimum(np.minimum(np.sqrt(a*a+b*b),np.sqrt(a*a+c*c)),np.sqrt(b*b+c*c))
    else:
        k=2*np.pi/pitch; a,b,c=x*k,y*k,z*k
        field=radius-abs(np.sin(a)*np.cos(b)+np.sin(b)*np.cos(c)+np.sin(c)*np.cos(a))/k
    for v,limit in zip((x,y,z),d): field=np.minimum(field,np.minimum(v,limit-v))
    im=vtk.vtkImageData(); im.SetOrigin(*([-2*step]*3)); im.SetSpacing(*([step]*3)); im.SetDimensions(nx,ny,nz); im.GetPointData().SetScalars(numpy_to_vtk(np.ascontiguousarray(field,dtype=np.float32).ravel(),deep=True))
    op=vtk.vtkFlyingEdges3D();op.SetInputData(im);op.SetValue(0,step*1e-4);op.Update(); q=triangles(op.GetOutput())
    if np.einsum('ij,ij->i',q[:,0],np.cross(q[:,1],q[:,2])).sum()<0:q=q[:,::-1].copy()
    validate(q);return q
