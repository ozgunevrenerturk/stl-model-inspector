import unittest,tempfile,json,csv
from pathlib import Path
import numpy as np
try:
 import tkinter  # noqa: F401
 from stl_model_inspector.gui import project,App
 TK_AVAILABLE=True
except ImportError:
 project=App=None
 TK_AVAILABLE=False
from stl_model_inspector.reporting import export_reports
D=Path(__file__).resolve().parents[1]/'datasets'
@unittest.skipUnless(TK_AVAILABLE, "Tk desktop dependency unavailable")
class Desktop(unittest.TestCase):
 def test_projection(self):
  t=np.array([[[1.,0,0],[0,1,0],[0,0,1]]]); np.testing.assert_allclose(project(t,0,0),t); np.testing.assert_allclose(np.linalg.norm(project(t,.5,.8),axis=2),1)
 def test_batch(self):
  r=App.analyze([D/'tetrahedron.stl',D/'missing.stl'],False); self.assertEqual(r[0]['triangle_count'],4);self.assertIn('error',r[1])
 def test_compare(self):
  r=App.analyze([D/'tetrahedron.stl',D/'open_tetrahedron.stl'],True);self.assertEqual(r[1]['triangle_count_delta'],-1)
 def test_exports(self):
  r=[{'file':'<script>','issues':{'x':[1]}},{'file':'=1+1','error':'bad'}]
  with tempfile.TemporaryDirectory() as d:
   for ext in ['json','csv','html']:export_reports(Path(d)/('r.'+ext),r)
   self.assertEqual(json.loads((Path(d)/'r.json').read_text()),r);self.assertNotIn('<script>',(Path(d)/'r.html').read_text());self.assertIn("'=1+1",(Path(d)/'r.csv').read_text())
