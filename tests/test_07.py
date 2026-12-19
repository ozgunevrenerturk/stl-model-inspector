import unittest
import numpy as np
from pathlib import Path
from stl_model_inspector import inspect, compare, load_stl
class Advanced(unittest.TestCase):
 def setUp(self): self.t=load_stl(Path(__file__).resolve().parents[1]/'datasets/tetrahedron.stl')
 def test_vertex_touch(self):
  r=inspect(np.concatenate([self.t,-self.t])); self.assertEqual(r['non_manifold_vertices'],1); self.assertTrue(r['closed_consistent_edges'])
 def test_open_link(self): self.assertEqual(inspect(self.t[:-1])['non_manifold_vertices'],0)
 def test_orientation(self):
  r=inspect(np.concatenate([self.t,self.t[:,::-1]+10])); self.assertEqual({x['status'] for x in r['component_signed_orientation']},{'positive','negative'})
 def test_compare(self):
  self.assertTrue(compare(self.t,self.t[::-1,::-1])['quantized_triangle_multiset_equal']); self.assertFalse(compare(self.t,self.t+1)['quantized_triangle_multiset_equal'])
 def test_duplicates_skip(self): self.assertIn('vertex_manifoldness',inspect(np.concatenate([self.t,self.t]))['not_checked'])
 def test_100_cases(self):
  for i in range(100):
   with self.subTest(i=i):
    t=self.t*(1+i/10)+i; r=inspect(t); self.assertEqual(r['non_manifold_vertices'],0); self.assertAlmostEqual(r['signed_volume_candidate'],(1+i/10)**3/6,places=8)
