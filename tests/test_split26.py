import unittest, tempfile
from pathlib import Path
import numpy as np
try: import vtk
except ImportError: vtk=None
from stl_model_inspector.split import split, fit_parts, scale, export_parts, validate
from stl_model_inspector.optimize import triangles
from stl_model_inspector.repair import repair
from stl_model_inspector.core import load_stl
@unittest.skipIf(vtk is None,'VTK required')
class SplitTests(unittest.TestCase):
    def setUp(self):
        s=vtk.vtkCubeSource(); s.Update(); self.t,_=repair(triangles(s.GetOutput()))
    def test_plane(self):
        for a in range(3):
            q=split(self.t,a,0); self.assertEqual(len(q),2)
            for x in q:self.assertAlmostEqual(validate(x)['signed_volume_candidate'],.5)
    def test_fit(self):
        q=fit_parts(self.t,[.6,1,1]); self.assertEqual(len(q),2)
        for x in q:self.assertLessEqual(np.ptp(x[:,:,0]),.6)
    def test_export(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'parts'; export_parts(p,split(self.t,0,0)); self.assertEqual(len(list(p.glob('*.stl'))),2)
            for f in p.glob('*.stl'):validate(load_stl(f))
            with self.assertRaises(FileExistsError):export_parts(p,[self.t])
    def test_invalid(self):
        with self.assertRaises(ValueError):split(self.t,0,2)
        with self.assertRaises(ValueError):split(self.t[:1],0,0)
        with self.assertRaises(ValueError):scale(self.t,[1,0,1])
    def test_scale(self):self.assertAlmostEqual(validate(scale(self.t,[2,3,4]))['signed_volume_candidate'],24)
