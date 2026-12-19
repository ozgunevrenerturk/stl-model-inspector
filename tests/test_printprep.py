import unittest
import numpy as np
from stl_model_inspector.printprep import overhangs,orient,supports
from stl_model_inspector.optimize import triangles,transform
try: import vtk
except ImportError: vtk=None
@unittest.skipIf(vtk is None,'VTK unavailable')
class PrintPrepTests(unittest.TestCase):
 def setUp(self):
  s=vtk.vtkSphereSource();s.SetThetaResolution(16);s.SetPhiResolution(16);s.Update();self.t=triangles(s.GetOutput())
 def test_orientation(self):
  q,r=orient(self.t);self.assertEqual(r['orientations_tested'],6);self.assertAlmostEqual(q[:,:,2].min(),0);self.assertTrue(r['after']['closed_consistent_edges']);self.assertAlmostEqual(r['before']['surface_area'],r['after']['surface_area'])
 def test_overhang(self):
  t=np.array([[[0,0,1],[0,1,1],[1,0,1]],[[0,0,0],[0,1,0],[1,0,0]]],float);self.assertEqual(overhangs(t)['face_ids'],[0])
 def test_thicken(self):
  q,r=transform(self.t,'thicken',resolution=32,offset=.04);self.assertTrue(r['after']['closed_consistent_edges']);self.assertGreater(r['after']['signed_volume_candidate'],r['before']['signed_volume_candidate'])
 def test_supports(self):
  # Sphere underside has accessible vertical paths near its outer rim.
  q,r=supports(self.t,radius=.005,gap=.03,max_columns=4);self.assertTrue(r['after']['closed_consistent_edges']);self.assertGreater(r['columns'],0);self.assertGreater(r['after']['signed_volume_candidate'],0)
 def test_invalid(self):
  with self.assertRaises(ValueError):orient(self.t[:-1])
  with self.assertRaises(ValueError):supports(self.t,radius=0)
  with self.assertRaises(ValueError):transform(self.t,'thicken',resolution=32,offset=10)
