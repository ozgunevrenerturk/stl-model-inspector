"""Independent analytic expectations for tetrahedral fixtures; no external assets."""
import json, math, time, argparse, tracemalloc
import numpy as np
from stl_model_inspector import inspect

def cases():
    base=np.array([[[0,0,0],[0,1,0],[1,0,0]],[[0,0,0],[1,0,0],[0,0,1]],[[0,0,0],[0,0,1],[0,1,0]],[[1,0,0],[0,1,0],[0,0,1]]],float)
    for scale in (0.25,0.5,1,2,4,8,16,32,64,128):
        t=base*scale
        for kind,mesh,expected in [
            ('closed',t,{'closed_consistent_edges':True,'signed_volume_candidate':scale**3/6,'surface_area':scale**2*(1.5+math.sqrt(3)/2)}),
            ('open',t[:-1],{'boundary_edges':3,'closed_consistent_edges':False}),
            ('duplicate',np.concatenate([t,t[:1]]),{'non_manifold_edges':3,'closed_consistent_edges':False}),
            ('reversed',t[:,::-1],{'signed_volume_candidate':-scale**3/6}),
            ('disconnected',np.concatenate([t,t+scale*3]),{'edge_connected_components':2,'signed_volume_candidate':scale**3/3})]:
            yield f'{kind}-{scale}',mesh,expected

def run():
    results=[]
    for name,mesh,expected in cases():
        tracemalloc.start(); start=time.perf_counter()
        try: report=inspect(mesh); elapsed=time.perf_counter()-start; peak=tracemalloc.get_traced_memory()[1]
        finally: tracemalloc.stop()
        actual={k:report[k] for k in expected}
        passed=all(math.isclose(actual[k],v,rel_tol=1e-9,abs_tol=1e-12) if isinstance(v,float) and actual[k] is not None else actual[k]==v for k,v in expected.items())
        results.append(dict(name=name,expected=expected,actual=actual,passed=passed,seconds=elapsed,python_traced_peak_bytes=peak))
    return results
if __name__=='__main__':
    results=run(); print(json.dumps(results,indent=2)); raise SystemExit(not all(r['passed'] for r in results))
