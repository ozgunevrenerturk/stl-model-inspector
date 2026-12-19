import unittest
import numpy as np
try: import vtk
except ImportError: vtk=None
from stl_model_inspector.geometry import accelerated_inward_distance
from stl_model_inspector.viewer import load_render_modules
@unittest.skipIf(vtk is None, "VTK extra unavailable")
class FocusTests(unittest.TestCase):
 def test_offcentre_thin_patch(self):
  t=np.array([[[0,0,0],[0,10,0],[10,0,0]],[[0,0,4],[10,0,4],[0,10,4]],[[0,0,1],[3,0,1],[0,3,1]]],float)
  r=accelerated_inward_distance(t,1e-5,12)
  self.assertEqual(r['ray_count'],12); self.assertAlmostEqual(r['minimum_sampled_inward_distance'],1)
 def test_budget(self):
  t=np.array([[[0,0,0],[0,2,0],[2,0,0]],[[0,0,3],[2,0,3],[0,2,3]]],float)
  r=accelerated_inward_distance(t,1e-5,3); self.assertEqual(r['ray_count'],3)
 def test_empty(self):
  self.assertEqual(accelerated_inward_distance(np.empty((0,3,3)),1e-5)['ray_count'],0)
 def test_import(self):
  self.assertIs(load_render_modules().vtkRenderer,load_render_modules().vtkRenderer)
