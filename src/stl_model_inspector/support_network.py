"""Bounded implicit support networks. Geometry only, not print certification."""
import numpy as np
from .core import inspect
from .optimize import triangles

NETWORKS=('tree-network','cathedral-network','gyroid-tpms','adaptive-network')

def network(tips, bed, radius, style):
    import vtk
    from vtk.util.numpy_support import numpy_to_vtk
    p=np.asarray(tips,float)
    if style not in NETWORKS or p.ndim!=2 or p.shape[1]!=3 or not 1<=len(p)<=8 or not np.isfinite(p).all() or not np.isfinite([bed,radius]).all() or radius<=0 or np.min(p[:,2])<=bed+radius: raise ValueError('Invalid network dimensions')
    center=p[:,:2].mean(axis=0); h=float(p[:,2].min()-bed)
    if style=='adaptive-network': style='tree-network' if len(p)>1 else 'gyroid-tpms'
    segments=[]
    if style=='tree-network':
        joint=np.r_[center,bed+.45*h]; segments.append((np.r_[center,bed],joint,radius))
        segments.extend((joint,b,.55*radius) for b in p)
    elif style=='cathedral-network':
        for b in p:
            foot=np.r_[b[:2]+(b[:2]-center)*.5,bed]; mid=(foot+b)/2; mid[:2]=(mid[:2]+center)/2
            segments.extend([(foot,mid,.7*radius),(mid,b,.7*radius)])
        if len(p)>1:
            for a,b in zip(p[:-1],p[1:]):
                mid=(a+b)/2; mid[2]=bed+.8*h
                segments.extend([(a,mid,.55*radius),(mid,b,.55*radius)])
    else:
        segments=[(np.r_[b[:2],bed],b,radius) for b in p]
    ends=np.array([v for a,b,r in segments for v in (a,b)])
    step=radius/5; lo=ends.min(axis=0)-2*radius; hi=ends.max(axis=0)+2*radius
    dims=np.ceil((hi-lo)/step).astype(int)+1
    if np.prod(dims.astype(float))>3_000_000: raise ValueError('Network grid budget exceeded')
    z,y,x=np.ogrid[:dims[2],:dims[1],:dims[0]]; x=x*step+lo[0];y=y*step+lo[1];z=z*step+lo[2]
    field=np.full(tuple(dims[::-1]),-np.inf,dtype=np.float32)
    for a,b,r in segments:
        d=b-a; u=np.clip(((x-a[0])*d[0]+(y-a[1])*d[1]+(z-a[2])*d[2])/np.dot(d,d),0,1)
        f=r-np.sqrt((x-a[0]-u*d[0])**2+(y-a[1]-u*d[1])**2+(z-a[2]-u*d[2])**2)
        np.maximum(field,f,out=field)
    if style=='gyroid-tpms':
        k=np.pi/radius; X=(x-center[0])*k;Y=(y-center[1])*k;Z=(z-bed)*k
        g=np.sin(X)*np.cos(Y)+np.sin(Y)*np.cos(Z)+np.sin(Z)*np.cos(X)
        field=np.minimum(field,(.65-np.abs(g))*radius)
    field=np.minimum(field,np.minimum(z-bed,p[:,2].max()-z))
    # Keep tips from protruding above their own target height via a global conservative cap.
    field=np.minimum(field,p[:,2].min()-z)
    image=vtk.vtkImageData();image.SetOrigin(*lo);image.SetSpacing(step,step,step);image.SetDimensions(*map(int,dims));image.GetPointData().SetScalars(numpy_to_vtk(np.ascontiguousarray(field,dtype=np.float32).ravel(),deep=True))
    op=vtk.vtkFlyingEdges3D();op.SetInputData(image);op.SetValue(0,0.00001*radius);op.Update();q=triangles(op.GetOutput());r=inspect(q)
    if r['signed_volume_candidate'] is not None and r['signed_volume_candidate']<0:q=q[:,::-1].copy();r=inspect(q)
    if not r['closed_consistent_edges'] or not r['signed_volume_candidate'] or r['signed_volume_candidate']<=0:raise ValueError('Network failed topology checks')
    return q,dict(style=style,grid_spacing=step,segments=len(segments),after=r)
