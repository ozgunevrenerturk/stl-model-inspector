import unittest
import numpy as np
from stl_model_inspector.support_network import network,NETWORKS
from stl_model_inspector.optimize import transform,triangles
from stl_model_inspector.printprep import supports
try:import vtk
except ImportError:vtk=None
@unittest.skipIf(vtk is None,'VTK unavailable')
class NewTests(unittest.TestCase):
 def test_networks(self):
  for style in NETWORKS:
   q,r=network([[-2,0,10],[2,0,10]],0,1,style)
   self.assertTrue(r['after']['closed_consistent_edges']);self.assertGreater(r['after']['signed_volume_candidate'],0);self.assertGreaterEqual(q[:,:,2].min(),-1e-6);self.assertLessEqual(q[:,:,2].max(),10.000001)
 def test_budget(self):
  with self.assertRaises(ValueError):network([[0,0,10000]],0,1,'tree-network')
 def test_custom(self):
  s=vtk.vtkSphereSource();s.SetThetaResolution(16);s.SetPhiResolution(16);s.Update();t=triangles(s.GetOutput());q,r=supports(t,radius=.005,gap=.03,max_columns=4,style='custom',custom={'wall':.001,'twist':30})
  self.assertTrue(r['after']['closed_consistent_edges']);self.assertGreater(r['accepted_targets'],0)
 def test_local(self):
  s=vtk.vtkSphereSource();s.SetThetaResolution(16);s.SetPhiResolution(16);s.Update();t=triangles(s.GetOutput());q,r=transform(t,'local-thicken',resolution=32,offset=.04,region=[[0,-1,-1],[1,1,1]])
  self.assertTrue(r['after']['closed_consistent_edges']);self.assertGreater(r['after']['signed_volume_candidate'],r['before']['signed_volume_candidate'])
