import unittest, tempfile, zipfile, importlib.util
from pathlib import Path
import numpy as np
from stl_model_inspector.three_mf import read, NS

class SceneTests(unittest.TestCase):
    def test_nested_instances(self):
        xml=f'''<model xmlns="{NS}" unit="centimeter"><resources><object id="1"><mesh><vertices><vertex x="0" y="0" z="0"/><vertex x="1" y="0" z="0"/><vertex x="0" y="1" z="0"/></vertices><triangles><triangle v1="0" v2="1" v3="2"/></triangles></mesh></object><object id="2"><components><component objectid="1" transform="1 0 0 0 1 0 0 0 1 2 0 0"/></components></object></resources><build><item objectid="2" transform="1 0 0 0 1 0 0 0 1 0 3 0"/><item objectid="1"/></build></model>'''
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'scene.3mf'
            with zipfile.ZipFile(p,'w') as z:z.writestr('3D/3dmodel.model',xml)
            q=read(p);np.testing.assert_allclose(q[0],[[20,30,0],[30,30,0],[20,40,0]]);self.assertEqual(len(q),2)
    def test_cycle(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'scene.3mf'
            with zipfile.ZipFile(p,'w') as z:z.writestr('3D/3dmodel.model',f'<model xmlns="{NS}"><resources><object id="1"><components><component objectid="1"/></components></object></resources><build><item objectid="1"/></build></model>')
            with self.assertRaises(ValueError):read(p)

@unittest.skipUnless(importlib.util.find_spec('fontTools') and importlib.util.find_spec('shapely'),'desktop dependencies')
class PathTests(unittest.TestCase):
    def test_hole(self):
        from stl_model_inspector.svg_path import path_shape
        self.assertAlmostEqual(path_shape('M0 0 H10 V10 H0 Z M2 2 H8 V8 H2 Z','evenodd').area,64)
    def test_arc(self):
        from stl_model_inspector.svg_path import path_shape
        self.assertAlmostEqual(path_shape('M10 0 A10 10 0 1 1 -10 0 A10 10 0 1 1 10 0 Z').area,np.pi*100,delta=1)

@unittest.skipUnless(importlib.util.find_spec('vtk'),'desktop dependencies')
class LatticeTests(unittest.TestCase):
    def test_styles(self):
        from stl_model_inspector.lattice import lattice
        from stl_model_inspector.split import validate
        for style in ('cubic','gyroid'):
            q=lattice([6,6,6],3,.5,style); self.assertLess(validate(q)['signed_volume_candidate'],216)
    def test_budget(self):
        from stl_model_inspector.lattice import lattice
        with self.assertRaises(ValueError):lattice([1000]*3,3,.5)
