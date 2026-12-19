"""Local, data-only support catalog; never imports contributor code."""
import argparse
import json
from pathlib import Path
from .community import load_profile, validate_profile
from .repair import export_stl


def catalog(directory):
    root = Path(directory)
    if not root.is_dir():
        raise ValueError('Library directory does not exist')
    entries = []
    for path in sorted(root.glob('*.json')):
        try:
            if path.is_symlink():
                raise ValueError('Symbolic links are not accepted')
            data = load_profile(path)
            _, report = validate_profile(data)
            if report.get('non_manifold_vertices') != 0:
                raise ValueError('Vertex manifold validation failed or unknown')
            entries.append(dict(file=path.name, profile=data, triangles=report['triangle_count'], volume=report['signed_volume_candidate'], status='geometry-checked', physical_validation='not-checked'))
        except (ValueError, OSError, OverflowError) as exc:
            entries.append(dict(file=path.name, status='rejected', error=str(exc)))
    return entries


def main():
    p = argparse.ArgumentParser(description='Validate local community support profiles')
    p.add_argument('directory'); p.add_argument('--export', nargs=2, metavar=('PROFILE','STL'))
    a = p.parse_args()
    try:
        entries = catalog(a.directory)
        if a.export:
            name, dest = a.export
            match = next((e for e in entries if e['file']==name and e['status']=='geometry-checked'), None)
            if match is None: raise ValueError('No validated profile with that filename')
            mesh, _ = validate_profile(match['profile']); export_stl(dest, mesh)
        print(json.dumps(entries, indent=2, allow_nan=False))
        return int(not entries or any(e['status']=='rejected' for e in entries))
    except (ValueError,OSError) as exc:
        p.exit(2, str(exc)+'\n')

if __name__ == '__main__': raise SystemExit(main())
