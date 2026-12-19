import unittest,tempfile
from pathlib import Path
import numpy as np
from stl_model_inspector import load_stl,inspect
from stl_model_inspector.repair import repair,export_stl
class RepairTests(unittest.TestCase):
 def setUp(self): self.t=load_stl(Path(__file__).resolve().parents[1]/'datasets/tetrahedron.stl')
 def test_hole(self):
  t,r=repair(self.t[:-1]); self.assertEqual(r['filled_triangular_holes'],1); self.assertTrue(r['after']['closed_consistent_edges'])
 def test_cleanup(self):
  t=np.concatenate([self.t,self.t[:1],np.zeros((1,3,3))]); a,r=repair(t); self.assertEqual(r['removed_faces'],2); self.assertTrue(r['after']['closed_consistent_edges']); self.assertEqual(len(t),6)
 def test_winding(self):
  t=self.t.copy(); t[1]=t[1,::-1]; a,r=repair(t); self.assertTrue(r['after']['closed_consistent_edges']); self.assertGreater(r['flipped_faces'],0)
 def test_export(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'candidate.stl'; export_stl(p,self.t); np.testing.assert_array_equal(load_stl(p),self.t); old=p.read_bytes()
   with self.assertRaises(FileExistsError):export_stl(p,self.t)
   self.assertEqual(p.read_bytes(),old)
 def test_nonmanifold_not_hidden(self):
  extra=self.t[:1].copy(); extra[0,2]+=3; a,r=repair(np.concatenate([self.t,extra])); self.assertGreater(r['after']['non_manifold_edges'],0)
