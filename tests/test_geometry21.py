import unittest
import numpy as np
from stl_model_inspector.repair import repair
from stl_model_inspector.holefill import triangulate_loop
from stl_model_inspector.optimize import transform,triangles
try: import vtk
except ImportError: vtk=None
class PlanarRepair(unittest.TestCase):
 def test_concave(self):
  p=np.array([[0,0,0],[2,0,0],[2,2,0],[1,1,0],[0,2,0]],float)
  f=triangulate_loop(p,list(range(5)),1e-5); self.assertEqual(len(f),3)
  t=p[f]; self.assertAlmostEqual(np.linalg.norm(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]),axis=1).sum()/2,3)
 def test_crossing(self):
  p=np.array([[0,0,0],[2,2,0],[0,2,0],[2,0,0]],float); self.assertIsNone(triangulate_loop(p,list(range(4)),1e-5))
 def test_nonplanar(self):
  p=np.array([[0,0,0],[2,0,0],[2,2,1],[0,2,0]],float); self.assertIsNone(triangulate_loop(p,list(range(4)),1e-5))
 @unittest.skipIf(vtk is None,'VTK unavailable')
 def test_cube(self):
  c=vtk.vtkCubeSource();c.Update(); t=triangles(c.GetOutput()); t=t[~np.all(t[:,:,2]==.5,axis=1)]; a,r=repair(t); self.assertEqual(r['filled_holes'],1);self.assertTrue(r['after']['closed_consistent_edges']);self.assertAlmostEqual(r['after']['signed_volume_candidate'],1)
 @unittest.skipIf(vtk is None,'VTK unavailable')
 def test_reverse(self):
  c=vtk.vtkCubeSource();c.Update(); t=triangles(c.GetOutput()); a,r=repair(t[:,::-1]);self.assertTrue(r['reversed_shell']);self.assertAlmostEqual(r['after']['signed_volume_candidate'],1)
 @unittest.skipIf(vtk is None,'VTK unavailable')
 def test_watertight(self):
  c=vtk.vtkSphereSource();c.Update();t=triangles(c.GetOutput()); a,r=transform(t,'watertight',resolution=24);self.assertTrue(r['after']['closed_consistent_edges']);self.assertEqual(r['after']['non_manifold_vertices'],0)
  with self.assertRaisesRegex(ValueError,'deviation'):transform(t,'watertight',resolution=24,max_sampled_deviation=0)
