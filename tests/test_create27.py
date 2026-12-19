import unittest,tempfile
from pathlib import Path
import numpy as np
from stl_model_inspector.create import create_mesh,image_grid
from stl_model_inspector.split import validate
from stl_model_inspector.repair import export_stl
from stl_model_inspector.core import load_stl

class CreateTests(unittest.TestCase):
    def test_flat_volume(self):
        for mode in ('relief','lithophane'):
            q=create_mesh(np.full((8,10),.5),mode,100,1,3,50)
            self.assertAlmostEqual(validate(q)['signed_volume_candidate'],10000)
    def test_shade(self):
        q=create_mesh(np.full((8,32),.5),'shade',100,1,3,50)
        expected=32/2*np.sin(2*np.pi/32)*(52**2-50**2)*50
        self.assertAlmostEqual(validate(q)['signed_volume_candidate'],expected)
    def test_export(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.stl'; q=create_mesh(np.linspace(0,1,80).reshape(8,10)); export_stl(p,q); validate(load_stl(p))
    def test_invalid(self):
        for a in [np.ones((1,8)),np.full((8,8),np.nan),np.ones((257,8))]:
            with self.assertRaises(ValueError): create_mesh(a)
    def test_image(self):
        try: from PIL import Image
        except ImportError: self.skipTest('Pillow unavailable')
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.png'; Image.new('RGB',(100,50),'white').save(p); a=image_grid(p,40); self.assertEqual(a.shape,(20,40)); self.assertTrue((a==1).all())
