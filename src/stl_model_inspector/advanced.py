"""Bounded, read-only vertex-link and component orientation diagnostics."""
import numpy as np


def topology(faces, face_ids, valid, origin, limit=100000):
    if len(faces)>limit:
        return None
    links={}; edges={}; parent=list(range(len(faces)))
    def root(i):
        while parent[i]!=i:
            parent[i]=parent[parent[i]]; i=parent[i]
        return i
    for i,(a,b,c) in enumerate(faces.tolist()):
        for v,x,y in ((a,b,c),(b,c,a),(c,a,b)):
            links.setdefault(v,[]).append((x,y,i))
            edges.setdefault(tuple(sorted((v,x))),[]).append((i,v<x))
    bad=set(); count=0
    for link in links.values():
        adj={}
        for x,y,i in link:
            adj.setdefault(x,[]).append(y); adj.setdefault(y,[]).append(x)
        seen=set(); stack=[next(iter(adj))]
        while stack:
            x=stack.pop()
            if x not in seen: seen.add(x); stack.extend(adj[x])
        degrees=[len(x) for x in adj.values()]
        if len(seen)!=len(adj) or any(d>2 for d in degrees) or degrees.count(1) not in (0,2):
            count+=1; bad.update(i for _,_,i in link)
    for group in edges.values():
        for i,_ in group[1:]: parent[root(i)]=root(group[0][0])
    groups={}
    for i in range(len(faces)): groups.setdefault(root(i),[]).append(i)
    invalid=set()
    for group in edges.values():
        if len(group)!=2 or group[0][1]==group[1][1]: invalid.add(root(group[0][0]))
    orientation=[]
    for k,idx in groups.items():
        if k in invalid: orientation.append({'faces':len(idx),'signed_volume':None,'status':'open_or_inconsistent'}); continue
        p=valid[idx]; p=p-p[0,0]; vol=float(np.einsum('ij,ij->i',p[:,0],np.cross(p[:,1],p[:,2])).sum()/6)
        orientation.append({'faces':len(idx),'signed_volume':vol,'status':'positive' if vol>0 else 'negative' if vol<0 else 'zero'})
    return count,face_ids[sorted(bad)].tolist(),orientation


def triangle_set_comparison(a,b,tolerance):
    """Grid-quantized triangle multiset equality, not surface equivalence."""
    if not np.isfinite(a).all() or not np.isfinite(b).all(): return None
    origin=np.minimum(a.min(axis=(0,1)),b.min(axis=(0,1)))
    def keys(t):
        q=(t-origin)/tolerance
        if not np.isfinite(q).all() or q.max()>2**52: return None
        q=np.rint(q).astype(np.int64)
        order=np.lexsort((q[:,:,2],q[:,:,1],q[:,:,0]),axis=1)
        q=np.take_along_axis(q,order[:,:,None],axis=1).reshape(-1,9)
        return q[np.lexsort(tuple(q[:,i] for i in reversed(range(9))))]
    x,y=keys(a),keys(b)
    return None if x is None or y is None else bool(np.array_equal(x,y))


def sampled_surface_distance(a,b,samples=4096):
    """Bidirectional sampled point-to-triangle distances; not Hausdorff certification."""
    if not isinstance(samples,int) or samples<1: raise ValueError("Invalid sample budget")
    from vtkmodules.vtkCommonCore import vtkPoints
    from vtkmodules.vtkCommonDataModel import vtkPolyData, vtkCellArray, vtkStaticCellLocator
    from vtkmodules.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
    from vtkmodules.vtkCommonCore import reference
    def one(src,dst):
        src=src[np.isfinite(src).all(axis=(1,2))]; dst=dst[np.isfinite(dst).all(axis=(1,2))]
        if not len(src) or not len(dst): return None
        p=vtkPoints(); p.SetData(numpy_to_vtk(np.ascontiguousarray(dst.reshape(-1,3)),deep=True)); cells=vtkCellArray(); cells.SetData(numpy_to_vtkIdTypeArray(np.arange(0,3*len(dst)+1,3,dtype=np.int64),deep=True),numpy_to_vtkIdTypeArray(np.arange(3*len(dst),dtype=np.int64),deep=True)); mesh=vtkPolyData(); mesh.SetPoints(p); mesh.SetPolys(cells); loc=vtkStaticCellLocator(); loc.SetDataSet(mesh); loc.BuildLocator()
        centers=src.mean(axis=1); area=np.linalg.norm(np.cross(src[:,1]-src[:,0],src[:,2]-src[:,0]),axis=1); order=np.lexsort((area,centers[:,2],centers[:,1],centers[:,0])); idx=order[np.linspace(0,len(src)-1,min(len(src),samples),dtype=int)]; t=src[idx]; queries=np.concatenate((t.reshape(-1,3),t.mean(axis=1))); distances=[]; worst=None
        for q in queries:
            closest=[0.,0.,0.]; cell=reference(0); sub=reference(0); d=reference(0.); loc.FindClosestPoint(q,closest,cell,sub,d); distances.append(float(d)**.5)
            if worst is None or distances[-1]>worst["distance"]: worst=dict(point=q.tolist(),closest_point=closest[:],distance=distances[-1])
        return {'samples':len(distances),'maximum':max(distances),'rms':float(np.sqrt(np.mean(np.square(distances)))), 'p95':float(np.percentile(distances,95)), 'worst_sample':worst, 'face_coverage':len(idx)/len(src)}
    return {'first_to_second':one(a,b),'second_to_first':one(b,a),'method':'sampled vertices and centroids; not proof of equivalence'}
