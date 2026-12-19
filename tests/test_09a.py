import unittest
import numpy as np
try: import vtk
except ImportError: vtk=None
from stl_model_inspector.geometry import accelerated_inward_distance, sampled_thickness
@unittest.skipIf(vtk is None, "VTK extra unavailable")
class Acceleration(unittest.TestCase):
 def test_parallel(self):
  t=np.array([[[0,0,0],[0,2,0],[2,0,0]],[[0,0,3],[2,0,3],[0,2,3]]],float)
  a=accelerated_inward_distance(t,1e-5); b=sampled_thickness(t,1e-5)
  self.assertEqual(a['hit_count'],b['hit_count']); self.assertAlmostEqual(a['minimum_sampled_inward_distance'],3)
 def test_no_hit(self):
  t=np.array([[[0,0,0],[0,2,0],[2,0,0]]],float)
  self.assertIsNone(accelerated_inward_distance(t,1e-5)['minimum_sampled_inward_distance'])
