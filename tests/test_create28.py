import unittest,tempfile
from pathlib import Path
import numpy as np
from stl_model_inspector.shape_create import mask_shape,svg_shape,extrude,text_shape
from stl_model_inspector.split import validate
from stl_model_inspector.repair import export_stl
from stl_model_inspector.core import load_stl
try:
    import PIL, shapely, matplotlib  # noqa: F401
except ImportError: shapely=None
@unittest.skipIf(shapely is None,"desktop extra required")
class Create28(unittest.TestCase):
    def test_rectangle(self):
        q=extrude(mask_shape(np.ones((2,4))),20,3)
        self.assertAlmostEqual(validate(q)['signed_volume_candidate'],600)
    def test_hole(self):
        a=np.ones((5,5)); a[1:4,1:4]=0
        q=extrude(mask_shape(a),5,2)
        self.assertAlmostEqual(validate(q)['signed_volume_candidate'],32)
    def test_cutter(self):
        q=extrude(mask_shape(np.ones((10,10))),10,5,1)
        self.assertAlmostEqual(validate(q)['signed_volume_candidate'],200)
    def test_svg(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.svg'; p.write_text('<svg><polygon points="0,0 10,0 10,10 0,10"/></svg>')
            q=extrude(svg_shape(p),10,2); self.assertAlmostEqual(validate(q)['signed_volume_candidate'],200)
            p.write_text('<svg><path d="M0 0"/></svg>')
            with self.assertRaises(ValueError): svg_shape(p)
    def test_text(self):
        from PIL import ImageFont
        from matplotlib.font_manager import findfont
        f=ImageFont.truetype(findfont('DejaVu Sans'),96)
        q=extrude(text_shape('O',f.path),20,3); validate(q)
    def test_export(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'a.stl'; export_stl(p,extrude(mask_shape(np.ones((3,3))),10,2)); self.assertAlmostEqual(validate(load_stl(p))['signed_volume_candidate'],200)
