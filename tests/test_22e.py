import unittest,tempfile
from pathlib import Path
import numpy as np
try: import vtk
except ImportError: vtk=None
from stl_model_inspector.optimize import triangles
from stl_model_inspector.repair import export_stl
from stl_model_inspector.support_preview import generate_candidate
@unittest.skipIf(vtk is None, "VTK extra unavailable")
class RepairPreview(unittest.TestCase):
 def test_reverse_copy(self):
  s=vtk.vtkSphereSource();s.SetThetaResolution(16);s.SetPhiResolution(16);s.Update();t=triangles(s.GetOutput())[:,::-1]
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'model.stl';export_stl(p,t);before=p.read_bytes();opts=dict(radius=.005,gap=.03,max_columns=4)
   with self.assertRaisesRegex(ValueError,'Model blocked'):generate_candidate(p,opts)
   q,r,c=generate_candidate(p,opts,'repair');self.assertGreater(len(q),0);self.assertIsNotNone(c);self.assertEqual(before,p.read_bytes())
