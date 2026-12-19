import unittest
import numpy as np
try: import vtk
except ImportError: vtk=None
from stl_model_inspector.geometry import intersection_candidates, accelerated_inward_distance
from stl_model_inspector.reporting import report_lines
class NewTests(unittest.TestCase):
 def test_large_sparse(self):
  t=np.tile([[[0.,0,0],[1,0,0],[0,1,0]]],(21001,1,1)); t[:,:,0]+=np.arange(len(t))[:,None]*3
  t[-1]=t[0]; pairs,checked,_,complete=intersection_candidates(t,np.arange(len(t)),1e-5)
  self.assertTrue(complete); self.assertEqual(pairs,[[0,21000]]); self.assertEqual(checked,1)
 @unittest.skipIf(vtk is None, "detailed inward-distance diagnostics require VTK")
 def test_distance_stats(self):
  t=np.array([[[0,0,0],[0,2,0],[2,0,0]],[[0,0,3],[2,0,3],[0,2,3]]],float)
  r=accelerated_inward_distance(t,1e-5); self.assertEqual(r['sample_coverage'],1); self.assertAlmostEqual(r['p05_sampled_inward_distance'],3)
 def test_report_summary(self):
  r=report_lines({'diagnostics':{'pairs':[[1,2]]},'not_checked':['wall_thickness']}); self.assertTrue(any('1 entries' in x for x in r)); self.assertIn('• wall thickness',r)
