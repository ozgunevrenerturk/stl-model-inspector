import unittest, os
import numpy as np
from stl_model_inspector.viewer import Viewer
from stl_model_inspector.support_preview import generate
from stl_model_inspector.repair import export_stl
from stl_model_inspector.optimize import triangles
import tempfile
from pathlib import Path

@unittest.skipUnless(os.environ.get('STL_TEST_RENDER')=='1','opt-in rendering test')
class PreviewTest(unittest.TestCase):
 def test_model_aligned_supports(self):
  import vtk
  s=vtk.vtkSphereSource();s.SetThetaResolution(16);s.SetPhiResolution(16);s.Update();t=triangles(s.GetOutput())+np.array([12,23,34])
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'model.stl';export_stl(p,t);before=p.read_bytes();q,r=generate(p,dict(radius=.005,gap=.03,max_columns=4));self.assertEqual(before,p.read_bytes())
   v=Viewer()
   try:
    v.set_mesh(t,np.zeros(len(t),bool));a=v.frame(320,240);v.set_supports(q);b=v.frame(320,240);self.assertNotEqual(a,b)
    self.assertEqual(v.support_mapper.GetInput().GetNumberOfCells(),len(q));self.assertTrue(np.allclose(np.array(v.support_mapper.GetInput().GetBounds()).reshape(3,2),np.stack((q.min(axis=(0,1))-v.center,q.max(axis=(0,1))-v.center),axis=1),atol=1e-6))
    v.support_visibility(False);self.assertEqual(a,v.frame(320,240));v.support_visibility(True,.35);self.assertNotEqual(b,v.frame(320,240));v.section(True);self.assertEqual(v.support_mapper.GetNumberOfClippingPlanes(),1);v.set_mesh(t,np.zeros(len(t),bool));self.assertEqual(v.support_count,0);self.assertEqual(v.actor.GetProperty().GetOpacity(),1.)
   finally:v.close()
