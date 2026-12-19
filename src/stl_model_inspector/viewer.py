"""Full finite-face VTK rendering, with a Tk-compatible framebuffer."""
import numpy as np
from time import perf_counter

def prepare_mesh(triangles, bad):
    t=np.asarray(triangles); finite=np.isfinite(t).all(axis=(1,2)); t=t[finite]
    center=(t.min(axis=(0,1))+t.max(axis=(0,1)))/2 if len(t) else np.zeros(3)
    points=np.ascontiguousarray((t-center).reshape(-1,3),dtype=np.float32)
    colors=np.tile(np.array([160,185,213],np.uint8),(len(t),1)); colors[np.asarray(bad)[finite]]=[255,65,65]
    return points, colors, center


def load_render_modules():
    from types import SimpleNamespace
    from vtkmodules import vtkRenderingOpenGL2  # register OpenGL backend
    from vtkmodules.vtkRenderingCore import vtkRenderer, vtkRenderWindow, vtkActor, vtkPolyDataMapper, vtkWindowToImageFilter
    from vtkmodules.vtkCommonDataModel import vtkPlane, vtkCellArray, vtkPolyData
    from vtkmodules.vtkCommonCore import vtkPoints
    vtk=SimpleNamespace(**{c.__name__:c for c in (vtkRenderer,vtkRenderWindow,vtkActor,vtkPolyDataMapper,vtkWindowToImageFilter,vtkPlane,vtkCellArray,vtkPolyData,vtkPoints)})
    return vtk


class Viewer:
    def __init__(self):
        start=perf_counter()
        vtk=load_render_modules()
        self.import_seconds=perf_counter()-start
        self.vtk = vtk
        self.renderer = vtk.vtkRenderer()
        self.renderer.SetBackground(.93,.96,.98)
        self.window = vtk.vtkRenderWindow()
        self.window.SetOffScreenRendering(1)
        self.window.SetMultiSamples(0)
        self.window.AddRenderer(self.renderer)
        self.actor = vtk.vtkActor()
        self.mapper = vtk.vtkPolyDataMapper()
        self.actor.SetMapper(self.mapper)
        self.renderer.AddActor(self.actor)
        self.support_mapper = vtk.vtkPolyDataMapper()
        self.support_actor = vtk.vtkActor(); self.support_actor.SetMapper(self.support_mapper)
        self.support_actor.GetProperty().SetColor(.12,.65,.85)
        self.support_actor.GetProperty().SetAmbient(.25)
        self.support_actor.VisibilityOff(); self.renderer.AddActor(self.support_actor)
        self.support_count=0
        self.count = 0
        self.capture=vtk.vtkWindowToImageFilter(); self.capture.SetInput(self.window); self.capture.ReadFrontBufferOff(); self.capture.ShouldRerenderOff()
        self.last_frame_seconds=0
        self.plane=vtk.vtkPlane(); self.section_state=None
    def set_mesh(self, triangles, bad):
        self.set_prepared(prepare_mesh(triangles,bad))
    def set_prepared(self, prepared):
        from vtkmodules.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
        v=self.vtk
        self.clear_supports()
        points,colors,self.center=prepared; self.count=len(colors)
        self.buffers=(points,colors,np.arange(0,3*self.count+1,3,dtype=np.int64),np.arange(3*self.count,dtype=np.int64)); pts=v.vtkPoints(); pts.SetData(numpy_to_vtk(points,deep=False))
        cells=v.vtkCellArray(); cells.SetData(numpy_to_vtkIdTypeArray(self.buffers[2],deep=False),numpy_to_vtkIdTypeArray(self.buffers[3],deep=False))
        poly=v.vtkPolyData(); poly.SetPoints(pts); poly.SetPolys(cells)
        poly.GetCellData().SetScalars(numpy_to_vtk(colors,deep=False)); self.mapper.SetInputData(poly); self.mapper.SetScalarModeToUseCellData(); self.mapper.SetColorModeToDirectScalars()
        self.actor.GetProperty().SetInterpolationToFlat(); self.actor.GetProperty().SetAmbient(.22)
        self.section_state=None; self.mapper.RemoveAllClippingPlanes()
        self.reset()
    def set_supports(self, triangles):
        from vtkmodules.util.numpy_support import numpy_to_vtk, numpy_to_vtkIdTypeArray
        t=np.asarray(triangles)
        if t.ndim!=3 or t.shape[1:]!=(3,3) or not len(t) or not np.isfinite(t).all(): raise ValueError('Invalid support mesh')
        n=len(t); v=self.vtk
        pts=v.vtkPoints(); pts.SetData(numpy_to_vtk(np.ascontiguousarray((t-self.center).reshape(-1,3),dtype=np.float32),deep=True))
        cells=v.vtkCellArray(); cells.SetData(numpy_to_vtkIdTypeArray(np.arange(0,3*n+1,3,dtype=np.int64),deep=True),numpy_to_vtkIdTypeArray(np.arange(3*n,dtype=np.int64),deep=True))
        poly=v.vtkPolyData(); poly.SetPoints(pts); poly.SetPolys(cells)
        self.support_mapper.SetInputData(poly); self.support_mapper.ScalarVisibilityOff()
        self.support_count=n; self.support_actor.VisibilityOn(); self.section_state=None
        self.renderer.ResetCameraClippingRange()
    def clear_supports(self):
        self.support_actor.VisibilityOff(); self.support_mapper.RemoveAllInputs(); self.support_count=0
        self.actor.GetProperty().SetOpacity(1.)
    def support_visibility(self, visible=True, opacity=1.):
        self.support_actor.SetVisibility(bool(visible and self.support_count)); self.actor.GetProperty().SetOpacity(opacity)
    def section(self,enabled,axis="Z",fraction=.5):
        state=(enabled,axis,fraction)
        if state==self.section_state:return
        self.section_state=state; self.mapper.RemoveAllClippingPlanes(); self.support_mapper.RemoveAllClippingPlanes()
        if enabled and self.count:
            i="XYZ".index(axis); bounds=self.mapper.GetInput().GetBounds(); origin=[0.,0.,0.]; normal=[0.,0.,0.]; normal[i]=1.; origin[i]=bounds[2*i]+fraction*(bounds[2*i+1]-bounds[2*i]); self.plane.SetOrigin(*origin); self.plane.SetNormal(*normal); self.mapper.AddClippingPlane(self.plane); self.support_mapper.AddClippingPlane(self.plane)
    def reset(self, direction='Iso'):
        cam=self.renderer.GetActiveCamera(); cam.SetFocalPoint(0,0,0); cam.SetPosition(*{'Iso':(1,-1,.8),'Top':(0,0,1),'Front':(0,-1,0),'Side':(1,0,0)}[direction]); cam.SetViewUp(*( (0,1,0) if direction=='Top' else (0,0,1))); cam.ParallelProjectionOn(); self.renderer.ResetCamera(); self.renderer.ResetCameraClippingRange()
    def orbit(self,dx,dy):
        c=self.renderer.GetActiveCamera(); c.Azimuth(-dx*.5); c.Elevation(dy*.5); c.OrthogonalizeViewUp(); self.renderer.ResetCameraClippingRange()
    def zoom(self,f):
        c=self.renderer.GetActiveCamera(); c.SetParallelScale(max(1e-12,min(1e15,c.GetParallelScale()/f)))
    def pan(self,dx,dy,height):
        c=self.renderer.GetActiveCamera(); up=np.array(c.GetViewUp()); right=np.cross(c.GetDirectionOfProjection(),up); delta=(-dx*right+dy*up)*2*c.GetParallelScale()/max(height,1); c.SetPosition(*(np.array(c.GetPosition())+delta)); c.SetFocalPoint(*(np.array(c.GetFocalPoint())+delta))
    def frame(self,w,h,wire=False):
        from vtkmodules.util.numpy_support import vtk_to_numpy
        start=perf_counter()
        self.actor.GetProperty().SetRepresentation(1 if wire else 2); self.support_actor.GetProperty().SetRepresentation(1 if wire else 2)
        self.window.SetSize(w,h); self.window.Render()
        capture=self.capture; capture.Modified(); capture.Update()
        rgb=vtk_to_numpy(capture.GetOutput().GetPointData().GetScalars()).reshape(h,w,3)[::-1]
        self.last_frame_seconds=perf_counter()-start
        return f'P6\n{w} {h}\n255\n'.encode()+rgb.tobytes()
    def close(self): self.window.Finalize()
