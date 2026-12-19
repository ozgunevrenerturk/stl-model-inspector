import unittest,tempfile
from pathlib import Path
import numpy as np
try: import vtk
except ImportError: vtk=None
from stl_model_inspector.split import fit_parts,validate
from stl_model_inspector.optimize import triangles,transform
from stl_model_inspector.repair import repair
from stl_model_inspector.convert import read_mesh,write_mesh
@unittest.skipIf(vtk is None,'VTK required')
class Release30(unittest.TestCase):
    def setUp(self):
        s=vtk.vtkCubeSource();s.Update();self.t,_=repair(triangles(s.GetOutput()))
    def test_multiaxis(self):
        parts=fit_parts(self.t,[.6]*3);self.assertEqual(len(parts),8)
        self.assertAlmostEqual(sum(validate(x)['signed_volume_candidate'] for x in parts),1,places=5)
        for x in parts:self.assertTrue((np.ptp(x,axis=(0,1))<=.600001).all())
    def test_hollow(self):
        q,r=transform(self.t,'hollow',resolution=32,offset=.15)
        self.assertTrue(r['hollowing']['sealed_cavity']);self.assertGreater(validate(q)['signed_volume_candidate'],0);self.assertLess(validate(q)['signed_volume_candidate'],.9)
    def test_3mf(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'cube.3mf';write_mesh(p,self.t);q=read_mesh(p);self.assertAlmostEqual(validate(q)['signed_volume_candidate'],1)
            with self.assertRaises(FileExistsError):write_mesh(p,self.t)
