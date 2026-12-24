import argparse
import json
import sys
from .core import load_stl, inspect, compare
from .geometry import section_contours

def main():
    p=argparse.ArgumentParser(description='Read-only STL inspection')
    p.add_argument('files',nargs='+'); p.add_argument('--tolerance',type=float,default=1e-5); p.add_argument('--compare',action='store_true')
    p.add_argument("--detailed",action="store_true"); p.add_argument("--section",nargs=2,metavar=("AXIS","POSITION"))
    p.add_argument("--thickness-threshold",type=float); p.add_argument("--thickness-samples",type=int,default=8192)
    p.add_argument('--require-watertight',action='store_true')
    p.add_argument('--fail-on-non-manifold',action='store_true')
    p.add_argument('--fail-on-degenerate',action='store_true')
    p.add_argument('--require-check',action='append',default=[],choices=['self_intersections','wall_thickness','vertex_manifoldness','component_orientation','physical_printability'])
    p.add_argument('--max-faces',type=int)
    p.add_argument('--summary',action='store_true',help='short readable result instead of JSON')
    p.add_argument('--report',metavar='FILE',help='also write a .html, .json or .csv report')
    a=p.parse_args()
    policy=bool(a.require_watertight or a.fail_on_non_manifold or a.fail_on_degenerate or a.require_check or a.max_faces is not None)
    if policy and (a.compare or a.section): p.error('validation policies require inspection mode')
    if (a.summary or a.report) and (a.compare or a.section): p.error('--summary and --report require inspection mode')
    if a.max_faces is not None and a.max_faces<1: p.error('max-faces must be positive')
    try:
        if a.section:
            axis,pos=a.section
            if axis.upper() not in ("X","Y","Z"): p.error("section axis must be X, Y or Z")
            result=[{"file":f,**section_contours(load_stl(f),"XYZ".index(axis.upper()),float(pos),a.tolerance)} for f in a.files]
        elif a.compare:
            if len(a.files)!=2: p.error('--compare requires two files')
            result=compare(*(load_stl(f) for f in a.files),tolerance=a.tolerance)
            if a.detailed:
                from .advanced import sampled_surface_distance
                try: result["sampled_surface_distance"]=sampled_surface_distance(*(load_stl(f) for f in a.files))
                except ImportError: raise ValueError("Detailed comparison requires the desktop VTK dependency")
        else: result=[{'file':f,**inspect(load_stl(f),a.tolerance,detailed=a.detailed,thickness_threshold=a.thickness_threshold,thickness_samples=a.thickness_samples)} for f in a.files]
        failed=False
        if policy:
            from .validation import failures
            for r in result:
                errors=failures(r,watertight=a.require_watertight,non_manifold=a.fail_on_non_manifold,degenerate=a.fail_on_degenerate,required=a.require_check,max_faces=a.max_faces)
                r['validation']={'passed':not errors,'failures':errors}; failed |= bool(errors)
        if a.report:
            from .reporting import export_reports
            export_reports(a.report,result)
        if a.summary:
            from .reporting import summary_text
            print('\n'.join(summary_text(r) for r in result))
        else: print(json.dumps(result,indent=2,allow_nan=False))
        return 1 if failed else 0
    except (ValueError,OSError) as e:
        print(str(e),file=sys.stderr); return 2

if __name__=='__main__': raise SystemExit(main())
