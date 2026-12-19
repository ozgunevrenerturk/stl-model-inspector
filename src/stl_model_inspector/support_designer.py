"""Bounded, data-only parametric support profiles; no executable plugins."""
import numpy as np
from .core import inspect


def design(height=10., radius=1., wall=.25, sides=12, twist=0., taper=1., levels=16):
    if not np.isfinite([height,radius,wall,twist,taper]).all() or not (height>0 and radius>0 and 0<taper<=1 and 0<wall<radius*taper and abs(twist)<=360):
        raise ValueError('Invalid design dimensions')
    if type(sides) is not int or type(levels) is not int or not 3<=sides<=64 or not 2<=levels<=128: raise ValueError('Invalid resolution')
    a=np.arange(sides)*2*np.pi/sides
    outer=[]; inner=[]
    for z in np.linspace(0,1,levels):
        b=a+np.deg2rad(twist)*z; r=radius*(1+(taper-1)*z)
        for rings,rr in ((outer,r),(inner,r-wall)):
            rings.append(np.column_stack((rr*np.cos(b),rr*np.sin(b),np.full(sides,z*height))))
    faces=[]
    def join(a,b):
        for i in range(sides):
            j=(i+1)%sides; faces.extend([[a[i],a[j],b[j]],[a[i],b[j],b[i]]])
    for k in range(levels-1):
        join(outer[k],outer[k+1]);join(inner[k+1],inner[k])
    join(outer[-1],inner[-1]);join(inner[0],outer[0])
    q=np.asarray(faces); report=inspect(q)
    if not report['closed_consistent_edges'] or not report['signed_volume_candidate'] or report['signed_volume_candidate']<=0: raise ValueError('Design failed geometry checks')
    return q,report
