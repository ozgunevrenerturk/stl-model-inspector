import unittest
import numpy as np
try: import vtk
except ImportError: vtk=None
from stl_model_inspector.geometry import accelerated_inward_distance as scan
@unittest.skipIf(vtk is None, "VTK extra unavailable")
class ThicknessTests(unittest.TestCase):
 def plates(self):
  return np.array([[[0,0,0],[0,2,0],[2,0,0]],[[0,0,3],[2,0,3],[0,2,3]]],float)
 def test_threshold(self):
  r=scan(self.plates(),1e-5,8,threshold=4); self.assertEqual(len(r['thin_sampled_faces']),2); self.assertAlmostEqual(r['minimum_sample']['distance'],3)
 def test_wrong_orientation(self):
  t=self.plates(); t[1]=t[1,::-1]; r=scan(t,1e-5,8); self.assertIsNone(r['minimum_sample']); self.assertGreater(r['rejected_orientation_rays'],0)
 def test_budget_reservation(self):
  t=np.tile(self.plates(),(20,1,1)); t[:,:,0]+=np.repeat(np.arange(20)*5,2)[:,None]; r=scan(t,1e-5,16); self.assertEqual(r['ray_count'],16); self.assertEqual(r['sample_count'],8)
 def test_permutation(self):
  t=np.tile(self.plates(),(20,1,1)); t[:,:,0]+=np.repeat(np.arange(20)*5,2)[:,None]; a=scan(t,1e-5,16); b=scan(t[::-1],1e-5,16); self.assertEqual(a['minimum_sampled_inward_distance'],b['minimum_sampled_inward_distance']); self.assertEqual(a['ray_hit_count'],b['ray_hit_count'])
 def test_invalid(self):
  with self.assertRaises(ValueError): scan(self.plates(),1e-5,0)
