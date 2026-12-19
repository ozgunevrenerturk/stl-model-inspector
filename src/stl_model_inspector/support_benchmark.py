"""Reproducible geometric profile comparison; not a strength or slicing test."""
import time
from .support_profiles import PROFILES, profile_mesh
from .core import inspect

def benchmark_profiles(radius=1., height=10.):
    rows=[]
    for style in PROFILES:
        start=time.perf_counter()
        mesh=profile_mesh(0,0,0,height,radius,style)
        report=inspect(mesh)
        rows.append(dict(style=style, triangles=len(mesh), volume=report['signed_volume_candidate'], closed=report['closed_consistent_edges'], seconds=time.perf_counter()-start))
    baseline=rows[0]['volume']
    for row in rows: row['volume_reduction']=1-row['volume']/baseline
    return rows
