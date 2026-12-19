import unittest
import numpy as np
from stl_model_inspector.support_profiles import PROFILES,profile_mesh
from stl_model_inspector.core import inspect
class ProfileTests(unittest.TestCase):
 def test_profiles(self):
  for style in PROFILES:
   with self.subTest(style=style):
    t=profile_mesh(0,0,0,10,1,style); r=inspect(t)
    self.assertTrue(r['closed_consistent_edges']);self.assertGreater(r['signed_volume_candidate'],0)
    self.assertLessEqual(np.linalg.norm(t[:,:,:2],axis=2).max(),1.000001)
    self.assertAlmostEqual(t[:,:,2].min(),0);self.assertAlmostEqual(t[:,:,2].max(),10)
 def test_snap_less_volume(self):
  self.assertLess(inspect(profile_mesh(0,0,0,10,1,'snap'))['signed_volume_candidate'],inspect(profile_mesh(0,0,0,10,1,'normal'))['signed_volume_candidate'])
 def test_unknown(self):
  with self.assertRaises(ValueError):profile_mesh(0,0,0,10,1,'unknown')
 def test_new_profiles_distinct(self):
  styles=PROFILES[5:]; meshes=[profile_mesh(2,-3,-1,7,.5,s) for s in styles]
  for i,a in enumerate(meshes):
   self.assertTrue(np.isfinite(a).all())
   self.assertLessEqual(np.linalg.norm(a[:,:,:2]-[2,-3],axis=2).max(),.500001)
   for b in meshes[:i]: self.assertFalse(np.array_equal(a,b))
 def test_invalid_dimensions(self):
  for args in [(0,0,1,0,1),(0,0,0,1,0),(0,0,0,1,float('nan'))]:
   with self.assertRaises(ValueError):profile_mesh(*args,'accordion')
