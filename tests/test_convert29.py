import unittest,tempfile
from pathlib import Path
import numpy as np
from stl_model_inspector.convert import read_mesh,write_mesh,merge
try: import vtk
except ImportError: vtk=None
@unittest.skipIf(vtk is None,'VTK required')
class ConvertTests(unittest.TestCase):
    def test_roundtrip(self):
        t=np.array([[[0,0,0],[1,0,0],[0,1,0]]],float)
        with tempfile.TemporaryDirectory() as d:
            for ext in ('obj','ply','stl'):
                p=Path(d)/('mesh.'+ext);write_mesh(p,t)
                np.testing.assert_allclose(read_mesh(p),t)
                with self.assertRaises(FileExistsError):write_mesh(p,t)
    def test_merge(self):
        t=np.array([[[0,0,0],[1,0,0],[0,1,0]]],float)
        np.testing.assert_allclose(merge([t,t+3]),np.concatenate([t,t+3]))
    def test_invalid(self):
        with self.assertRaises(ValueError):merge([np.zeros((1,3,3))])
