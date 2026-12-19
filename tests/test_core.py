import unittest, tempfile, struct
from pathlib import Path
import numpy as np
from stl_model_inspector import load_stl, inspect, compare
D=Path(__file__).resolve().parents[1]/'datasets'
class Tests(unittest.TestCase):
 def setUp(self): self.t=load_stl(D/'tetrahedron.stl')
 def test_closed(self):
  r=inspect(self.t); self.assertTrue(r['closed_consistent_edges']); self.assertAlmostEqual(r['signed_volume_candidate'],1/6); self.assertAlmostEqual(r['surface_area'],1.5+np.sqrt(3)/2)
 def test_open(self): self.assertEqual(inspect(self.t[:-1])['boundary_edges'],3)
 def test_duplicate(self): self.assertEqual(inspect(np.concatenate([self.t,self.t[:1]]))['issues']['duplicate_faces'],[4])
 def test_nonmanifold(self): self.assertEqual(inspect(np.concatenate([self.t,self.t[:1]]))['non_manifold_edges'],3)
 def test_winding(self):
  t=self.t.copy(); t[0]=t[0,::-1]; self.assertEqual(inspect(t)['winding_conflict_edges'],3)
 def test_reversed(self): self.assertAlmostEqual(inspect(self.t[:,::-1])['signed_volume_candidate'],-1/6)
 def test_degenerate(self): self.assertEqual(inspect(np.concatenate([self.t,np.zeros((1,3,3))]))['issues']['degenerate_faces'],[4])
 def test_components(self): self.assertEqual(inspect(np.concatenate([self.t,self.t+10]))['edge_connected_components'],2)
 def test_invalid(self):
  t=self.t.copy(); t[0,0,0]=np.nan; self.assertEqual(inspect(t)['issues']['invalid_faces'],[0])
 def test_no_mutation(self):
  t=self.t.copy(); inspect(t); np.testing.assert_array_equal(t,self.t)
 def test_compare(self): self.assertEqual(compare(self.t,self.t[:-1])['triangle_count_delta'],-1)
 def test_binary(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'a.stl'; p.write_bytes(b'solid'+bytes(75)+struct.pack('<I',4)+b''.join(struct.pack('<12fH',0,0,0,*f.flatten(),0) for f in self.t)); np.testing.assert_array_equal(load_stl(p),self.t)
 def test_malformed(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'a.stl'; p.write_text('solid x\nvertex 1 2 3\nendsolid x'); self.assertRaises(ValueError,load_stl,p)
 def test_tolerance(self): self.assertRaises(ValueError,inspect,self.t,0)
 def test_translation(self): self.assertAlmostEqual(inspect(self.t+1000)['signed_volume_candidate'],1/6)
if __name__=='__main__': unittest.main()
