import unittest
import numpy as np
from stl_model_inspector.geometry import coplanar_overlap, intersection_candidates
class Coplanar(unittest.TestCase):
 def setUp(self): self.a=np.array([[0,0,0],[2,0,0],[0,2,0]],float)
 def test_contained(self):
  b=self.a*.2+[.2,.2,0]; self.assertTrue(coplanar_overlap(self.a,b,1e-5)); self.assertEqual(intersection_candidates(np.array([self.a,b]),np.arange(2),1e-5)[0],[[0,1]])
 def test_reversed(self): self.assertTrue(coplanar_overlap(self.a,self.a[::-1],1e-5))
 def test_edge(self): self.assertFalse(coplanar_overlap(self.a,np.array([[0,0,0],[2,0,0],[0,-2,0]]),1e-5))
 def test_separate(self): self.assertFalse(coplanar_overlap(self.a,self.a+[0,0,1],1e-5))
 def test_disjoint(self): self.assertFalse(coplanar_overlap(self.a,self.a+[3,0,0],1e-5))
 def test_vertical(self): self.assertTrue(coplanar_overlap(self.a[:,[2,0,1]],(self.a*.2+[.2,.2,0])[:,[2,0,1]],1e-5))
