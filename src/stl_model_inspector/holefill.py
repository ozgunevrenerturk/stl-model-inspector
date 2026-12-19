"""Conservative planar ear clipping; ambiguous boundaries are not capped."""
import numpy as np

def triangulate_loop(vertices, ids, tolerance):
    p=vertices[ids]; q=p-p.mean(axis=0)
    _,_,basis=np.linalg.svd(q,full_matrices=False)
    if np.max(np.abs(q@basis[2]))>tolerance: return None
    xy=q@basis[:2].T
    def cross(a,b,c):
        u=b-a; v=c-a; return float(u[0]*v[1]-u[1]*v[0])
    eps=tolerance*max(tolerance,float(np.ptp(xy,axis=0).max()))
    n=len(ids)
    def touches(a,b,c,d):
        if np.any(np.maximum(np.minimum(a,b),np.minimum(c,d))>np.minimum(np.maximum(a,b),np.maximum(c,d))+tolerance): return False
        x,y,z,w=cross(a,b,c),cross(a,b,d),cross(c,d,a),cross(c,d,b)
        return min(x,y)<=eps and max(x,y)>=-eps and min(z,w)<=eps and max(z,w)>=-eps
    for i in range(n):
        for j in range(i+1,n):
            if j==i+1 or (i==0 and j==n-1): continue
            if touches(xy[i],xy[(i+1)%n],xy[j],xy[(j+1)%n]): return None
    area=sum(cross(np.zeros(2),xy[i],xy[(i+1)%n]) for i in range(n))
    if abs(area)<=eps: return None
    sign=1 if area>0 else -1
    active=list(range(n)); result=[]
    while len(active)>3:
        for k,b in enumerate(active):
            a,c=active[k-1],active[(k+1)%len(active)]
            if sign*cross(xy[a],xy[b],xy[c])<=eps: continue
            if any(all(sign*cross(xy[u],xy[v],xy[d])>=-eps for u,v in ((a,b),(b,c),(c,a))) for d in active if d not in (a,b,c)): continue
            result.append([ids[a],ids[b],ids[c]]); active.pop(k); break
        else: return None
    if sign*cross(*xy[active])<=eps: return None
    result.append([ids[i] for i in active]); return result
