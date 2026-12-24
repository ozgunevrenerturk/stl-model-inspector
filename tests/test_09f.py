import unittest
import numpy as np
from stl_model_inspector.geometry import section_even_odd_area, section_segments
from stl_model_inspector.advanced import sampled_surface_distance
class Geometry09f(unittest.TestCase):
 def square(self,a,b): return np.array([[a,a],[b,a],[b,b],[a,b]],float)
 def test_nested(self):
  r=section_even_odd_area([self.square(0,10),self.square(2,8),self.square(3,4)],1e-5); self.assertEqual(r['even_odd_area'],65); self.assertEqual(r['loop_nesting_depths'],[0,1,2])
 def test_touch(self): self.assertIsNone(section_even_odd_area([self.square(0,2),self.square(2,4)],1e-5)['even_odd_area'])
 def test_cross(self): self.assertIsNone(section_even_odd_area([np.array([[0,0],[2,2],[0,2],[2,0]],float)],1e-5)['even_odd_area'])
 def test_budget(self): self.assertEqual(section_even_odd_area([self.square(0,2)],1e-5,1)['area_status'],'pair budget exceeded')
 def test_invalid_tolerance(self):
  with self.assertRaises(ValueError): section_segments(np.zeros((1,3,3)),2,0,float('nan'))
 def test_distance(self):
  try: import vtkmodules  # noqa: F401
  except ImportError: self.skipTest('VTK unavailable')
  a=np.array([[[0,0,0],[2,0,0],[0,2,0]]],float); r=sampled_surface_distance(a,a+[0,0,3])['first_to_second']; self.assertAlmostEqual(r['p95'],3); self.assertAlmostEqual(r['worst_sample']['distance'],3); self.assertEqual(r['face_coverage'],1)
