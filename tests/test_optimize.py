import unittest
import numpy as np
from stl_model_inspector.optimize import transform,triangles
try: import vtk
except ImportError: vtk=None
@unittest.skipIf(vtk is None,'VTK extra unavailable')
class OptimizeTests(unittest.TestCase):
 def setUp(self):
  s=vtk.vtkSphereSource();s.SetThetaResolution(32);s.SetPhiResolution(24);s.Update();self.t=triangles(s.GetOutput())
 def test_reduce(self):
  t,r=transform(self.t,'reduce',reduction=.5);self.assertLess(len(t),len(self.t));self.assertTrue(r['after']['closed_consistent_edges']);self.assertIn('sampled_surface_distance',r)
 def test_smooth(self):
  t,r=transform(self.t,'smooth');self.assertEqual(len(t),len(self.t));self.assertTrue(r['after']['closed_consistent_edges'])
 def test_remesh(self):
  t,r=transform(self.t,'remesh',resolution=32);self.assertTrue(r['after']['closed_consistent_edges']);self.assertGreater(r['after']['signed_volume_candidate'],0)
 def test_fill(self):
  t,r=transform(self.t[32:],'fill',hole_radius=2);self.assertTrue(r['after']['closed_consistent_edges'])
 def test_limits(self):
  for mode,kw in [('reduce',{'reduction':1}),('remesh',{'resolution':300}),('fill',{'hole_radius':0})]:
   with self.assertRaises(ValueError):transform(self.t,mode,**kw)
