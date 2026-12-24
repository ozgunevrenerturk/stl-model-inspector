import csv
import json
import html
from pathlib import Path


def report_lines(report):
    lines=[]
    for key,value in report.items():
        if key=='issues':
            lines.append('FACE DIAGNOSTICS')
            lines.extend(f'{name.replace("_"," ").capitalize()}: {len(ids):,}' for name,ids in value.items())
        elif isinstance(value,dict):
            lines.append(key.replace('_',' ').upper())
            for name,item in value.items():
                if isinstance(item,list): item=f'{len(item):,} entries (see exported report)'
                lines.append(f'  {name.replace(chr(95),chr(32)).capitalize()}: {item}')
        elif key=='not_checked':
            lines.append('NOT CHECKED')
            lines.extend('• '+x.replace('_',' ') for x in value)
        else:
            if isinstance(value,float):value=f'{value:.8g}'
            elif isinstance(value,bool):value='Yes' if value else 'No'
            lines.append(f'{key.replace("_"," ").capitalize()}: {value}')
    return lines

def findings(report):
    """Plain-language (severity, text) pairs; unperformed checks are never a pass."""
    issues=report['issues']; out=[]
    def add(count,one,many,level='error'):
        if count: out.append((level,f'{count:,} {one if count==1 else many}'))
    add(report['boundary_edges'],'open edge: the surface has a hole','open edges: the surface has holes')
    add(report['non_manifold_edges'],'edge shared by more than two faces','edges shared by more than two faces')
    add(report['winding_conflict_edges'],'edge where neighbouring faces point in opposite directions','edges where neighbouring faces point in opposite directions')
    add(report.get('non_manifold_vertices') or 0,'vertex where separate surfaces touch','vertices where separate surfaces touch')
    add(len(issues['duplicate_faces']),'duplicate face','duplicate faces')
    add(len(issues['degenerate_faces']),'zero-area face','zero-area faces','warning')
    add(len(issues['invalid_faces']),'face with invalid coordinates','faces with invalid coordinates')
    add(len(issues.get('transverse_intersection_faces',())),'face that cuts through another face','faces that cut through other faces')
    volume=report['signed_volume_candidate']
    if volume is not None and volume<0: out.append(('error','the whole surface is inside out'))
    return out


def verdict(report):
    found=findings(report)
    if any(level=='error' for level,_ in found): return 'Problems found'
    if not report['closed_consistent_edges']: return 'Needs cleanup'
    return 'Watertight'


def summary_text(report):
    size=[b-a for a,b in zip(report['bounds_min'],report['bounds_max'])]
    volume=report['signed_volume_candidate']
    lines=[f"{report.get('file','model')}: {verdict(report)}",
           f"  {report['triangle_count']:,} triangles, {report['edge_connected_components']:,} part(s), size {size[0]:.4g} x {size[1]:.4g} x {size[2]:.4g}",
           f"  surface area {report['surface_area']:.6g}, volume "+('unknown (surface is not closed)' if volume is None else f'{volume:.6g}')]
    lines += [f'  - {text}' for _,text in findings(report)]
    lines.append('  not checked: '+', '.join(x.replace('_',' ') for x in report['not_checked']))
    return '\n'.join(lines)


STYLE=("body{font:16px/1.5 system-ui,sans-serif;max-width:760px;margin:40px auto;padding:0 20px;color:#18243a}"
"article{border-top:3px solid #18243a;padding:16px 0 28px}h2{margin:0;overflow-wrap:anywhere}.v{font-weight:700;margin:4px 0 14px}"
".bad{color:#b42318}.ok{color:#146c43}table{border-collapse:collapse;width:100%}td{padding:6px 0;border-bottom:1px solid #dce3ed}"
"td+td{text-align:right;font-variant-numeric:tabular-nums}pre{white-space:pre-wrap;overflow-wrap:anywhere;font-size:12px}")


def html_report(reports):
    e=html.escape; parts=[]
    for r in reports:
        name=e(Path(str(r.get('file','model'))).name); raw=e(json.dumps(r,indent=2,allow_nan=False))
        full=f'<details><summary>Full data</summary><pre>{raw}</pre></details>'
        if 'error' in r or 'bounds_min' not in r:
            parts.append(f'<article><h2>{name}</h2><p class="v bad">{e(str(r.get("error","Incomplete report")))}</p>{full}</article>'); continue
        size=' × '.join(f'{b-a:.4g}' for a,b in zip(r['bounds_min'],r['bounds_max'])); state=verdict(r); volume=r['signed_volume_candidate']
        rows=[('Size (STL units)',size),('Triangles',f"{r['triangle_count']:,}"),('Separate parts',f"{r['edge_connected_components']:,}"),('Surface area',f"{r['surface_area']:.6g}"),('Volume','Unknown' if volume is None else f'{volume:.6g}')]
        parts.append(f'<article><h2>{name}</h2><p class="v {"ok" if state=="Watertight" else "bad"}">{state}</p>'
            +''.join(f'<li>{e(text)}</li>' for _,text in findings(r))
            +'<table>'+''.join(f'<tr><td>{a}</td><td>{b}</td></tr>' for a,b in rows)+'</table>'
            +'<p>Not checked: '+e(', '.join(x.replace('_',' ') for x in r['not_checked']))+'. A watertight mesh is not a guarantee that a print succeeds.</p>'+full+'</article>')
    return f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>STL inspection</title><style>{STYLE}</style><h1>STL inspection</h1>'+''.join(parts)+'</html>'


def export_reports(path, reports):
    path = Path(path)
    if path.suffix.lower() == '.json':
        path.write_text(json.dumps(reports, indent=2, allow_nan=False), encoding='utf-8')
    elif path.suffix.lower() == '.csv':
        keys = sorted(set().union(*(r.keys() for r in reports)))
        with path.open('w', newline='', encoding='utf-8') as f:
            w = csv.DictWriter(f, fieldnames=keys); w.writeheader()
            for r in reports:
                w.writerow({k: json.dumps(v, allow_nan=False) if isinstance(v,(dict,list)) else ("'"+v if isinstance(v,str) and v.startswith(('=','+','-','@','\t','\r')) else v) for k,v in r.items()})
    elif path.suffix.lower() == '.html':
        path.write_text(html_report(reports), encoding='utf-8')
    else:
        raise ValueError('Choose JSON, CSV or HTML output')
