"""Bounded numerical geometry diagnostics; no manufacturing certification."""
import numpy as np


def ray_hits(origin, direction, triangles, eps):
    a=triangles[:,0]; e=triangles[:,1]-a; f=triangles[:,2]-a
    h=np.cross(direction,f); det=np.einsum('ij,ij->i',e,h)
    good=np.abs(det)>eps*eps
    inv=np.divide(1.,det,out=np.zeros_like(det),where=good)
    s=origin-a; u=np.einsum('ij,ij->i',s,h)*inv
    q=np.cross(s,e); v=q@direction*inv; d=np.einsum('ij,ij->i',f,q)*inv
    return d,good & (u>=-1e-9)&(v>=-1e-9)&(u+v<=1+1e-9)


def _paired_ray_hits(origins, directions, triangles, eps):
    """Row-wise ray_hits: ray n against triangle n only."""
    a=triangles[:,0]; e=triangles[:,1]-a; f=triangles[:,2]-a
    h=np.cross(directions,f); det=np.einsum('ij,ij->i',e,h)
    good=np.abs(det)>eps*eps
    inv=np.divide(1.,det,out=np.zeros_like(det),where=good)
    s=origins-a; u=np.einsum('ij,ij->i',s,h)*inv
    q=np.cross(s,e); v=np.einsum('ij,ij->i',q,directions)*inv; d=np.einsum('ij,ij->i',f,q)*inv
    return d,good&(u>=-1e-9)&(v>=-1e-9)&(u+v<=1+1e-9)


def section_segments(triangles, axis, position, tolerance=1e-5):
    """Transverse segments only; coplanar faces and ambiguous touches counted separately."""
    if axis not in (0,1,2) or not np.isfinite(position) or not np.isfinite(tolerance) or tolerance<=0: raise ValueError('Invalid section')
    segments=[]; coplanar=0; ambiguous=0
    triangles=np.asarray(triangles)
    finite=np.isfinite(triangles).all(axis=(1,2))
    d=triangles[:,:,axis]-position
    for t in triangles[finite & (d.min(axis=1)<=tolerance) & (d.max(axis=1)>=-tolerance)]:
        if not np.isfinite(t).all(): continue
        d=t[:,axis]-position
        if np.all(abs(d)<=tolerance): coplanar+=1; continue
        if d.min()>tolerance or d.max()<-tolerance: continue
        points=[]
        for i,j in ((0,1),(1,2),(2,0)):
            if abs(d[i])<=tolerance: points.append(t[i])
            if d[i]*d[j]<0 and min(abs(d[i]),abs(d[j]))>tolerance: points.append(t[i]+(t[j]-t[i])*d[i]/(d[i]-d[j]))
        unique=[]
        for p in points:
            if not any(np.linalg.norm(p-q)<=tolerance for q in unique): unique.append(p)
        if len(unique)==2: segments.append(unique)
        elif unique: ambiguous+=1
    s=np.asarray(segments).reshape(-1,2,3)
    return {'segment_count':len(s),'segment_length_sum':float(np.linalg.norm(s[:,1]-s[:,0],axis=1).sum()),'coplanar_faces':coplanar,'ambiguous_faces':ambiguous,'segments':s.tolist()}


def coplanar_overlap(a, b, eps):
    """Positive-area overlap of coplanar triangles; edge contacts are excluded."""
    n=np.cross(a[1]-a[0],a[2]-a[0]); m=np.cross(b[1]-b[0],b[2]-b[0])
    ln=np.linalg.norm(n); lm=np.linalg.norm(m)
    if min(ln,lm)<=eps**2: return False
    if np.max(np.abs((b-a[0])@(n/ln)))>eps or np.max(np.abs((a-b[0])@(m/lm)))>eps: return False
    axis=int(np.argmax(abs(n))); x=np.delete(a-a[0],axis,axis=1); y=np.delete(b-a[0],axis,axis=1)
    def cross(u,v): return u[0]*v[1]-u[1]*v[0]
    sign=1 if cross(y[1]-y[0],y[2]-y[0])>0 else -1
    poly=list(x)
    for i in range(3):
        start=y[i]; edge=y[(i+1)%3]-start; out=[]
        if not poly: return False
        prev=poly[-1]; dp=sign*cross(edge,prev-start)
        for cur in poly:
            dc=sign*cross(edge,cur-start)
            if (dc>=0)!=(dp>=0): out.append(prev+(cur-prev)*(dp/(dp-dc)))
            if dc>=0: out.append(cur)
            prev,dp=cur,dc
        poly=out
    if len(poly)<3: return False
    area=abs(sum(cross(poly[i],poly[(i+1)%len(poly)]) for i in range(len(poly))))/2
    return bool(area>eps**2)


def intersection_candidates(t, ids, eps, budget=200000):
    """Detect transverse interior edge hits and positive-area coplanar overlap; other contacts unresolved."""
    lo=t.min(axis=1); hi=t.max(axis=1); pairs=[]; checked=0; unresolved=0
    # Sweep on the widest centroid axis; use a native spatial index when available.
    axis=int(np.argmax(np.ptp((lo+hi)/2,axis=0))) if len(t) else 0
    order=np.argsort(lo[:,axis]); sorted_x=lo[order,axis]
    try:
        from vtkmodules.vtkCommonDataModel import vtkStaticCellLocator
        from vtkmodules.vtkCommonCore import vtkIdList
        mesh=triangle_polydata(t); locator=vtkStaticCellLocator(); locator.SetDataSet(mesh); locator.BuildLocator()
    except ImportError:
        locator=None
    normals=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]); norm=np.linalg.norm(normals,axis=1); normals=np.divide(normals,norm[:,None],out=np.zeros_like(normals),where=norm[:,None]>0)

    def narrow(first, second):
        """Vectorised rejection; only plausible pairs reach the scalar tests."""
        nonlocal unresolved
        a,b=t[first],t[second]
        da=np.einsum('nij,nj->ni',b-a[:,:1],normals[first]); db=np.einsum('nij,nj->ni',a-b[:,:1],normals[second])
        keep=~((da.min(axis=1)>eps)|(da.max(axis=1)<-eps)|(db.min(axis=1)>eps)|(db.max(axis=1)<-eps))
        first,second,a,b,da,db=first[keep],second[keep],a[keep],b[keep],da[keep],db[keep]
        coplanar=(abs(da).max(axis=1)<=eps)&(abs(db).max(axis=1)<=eps)
        if coplanar.any():
            # In-plane separating axis: neighbours that only share an edge or a
            # corner cannot overlap by a positive area.
            x,y=a[coplanar],b[coplanar]; n=normals[first[coplanar]]
            separated=np.zeros(len(x),dtype=bool)
            for tri in (x,y):
                axes=np.cross(n[:,None,:],np.roll(tri,-1,axis=1)-tri)
                px=np.einsum('nij,nkj->nki',x,axes); py=np.einsum('nij,nkj->nki',y,axes)
                slack=1e-9*np.maximum(abs(px).max(axis=2),abs(py).max(axis=2))
                separated |= ((px.max(axis=2)<=py.min(axis=2)+slack)|(py.max(axis=2)<=px.min(axis=2)+slack)).any(axis=1)
            for k in np.flatnonzero(coplanar)[~separated]:
                if coplanar_overlap(a[k],b[k],eps): pairs.append([int(ids[first[k]]),int(ids[second[k]])]); coplanar[k]=False; first[k]=-1
        alive=first>=0
        first,second,a,b=first[alive],second[alive],a[alive],b[alive]
        shared=(np.linalg.norm(a[:,:,None]-b[:,None],axis=3)<=eps).any(axis=(1,2)) if len(a) else np.zeros(0,bool)
        unresolved+=int(shared.sum())
        free=np.flatnonzero(~shared)
        if not len(free): return
        hit=np.zeros(len(free),dtype=bool)
        for x,y in ((a[free],b[free]),(b[free],a[free])):
            for m,n in ((0,1),(1,2),(2,0)):
                edge=x[:,n]-x[:,m]; length=np.linalg.norm(edge,axis=1); usable=length>eps
                direction=np.divide(edge,length[:,None],out=np.zeros_like(edge),where=usable[:,None])
                d,ok=_paired_ray_hits(x[:,m],direction,y,eps)
                hit |= usable&ok&(d>eps)&(d<length-eps)
        pairs.extend([int(ids[first[k]]),int(ids[second[k]])] for k in free[hit])
        unresolved+=int((~hit).sum())

    pending=[]; waiting=0; complete=True
    def flush():
        nonlocal pending,waiting
        if pending: narrow(np.concatenate([np.full(len(js),i) for i,js in pending]),np.concatenate([js for _,js in pending]))
        pending=[]; waiting=0
    for k,i in enumerate(order):
        if locator is not None:
            found=vtkIdList(); bounds=(lo[i,0]-eps,hi[i,0]+eps,lo[i,1]-eps,hi[i,1]+eps,lo[i,2]-eps,hi[i,2]+eps); locator.FindCellsWithinBounds(bounds,found)
            js=np.array([found.GetId(q) for q in range(found.GetNumberOfIds())],dtype=int); js=js[js>i]
        else:
            end=np.searchsorted(sorted_x,hi[i,axis]+eps,side="right"); js=order[k+1:end]
        js=js[np.all((lo[js]<=hi[i]+eps)&(hi[js]>=lo[i]-eps),axis=1)]
        if checked+len(js)>budget: js=js[:budget-checked]; complete=False
        checked+=len(js)
        if len(js): pending.append((int(i),js)); waiting+=len(js)
        if waiting>=50000: flush()
        if not complete: break
    flush()
    return sorted([sorted(pair) for pair in pairs]),checked,unresolved,complete


def sampled_thickness(t, eps, samples=128):
    """Nearest opposite-direction ray hit from face centroids, not minimum wall thickness."""
    values=[]; indices=np.linspace(0,len(t)-1,min(samples,len(t)),dtype=int)
    for i in indices:
        a=t[i]; n=np.cross(a[1]-a[0],a[2]-a[0]); norm=np.linalg.norm(n)
        if norm<=eps*eps: continue
        d,ok=ray_hits(a.mean(axis=0),-n/norm,t,eps); ok &= d>eps; ok[i]=False
        if ok.any(): values.append(float(d[ok].min()))
    return {'sample_count':len(indices),'hit_count':len(values),'minimum_sampled_inward_distance':min(values) if values else None,'maximum_sampled_inward_distance':max(values) if values else None,'method':'face centroid inward ray; assumes outward winding; not certified thickness'}


def section_contours(triangles, axis, position, tolerance=1e-5):
    """Closed simple section loops; ambiguous or branching sections remain unknown."""
    r=section_segments(triangles,axis,position,tolerance)
    r.update(contour_area=None,contour_perimeter=None,closed_contours=0)
    if not r['segments'] or r['coplanar_faces'] or r['ambiguous_faces']: return r
    s=np.delete(np.asarray(r['segments']),axis,axis=2)
    origin=s.min(axis=(0,1)); q=np.rint((s-origin)/tolerance)
    if not np.isfinite(q).all() or q.max()>2**52: return r
    _, first, inv=np.unique(q.reshape(-1,2),axis=0,return_index=True,return_inverse=True)
    points=s.reshape(-1,2)[first]; edges=inv.reshape(-1,2); adj={}
    for a,b in edges:
        if a==b: return r
        adj.setdefault(a,[]).append(b); adj.setdefault(b,[]).append(a)
    if any(len(v)!=2 or v[0]==v[1] for v in adj.values()): return r
    loops=[]; seen=set()
    for start in adj:
        if start in seen: continue
        loop=[]; prev=None; cur=start
        while cur not in seen:
            seen.add(cur); loop.append(cur); nxt=next(x for x in adj[cur] if x!=prev); prev,cur=cur,nxt
        if cur!=start or len(loop)<3: return r
        loops.append(points[loop])
    # Report unsigned loop areas separately; no assumption about nested material.
    areas=[]; perimeter=0.
    for p in loops:
        q=p-p[0]; z=np.roll(q,-1,axis=0); areas.append(float(abs(np.sum(q[:,0]*z[:,1]-q[:,1]*z[:,0]))/2)); perimeter+=float(np.linalg.norm(z-q,axis=1).sum())
    r.update(closed_contours=len(loops),contour_perimeter=perimeter,loop_unsigned_areas=areas)
    r.update(section_even_odd_area(loops,tolerance))
    return r


def triangle_polydata(t):
    from vtkmodules.vtkCommonCore import vtkPoints
    from vtkmodules.vtkCommonDataModel import vtkPolyData, vtkCellArray
    from vtkmodules.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
    p=vtkPoints(); p.SetData(numpy_to_vtk(np.ascontiguousarray(t.reshape(-1,3)),deep=True))
    cells=vtkCellArray(); cells.SetData(numpy_to_vtkIdTypeArray(np.arange(0,3*len(t)+1,3,dtype=np.int64),deep=True),numpy_to_vtkIdTypeArray(np.arange(3*len(t),dtype=np.int64),deep=True))
    mesh=vtkPolyData(); mesh.SetPoints(p); mesh.SetPolys(cells)
    return mesh

def accelerated_inward_distance(t, eps, samples=8192, *, threshold=None):
    """Bounded spatially distributed normal rays, not certified minimum thickness."""
    from vtkmodules.vtkCommonCore import vtkIdList
    from vtkmodules.vtkCommonDataModel import vtkStaticCellLocator
    t=np.asarray(t,dtype=float)
    if t.ndim!=3 or t.shape[1:]!=(3,3) or not np.isfinite(t).all(): raise ValueError('Invalid triangles')
    if not np.isfinite(eps) or eps<=0 or not isinstance(samples,int) or samples<1: raise ValueError('Invalid ray budget or tolerance')
    if threshold is not None and (not np.isfinite(threshold) or threshold<=0): raise ValueError('Invalid thickness threshold')
    normals=np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]); area=np.linalg.norm(normals,axis=1)
    valid=np.flatnonzero(area>eps*eps); normals=np.divide(normals,area[:,None],out=np.zeros_like(normals),where=area[:,None]>0)
    values=[]; hits=set(); visited=set(); rejected=0; misses=0; probes=0; thin={}; minimum=None
    if len(valid):
        mesh=triangle_polydata(t); loc=vtkStaticCellLocator(); loc.SetDataSet(mesh); loc.BuildLocator()
        length=float(np.linalg.norm(np.ptp(t.reshape(-1,3),axis=0)))+eps
        centers=t.mean(axis=1)
        # Canonical spatial order independent of input face order for distinct geometry.
        v=valid; order=np.lexsort((normals[v,2],normals[v,1],normals[v,0],area[v],centers[v,2],centers[v,1],centers[v,0])); v=v[order]
        count=min(len(v),max(1,samples//2)) if samples>=4 else min(len(v),samples)
        # Half uniform spatial ranks, half area-weighted quantiles; fill duplicates.
        k=(count+1)//2; uniform=v[np.linspace(0,len(v)-1,k,dtype=int)]
        cum=np.cumsum(area[v]); weighted=v[np.searchsorted(cum,(np.arange(count-k)+.5)*cum[-1]/max(1,count-k))]
        chosen=list(dict.fromkeys(np.r_[uniform,weighted].tolist())); used=set(chosen)
        for i in v:
            if len(chosen)>=count: break
            if int(i) not in used: chosen.append(int(i)); used.add(int(i))
        weights=[(1/3,1/3,1/3),(.8,.1,.1),(.1,.8,.1),(.1,.1,.8)]
        for w in weights:
            for i in chosen:
                if probes>=samples: break
                probes+=1; visited.add(i); direction=-normals[i]; origin=np.asarray(w)@t[i]; ids=vtkIdList()
                loc.FindCellsAlongLine(origin,origin+direction*length,eps,ids)
                candidates=np.array([ids.GetId(j) for j in range(ids.GetNumberOfIds())],dtype=int); candidates=candidates[candidates!=i]
                d,ok=ray_hits(origin,direction,t[candidates],eps); ok &= d>eps
                if not ok.any(): misses+=1; continue
                distance=float(d[ok].min()); nearest=candidates[ok & (abs(d-distance)<=eps)]
                # Never skip an invalid first boundary to report a farther hit.
                if not np.all(normals[nearest]@direction>0.1): rejected+=1; continue
                values.append(distance); hits.add(i)
                record=dict(face_id=int(i),point=origin.tolist(),distance=distance)
                if minimum is None or distance<minimum['distance']: minimum=record
                if threshold is not None and distance<threshold and (i not in thin or distance<thin[i]['distance']): thin[i]=record
    return dict(sample_count=len(visited),hit_count=len(hits),ray_count=probes,ray_hit_count=len(values),rejected_orientation_rays=rejected,missed_rays=misses,minimum_sampled_inward_distance=min(values) if values else None,maximum_sampled_inward_distance=max(values) if values else None,median_sampled_inward_distance=float(np.median(values)) if values else None,p05_sampled_inward_distance=float(np.percentile(values,5)) if values else None,sample_coverage=len(visited)/len(t) if len(t) else 0.,minimum_sample=minimum,threshold=threshold,thin_sampled_faces=list(thin.values()),method='spatial and area stratified inward rays; first boundary orientation checked; sampled distance, not certified thickness')


def section_even_odd_area(loops, eps, budget=2000000):
    """Bounded planar parity area; reject touching/crossing loops, not material certification."""
    result={'even_odd_area':None,'loop_nesting_depths':None,'area_status':'ambiguous contours'}
    edges=[]
    for k,p in enumerate(loops):
        for i,a in enumerate(p): edges.append((k,i,a,p[(i+1)%len(p)]))
    if len(edges)*(len(edges)-1)//2>budget:
        result['area_status']='pair budget exceeded'; return result
    def cross(a,b): return float(a[0]*b[1]-a[1]*b[0])
    def touches(a,b,c,d):
        if np.any(np.maximum(a,b)+eps<np.minimum(c,d)) or np.any(np.maximum(c,d)+eps<np.minimum(a,b)): return False
        u=b-a; v=d-c
        x,y=cross(u,c-a),cross(u,d-a); z,w=cross(v,a-c),cross(v,b-c)
        e=eps*np.linalg.norm(u); f=eps*np.linalg.norm(v)
        return min(x,y)<=e and max(x,y)>=-e and min(z,w)<=f and max(z,w)>=-f
    for j,(k,i,a,b) in enumerate(edges):
        for l,h,c,d in edges[j+1:]:
            if k==l and (abs(i-h)==1 or abs(i-h)==len(loops[k])-1):
                # Adjacent edges may meet only at their common endpoint.
                if np.linalg.norm(b-c)<=eps: u,v=a-b,d-c
                elif np.linalg.norm(a-d)<=eps: u,v=b-a,c-d
                else: return result
                if abs(cross(u,v))<=eps*max(np.linalg.norm(u),np.linalg.norm(v)) and u@v>0: return result
                continue
            if touches(a,b,c,d): return result
    depths=[]; areas=[]
    for k,p in enumerate(loops):
        q=p-p[0]; z=np.roll(q,-1,axis=0); area=abs(float(np.sum(q[:,0]*z[:,1]-q[:,1]*z[:,0])))/2
        if area<=eps**2: return result
        areas.append(area); depth=0; x,y=p[0]
        for l,poly in enumerate(loops):
            if k==l: continue
            a=poly; b=np.roll(poly,-1,axis=0); mask=(a[:,1]>y)!=(b[:,1]>y)
            aa=a[mask]; bb=b[mask]; depth+=int(np.count_nonzero(x<aa[:,0]+(y-aa[:,1])*(bb[:,0]-aa[:,0])/(bb[:,1]-aa[:,1]))%2)
        depths.append(depth)
    result.update(even_odd_area=sum(a*(-1)**d for a,d in zip(areas,depths)),loop_nesting_depths=depths,area_status='planar parity; material not certified')
    return result
