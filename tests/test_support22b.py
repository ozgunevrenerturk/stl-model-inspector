import unittest
import numpy as np
try:import vtk
except ImportError:vtk=None
from stl_model_inspector.support_checks import surface_collision,sampled_coverage
@unittest.skipIf(vtk is None,'VTK unavailable')
class Checks(unittest.TestCase):
 def test_crossing(self):
  a=np.array([[[0,0,0],[2,0,0],[0,2,0]]],float)
  b=np.array([[[.5,.5,-1],[.5,.5,1],[1,.5,0]]],float)
  self.assertEqual(surface_collision(a,b)['status'],'intersection')
  self.assertEqual(surface_collision(a,b+10)['status'],'no-surface-intersection-detected')
  self.assertEqual(surface_collision(a,b,budget=0)['status'],'unknown-budget')
 def test_coverage(self):
  a=np.array([[[0,0,2],[2,0,2],[0,2,2]]],float)
  b=a-[0,0,.5]
  self.assertEqual(sampled_coverage(a,b,[0],.2,1,budget=1)['hits'],1)
  self.assertEqual(sampled_coverage(a,b+10,[0],.2,1,budget=1)['hits'],0)

 def test_area_weighted_coverage_sample(self):
  small=np.array([[0,0,2],[1,0,2],[0,1,2]],float)
  large=np.array([[20,0,2],[30,0,2],[20,10,2]],float)
  model=np.array([small,large])
  support=np.array([large-[0,0,.2]])
  a=sampled_coverage(model,support,[0,1],.1,.1,budget=1)
  b=sampled_coverage(model,support,[1,0],.1,.1,budget=1)
  self.assertAlmostEqual(a['sampled_area'],50.5)
  self.assertAlmostEqual(b['sampled_area'],50.5)
  self.assertAlmostEqual(a['sampled_area_fraction'],1)
  self.assertEqual(a['sampling_method'],b['sampling_method'])
