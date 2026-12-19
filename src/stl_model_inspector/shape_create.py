"""Bounded local silhouette extrusion; SVG polygon subset, font masks and cutters."""
import numpy as np
from .split import validate


def mask_shape(mask):
    from shapely.geometry import box
    from shapely.ops import unary_union
    a=np.asarray(mask,dtype=bool)
    if a.ndim!=2 or max(a.shape)>512 or not a.any(): raise ValueError('Empty or oversized silhouette')
    runs=[]
    for y,row in enumerate(a):
        edges=np.flatnonzero(np.diff(np.r_[False,row,False]))
        for x0,x1 in edges.reshape(-1,2): runs.append(box(x0,-y-1,x1,-y))
    if len(runs)>20000: raise ValueError('Silhouette complexity budget exceeded')
    return unary_union(runs)


def text_shape(text,font_path):
    from PIL import Image, ImageDraw, ImageFont
    if not text.strip() or len(text)>80: raise ValueError('Enter 1–80 characters')
    font=ImageFont.truetype(font_path,96)
    x,y,r,b=font.getbbox(text)
    if r-x>4096 or b-y>512: raise ValueError('Text exceeds size budget')
    im=Image.new('L',(max(1,r-x),max(1,b-y))); ImageDraw.Draw(im).text((-x,-y),text,font=font,fill=255)
    im.thumbnail((512,512)); return mask_shape(np.asarray(im)>127)


def svg_shape(path):
    from pathlib import Path
    import re, xml.etree.ElementTree as ET
    from shapely.geometry import Polygon, box, Point
    from shapely.ops import unary_union
    p=Path(path)
    if p.stat().st_size>1000000: raise ValueError('SVG size budget exceeded')
    raw=p.read_bytes()
    if b'<!' in raw: raise ValueError('SVG declarations are not supported')
    root=ET.fromstring(raw); shapes=[]
    def number(e,k,default=None): return float(e.get(k,default))
    for e in root.iter():
        tag=e.tag.split('}')[-1]
        if any(k in e.attrib for k in ('transform','style','clip-path','mask','stroke')) or e.get('fill')=='none': raise ValueError('Unsupported SVG styling or transform')
        if tag in ('svg','g','title','desc'): continue
        if tag=='polygon':
            vals=[float(v) for v in re.split(r'[\s,]+',e.get('points','').strip())]; g=Polygon(np.asarray(vals).reshape(-1,2))
        elif tag=='path':
            from .svg_path import path_shape
            g=path_shape(e.get('d',''),e.get('fill-rule','nonzero'))
        elif tag=='rect':
            if 'rx' in e.attrib or 'ry' in e.attrib: raise ValueError('Rounded rectangles unsupported')
            x=number(e,'x',0); y=number(e,'y',0); w=number(e,'width'); h=number(e,'height')
            if min(w,h)<=0: raise ValueError('Invalid rectangle')
            g=box(x,y,x+w,y+h)
        elif tag=='circle':
            r=number(e,'r'); g=Point(number(e,'cx',0),number(e,'cy',0)).buffer(r,quad_segs=32)
        else: raise ValueError('Unsupported SVG element: '+tag)
        if g.is_empty or not g.is_valid: raise ValueError('Invalid SVG geometry')
        shapes.append(g)
        if len(shapes)>1000: raise ValueError('SVG shape budget exceeded')
    if not shapes: raise ValueError('No supported shapes')
    from shapely.affinity import scale
    return scale(unary_union(shapes),xfact=1,yfact=-1,origin=(0,0))


def extrude(shape,width=100,height=3,wall=0):
    from shapely import constrained_delaunay_triangles
    from shapely.affinity import scale,translate
    from shapely.geometry.polygon import orient
    if not np.isfinite([width,height,wall]).all() or not 1<=width<=1000 or not .2<=height<=100 or not 0<=wall<=20: raise ValueError('Invalid dimensions')
    x,y,r,b=shape.bounds
    if r<=x or b<=y: raise ValueError('Empty silhouette')
    g=scale(translate(shape,-x,-y),xfact=width/(r-x),yfact=width/(r-x),origin=(0,0))
    if wall: g=g.buffer(wall/2,join_style=2).difference(g.buffer(-wall/2,join_style=2))
    if not g.is_valid or g.is_empty: raise ValueError('Invalid resulting outline')
    faces=[]
    for p in ([g] if g.geom_type=='Polygon' else g.geoms):
        p=orient(p,sign=1)
        for tri in constrained_delaunay_triangles(p).geoms:
            a,b,c=list(orient(tri,sign=1).exterior.coords)[:3]
            faces.extend(([( *a,height),(*b,height),(*c,height)],[(*c,0),(*b,0),(*a,0)]))
        for ring in [p.exterior,*p.interiors]:
            for a,b in zip(ring.coords,list(ring.coords)[1:]):
                faces.extend(( [(*a,0),(*b,0),(*b,height)], [(*a,0),(*b,height),(*a,height)] ))
    q=np.asarray(faces,dtype=float); validate(q); return q
