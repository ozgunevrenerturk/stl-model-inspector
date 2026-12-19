"""Local image relief and cylindrical shade geometry, in explicit millimetres."""
import numpy as np
from .split import validate


def image_grid(path, resolution=160):
    from PIL import Image, ImageOps
    if not 8 <= resolution <= 256: raise ValueError('Resolution must be 8–256')
    with Image.open(path) as im:
        if im.width * im.height > 25_000_000: raise ValueError('Image pixel budget exceeded')
        im=ImageOps.exif_transpose(im).convert('L'); im.thumbnail((resolution,resolution))
        if min(im.size)<2: raise ValueError('Image must have at least two pixels per axis')
        return np.asarray(im,dtype=float)/255


def create_mesh(image, mode='lithophane', width=100, minimum=0.8, maximum=3, height=0):
    a=np.asarray(image,dtype=float)
    if a.ndim!=2 or min(a.shape)<2 or max(a.shape)>256 or not np.isfinite(a).all() or (a<0).any() or (a>1).any(): raise ValueError('Invalid bounded grayscale grid')
    if not np.isfinite([width,minimum,maximum,height]).all() or not 1<=width<=1000 or not .2<=minimum<=maximum<=50 or not 0<=height<=1000: raise ValueError('Invalid dimensions')
    h,w=a.shape; height=height or width*(h-1)/(w-1)
    if mode not in ('lithophane','relief','shade'): raise ValueError('Unknown mode')
    thick=minimum+(maximum-minimum)*(a if mode=='relief' else 1-a)
    y,x=np.meshgrid(np.linspace(0,height,h),np.linspace(0,width,w),indexing='ij')
    if mode=='shade':
        # Width is diameter. Periodic seam; image columns are equally spaced.
        angle=np.broadcast_to(np.arange(w)*2*np.pi/w,(h,w)); r=width/2
        if w<8: raise ValueError('Shade needs at least eight columns')
        outer=np.stack(((r+thick)*np.cos(angle),(r+thick)*np.sin(angle),y),axis=-1)
        inner=np.stack((r*np.cos(angle),r*np.sin(angle),y),axis=-1)
    else:
        outer=np.stack((x,y,thick),axis=-1); inner=np.stack((x,y,np.zeros_like(x)),axis=-1)
    faces=[]
    def quad(a,b,c,d): faces.extend(((a,b,c),(a,c,d)))
    for i in range(h-1):
        for j in range(w if mode=='shade' else w-1):
            k=(j+1)%w
            quad(outer[i,j],outer[i,k],outer[i+1,k],outer[i+1,j]); quad(inner[i,j],inner[i+1,j],inner[i+1,k],inner[i,k])
    for j in range(w if mode=='shade' else w-1):
        k=(j+1)%w
        quad(inner[0,j],inner[0,k],outer[0,k],outer[0,j]); quad(inner[-1,j],outer[-1,j],outer[-1,k],inner[-1,k])
    if mode!='shade':
        for i in range(h-1):
            quad(inner[i,0],outer[i,0],outer[i+1,0],inner[i+1,0]); quad(inner[i,-1],inner[i+1,-1],outer[i+1,-1],outer[i,-1])
    q=np.asarray(faces); validate(q); return q
