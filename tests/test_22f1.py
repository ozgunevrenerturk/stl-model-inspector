import unittest
import numpy as np
from stl_model_inspector.core import inspect
from stl_model_inspector.optimize import triangles
from stl_model_inspector.printprep import supports
try: import vtk
except ImportError: vtk=None
@unittest.skipIf(vtk is None,'VTK unavailable')
class PlannerRegression(unittest.TestCase):
 def test_default_sphere(self):
  s=vtk.vtkSphereSource();s.SetRadius(20);s.SetThetaResolution(32);s.SetPhiResolution(24);s.Update();t=triangles(s.GetOutput())
  q,r=supports(t)
  self.assertGreater(r['columns'],0)
  self.assertTrue(inspect(q)['closed_consistent_edges'])
  self.assertEqual(r['surface_collision']['status'],'no-solid-overlap-detected')
 def test_topology_only(self):
  s=vtk.vtkSphereSource();s.Update();r=inspect(triangles(s.GetOutput()),topology_only=True)
  self.assertNotIn('vertex_manifoldness',r['not_checked']);self.assertIn('self_intersections',r['not_checked'])
