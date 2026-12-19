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
        path.write_text('<!doctype html><meta charset="utf-8"><title>STL inspection</title><h1>STL inspection</h1>'+''.join('<pre>'+html.escape(json.dumps(r,indent=2,allow_nan=False))+'</pre>' for r in reports),encoding='utf-8')
    else:
        raise ValueError('Choose JSON, CSV or HTML output')
