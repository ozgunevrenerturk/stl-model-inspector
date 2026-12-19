"""Synthetic parametric geometry sweep; no real-model placement or printing."""
import json,time,platform
from stl_model_inspector.support_benchmark import benchmark_profiles

def run():
    rows=[]
    for i in range(50):
        radius=.5+(i%5)*.25; height=5+i*.5
        for r in benchmark_profiles(radius,height)[:10]:
            rows.append(dict(case=i,radius=radius,height=height,**r))
    return dict(experiment_type="synthetic_parametric_geometry_sweep",
                case_count=50, profile_count=10, trial_count=len(rows),
                python=platform.python_version(), platform=platform.platform(), rows=rows)
if __name__=='__main__': print(json.dumps(run(),indent=2,allow_nan=False))
