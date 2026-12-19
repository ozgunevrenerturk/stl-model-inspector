import unittest
import numpy as np
from stl_model_inspector.geometry import section_segments, intersection_candidates, sampled_thickness
from stl_model_inspector import inspect
class Geometry(unittest.TestCase):
 def test_cross(self):
  t=np.array([[[0,0,0],[2,0,0],[0,2,0]],[[.5,.5,-1],[.5,.5,1],[.5,1,0]]],float)
  r=inspect(t,detailed=True); self.assertEqual(r['transverse_intersection_diagnostics']['pairs'],[[0,1]]); self.assertIn('self_intersections',r['not_checked'])
 def test_separate(self):
  t=np.array([[[0,0,0],[1,0,0],[0,1,0]],[[0,0,2],[1,0,2],[0,1,2]]],float)
  self.assertEqual(intersection_candidates(t,np.arange(2),1e-5)[0],[])
 def test_section(self):
  t=np.array([[[0,0,0],[2,0,0],[0,2,0]]],float)
  r=section_segments(t,0,1); self.assertEqual(r['segment_count'],1); self.assertAlmostEqual(r['segment_length_sum'],1)
 def test_coplanar(self):
  t=np.array([[[0,0,0],[2,0,0],[0,2,0]]],float); self.assertEqual(section_segments(t,2,0)['coplanar_faces'],1)
 def test_distance(self):
  t=np.array([[[0,0,0],[0,2,0],[2,0,0]],[[0,0,3],[2,0,3],[0,2,3]]],float)
  self.assertAlmostEqual(sampled_thickness(t,1e-5)['minimum_sampled_inward_distance'],3)
