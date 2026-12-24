"""Bounded geometry-only 3MF subset: flattened core scene import; single mesh export."""
import zipfile, xml.etree.ElementTree as ET, tempfile, os
from pathlib import Path
import numpy as np
from ._files import publish_new
from .core import MAX_BYTES, MAX_FACES
NS='http://schemas.microsoft.com/3dmanufacturing/core/2015/02'
Q=lambda x:f'{{{NS}}}{x}'
def read(path):
    with zipfile.ZipFile(path) as z:
        infos=z.infolist()
        if len(infos)>128 or sum(i.file_size for i in infos)>MAX_BYTES: raise ValueError('3MF archive budget exceeded')
        if len({i.filename for i in infos})!=len(infos): raise ValueError('Duplicate archive entries')
        raw=z.read('3D/3dmodel.model')
    if b'<!' in raw or b'\x00' in raw: raise ValueError('Unsupported XML encoding or declaration')
    root=ET.fromstring(raw)
    if root.tag!=Q('model') or root.get('requiredextensions'): raise ValueError('Unsupported 3MF model')
    units={'micron':.001,'millimeter':1,'centimeter':10,'inch':25.4,'foot':304.8,'meter':1000}
    factor=units.get(root.get('unit','millimeter'))
    if factor is None: raise ValueError('Unknown 3MF unit')
    objects=root.findall(f'{Q("resources")}/{Q("object")}'); items=root.findall(f'{Q("build")}/{Q("item")}')
    by_id={o.get('id'):o for o in objects}
    if len(by_id)!=len(objects) or None in by_id or not items: raise ValueError('Invalid scene IDs or empty build')
    parts=[]; total=0; visits=0
    def matrix(e):
        m=np.eye(4)
        if e.get('transform'):
            v=np.array([float(x) for x in e.get('transform').split()])
            if len(v)!=12 or not np.isfinite(v).all(): raise ValueError('Invalid transform')
            m[:,:3]=v.reshape(4,3)
        if abs(np.linalg.det(m[:3,:3]))<1e-15: raise ValueError('Singular transform')
        return m
    def visit(oid,m,stack):
        nonlocal total,visits
        visits+=1
        if visits>10000 or len(stack)>32 or oid in stack or oid not in by_id: raise ValueError('Invalid or excessive component graph')
        o=by_id[oid]; mesh=o.find(Q('mesh')); comp=o.find(Q('components'))
        if (mesh is None)==(comp is None): raise ValueError('Invalid object geometry')
        if comp is not None:
            for c in comp.findall(Q('component')): visit(c.get('objectid'),matrix(c)@m,stack+(oid,))
            return
        vs=mesh.findall(f'{Q("vertices")}/{Q("vertex")}'); fs=mesh.findall(f'{Q("triangles")}/{Q("triangle")}')
        total+=len(fs)
        if not len(fs) or total>MAX_FACES or not 0<len(vs)<=3*MAX_FACES: raise ValueError('3MF geometry budget exceeded')
        v=np.array([[float(e.attrib[k]) for k in ('x','y','z')] for e in vs]); f=np.array([[int(e.attrib[k]) for k in ('v1','v2','v3')] for e in fs])
        if f.min()<0 or f.max()>=len(v): raise ValueError('Invalid vertex index')
        q=((v@m[:3,:3]+m[3,:3])*factor)[f]
        if not np.isfinite(q).all(): raise ValueError('Nonfinite geometry')
        if np.linalg.det(m[:3,:3])<0: q=q[:,::-1]
        parts.append(q)
    for item in items: visit(item.get('objectid'),matrix(item),())
    if not parts: raise ValueError('Empty scene')
    return np.concatenate(parts)

def write(path,t):
    p=Path(path); v,f=np.unique(t.reshape(-1,3),axis=0,return_inverse=True); f=f.reshape(-1,3)
    root=ET.Element('model',xmlns=NS,unit='millimeter'); res=ET.SubElement(root,'resources'); obj=ET.SubElement(res,'object',id='1',type='model'); mesh=ET.SubElement(obj,'mesh'); vs=ET.SubElement(mesh,'vertices'); fs=ET.SubElement(mesh,'triangles')
    for x in v: ET.SubElement(vs,'vertex',dict(zip(('x','y','z'),map(str,x))))
    for x in f: ET.SubElement(fs,'triangle',dict(zip(('v1','v2','v3'),map(str,x))))
    ET.SubElement(ET.SubElement(root,'build'),'item',objectid='1')
    fd,tmp=tempfile.mkstemp(dir=p.parent); os.close(fd)
    try:
        with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
            z.writestr('[Content_Types].xml','<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml"/></Types>')
            z.writestr('_rels/.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel" Target="/3D/3dmodel.model"/></Relationships>')
            z.writestr('3D/3dmodel.model',ET.tostring(root,encoding='utf-8',xml_declaration=True))
        publish_new(tmp,p)
    finally: os.unlink(tmp)
