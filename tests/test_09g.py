import unittest
import numpy as np
from stl_model_inspector import inspect, load_stl
from stl_model_inspector.geometry import intersection_candidates
from pathlib import Path
try: import vtk
except ImportError: vtk=None
class Regression09g(unittest.TestCase):
 def test_invalid_options(self):
  t=load_stl(Path(__file__).resolve().parents[1]/'datasets/tetrahedron.stl')
  for kwargs in ({'thickness_samples':0},{'thickness_threshold':float('nan')}):
   with self.assertRaises(ValueError): inspect(t,**kwargs)
 @unittest.skipIf(vtk is None, "detailed inward-ray diagnostics require VTK")
 def test_original_face_ids(self):
  t=load_stl(Path(__file__).resolve().parents[1]/'datasets/tetrahedron.stl')
  # Closed model: original IDs equal usable IDs, including shared minimum record.
  r=inspect(t,detailed=True,thickness_threshold=10)['sampled_inward_distance']
  self.assertTrue(r['thin_sampled_faces']); self.assertTrue(all(x['face_id']==x['usable_face_id'] for x in r['thin_sampled_faces']))
 def test_plane_separation(self):
  a=np.array([[0,0,0],[2,0,2],[0,2,2]],float); b=a+[0,0,.5]
  pairs,checked,unresolved,complete=intersection_candidates(np.array([a,b]),np.arange(2),1e-5)
  self.assertEqual((pairs,checked,unresolved,complete),([],1,0,True))

 @unittest.skipIf(vtk is not None, "exercises the core-only fallback")
 def test_fallback_thickness_schema(self):
  t=load_stl(Path(__file__).resolve().parents[1]/'datasets/tetrahedron.stl')
  result=inspect(t,detailed=True,thickness_threshold=10)['sampled_inward_distance']
  self.assertIn('VTK unavailable',result['status'])
  self.assertIn('thin_sampled_faces',result)
  self.assertEqual(result['thin_sampled_faces'],[])
  self.assertFalse(result['certified'])
