import unittest
import numpy as np
from stl_model_inspector.support_designer import design
class DesignerTests(unittest.TestCase):
 def test_profiles(self):
  for sides in (3,6,12,32):
   for twist in (0,45,180):
    q,r=design(sides=sides,twist=twist,taper=.8)
    self.assertTrue(r['closed_consistent_edges']);self.assertGreater(r['signed_volume_candidate'],0)
    self.assertEqual(q[:,:,2].min(),0);self.assertEqual(q[:,:,2].max(),10)
 def test_invalid(self):
  for kw in ({'wall':2},{'sides':2},{'levels':129},{'twist':float('nan')},{'taper':0}):
   with self.assertRaises(ValueError):design(**kw)
 def test_scale(self):
  _,a=design();_,b=design(height=20,radius=2,wall=.5)
  self.assertAlmostEqual(b['signed_volume_candidate']/a['signed_volume_candidate'],8)
