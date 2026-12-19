"""SVG path commands flattened to bounded polygonal filled contours."""
import numpy as np

def path_shape(data, rule='nonzero'):
    from fontTools.svgLib.path import parse_path
    from fontTools.pens.basePen import BasePen
    from shapely.geometry import LineString
    from shapely.ops import unary_union, polygonize
    if len(data)>100000 or rule not in ('nonzero','evenodd'): raise ValueError('Invalid path budget or fill rule')
    rings=[]
    class Pen(BasePen):
        def _moveTo(self,p): self.points=[p]
        def _lineTo(self,p):
            self.points.append(p)
            if len(self.points)>20000: raise ValueError('Path point budget exceeded')
        def _curveToOne(self,a,b,c):
            p=np.array(self.points[-1]); a,b,c=map(np.array,(a,b,c))
            for u in np.linspace(0,1,33)[1:]: self._lineTo(tuple((1-u)**3*p+3*(1-u)**2*u*a+3*(1-u)*u*u*b+u**3*c))
        def _qCurveToOne(self,a,b):
            p=np.array(self.points[-1]);a,b=map(np.array,(a,b))
            for u in np.linspace(0,1,33)[1:]:self._lineTo(tuple((1-u)**2*p+2*(1-u)*u*a+u*u*b))
        def _closePath(self):
            if len(self.points)>=3:rings.append(np.array(self.points+[self.points[0]],float))
            if sum(map(len,rings))>20000:raise ValueError('Path point budget exceeded')
        def _endPath(self):self._closePath()
    parse_path(data,Pen(None))
    if not rings or not all(np.isfinite(r).all() for r in rings):raise ValueError('Empty or invalid path')
    cells=polygonize(unary_union([LineString(r) for r in rings])); out=[]
    for cell in cells:
        p=cell.representative_point(); winding=0
        for r in rings:
            a=r[:-1]; b=r[1:]; cross=(b[:,0]-a[:,0])*(p.y-a[:,1])-(b[:,1]-a[:,1])*(p.x-a[:,0]); winding+=int(np.sum((a[:,1]<=p.y)&(b[:,1]>p.y)&(cross>0))-np.sum((a[:,1]>p.y)&(b[:,1]<=p.y)&(cross<0)))
        if (winding%2 if rule=='evenodd' else winding!=0):out.append(cell)
    return unary_union(out)
