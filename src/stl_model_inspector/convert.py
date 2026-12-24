"""Local geometry-only interchange. No materials or scene semantics."""
from pathlib import Path
import numpy as np
from .core import load_stl, MAX_BYTES, MAX_FACES
from .optimize import triangles
from .repair import export_stl

def read_mesh(path):
    p=Path(path)
    if p.stat().st_size>MAX_BYTES: raise ValueError('Input exceeds byte budget')
    if p.suffix.lower()=='.stl': return load_stl(p)
    if p.suffix.lower()=='.3mf':
        from .three_mf import read
        return check(read(p))
    import vtk
    readers={'.obj':vtk.vtkOBJReader,'.ply':vtk.vtkPLYReader}
    if p.suffix.lower() not in readers: raise ValueError('Supported formats: STL, OBJ, PLY')
    r=readers[p.suffix.lower()](); r.SetFileName(str(p)); r.Update()
    if r.GetErrorCode(): raise ValueError('Mesh reader failed')
    t=triangles(r.GetOutput()); check(t); return t

def check(t):
    t=np.asarray(t,dtype=float)
    if t.ndim!=3 or t.shape[1:]!=(3,3) or not 0<len(t)<=MAX_FACES or not np.isfinite(t).all(): raise ValueError('Invalid mesh')
    if np.any(np.linalg.norm(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]),axis=1)==0): raise ValueError('Degenerate faces')
    return t

def write_mesh(path,t):
    p=Path(path); t=check(t)
    if p.suffix.lower()=='.stl': return export_stl(p,t)
    if p.suffix.lower()=='.3mf':
        from .three_mf import write
        return write(p,t)
    if p.suffix.lower() not in ('.obj','.ply'): raise ValueError('Unsupported output format')
    v,f=np.unique(t.reshape(-1,3),axis=0,return_inverse=True); f=f.reshape(-1,3)
    import tempfile,os
    from ._files import publish_new
    fd,tmp=tempfile.mkstemp(dir=p.parent)
    try:
        # Close before publishing: Windows cannot link or delete an open file.
        with os.fdopen(fd,'w',encoding='ascii',newline='\n') as out:
            if p.suffix.lower()=='.obj':
                for x in v: out.write('v %.17g %.17g %.17g\n'%tuple(x))
                for x in f: out.write('f %d %d %d\n'%tuple(x+1))
            else:
                out.write(f'ply\nformat ascii 1.0\nelement vertex {len(v)}\nproperty double x\nproperty double y\nproperty double z\nelement face {len(f)}\nproperty list uchar int vertex_indices\nend_header\n')
                for x in v: out.write('%.17g %.17g %.17g\n'%tuple(x))
                for x in f: out.write('3 %d %d %d\n'%tuple(x))
            out.flush(); os.fsync(out.fileno())
        publish_new(tmp,p)
    finally: os.unlink(tmp)

def merge(meshes):
    """Concatenate disjoint meshes; not a Boolean union."""
    parts=[]; total=0
    for t in meshes:
        t=check(t); total+=len(t)
        if total>MAX_FACES: raise ValueError('Combined face budget exceeded')
        parts.append(t)
    if not parts: raise ValueError('No meshes')
    return np.concatenate(parts)
