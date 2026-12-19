import unittest
import numpy as np
try: import vtk
except ImportError: vtk=None
from stl_model_inspector.optimize import triangles,transform
from stl_model_inspector.support_checks import solid_collision
@unittest.skipIf(vtk is None,'VTK unavailable')
class Validation22c(unittest.TestCase):
 def cube(self):
  s=vtk.vtkCubeSource();s.Update();return triangles(s.GetOutput())
 def test_containment(self):
  a=self.cube();b=a*.2
  self.assertEqual(solid_collision(a,b)['status'],'containment')
  self.assertEqual(solid_collision(b,a)['status'],'containment')
  self.assertEqual(solid_collision(a,b+3)['status'],'no-solid-overlap-detected')
 def test_unknown_open(self):
  a=self.cube();self.assertEqual(solid_collision(a[:-1],a+3)['status'],'unknown-topology')
 def test_region_disclosure(self):
  a=self.cube();q,r=transform(a,'local-thicken',resolution=24,offset=.05,region=[[0,-1,-1],[1,1,1]])
  self.assertIs(r['region_exterior_preserved'],False)
