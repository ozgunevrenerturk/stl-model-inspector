"""The support design a person picks is the design they get."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np

from stl_model_inspector.core import inspect, load_stl
from stl_model_inspector.repair import export_stl
from stl_model_inspector.support_profiles import PROFILES
from stl_model_inspector.support_styles import GALLERY, NETWORK_BODY, SIDES, outline, styled_column

try:
    import vtk
except ImportError:
    vtk = None
ROOT = Path(__file__).resolve().parents[1]
BRACKET = ROOT / 'datasets' / 'bracket.stl'


def box(size, at):
    v = np.array([[x, y, z] for x in (0, 1) for y in (0, 1) for z in (0, 1)], float) * size + at
    return np.array([[v[q[0]], v[q[i]], v[q[i + 1]]] for q in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)) for i in (1, 2)])


SHELF = np.concatenate((box((4, 30, 30), (-10, 0, 0)), box((40, 30, 4), (0, 0, 26))))


class Shapes(unittest.TestCase):
    def test_every_body_is_closed_and_inside_its_envelope(self):
        a = np.arange(SIDES) * 2 * np.pi / SIDES
        for style in (*PROFILES, 'custom'):
            for ends in ({'foot': 3}, {}, {'pointed_base': True}):
                for height in (3, 25):
                    r = inspect(styled_column(0, 0, 0, height, 1.5, .375, style, **ends))
                    self.assertTrue(r['closed_consistent_edges'], (style, ends, height)); self.assertGreater(r['signed_volume_candidate'], 0)
            for s in np.linspace(0, 20, 101):
                radii = outline(style, a, s, s / 20, 20 - s)
                self.assertLessEqual(radii.max(), 1 + 1e-9, style); self.assertGreater(radii.min(), .3, style)

    def test_each_design_has_an_icon(self):
        for name in GALLERY: self.assertTrue((ROOT / 'src/stl_model_inspector/icons' / f'{name}.png').exists(), name)


@unittest.skipIf(vtk is None, 'VTK required')
class Chosen(unittest.TestCase):
    def test_no_silent_replacement_on_a_real_part(self):
        from stl_model_inspector.printprep import supports
        for style in GALLERY:
            r = supports(load_stl(BRACKET), style=style)[1]
            self.assertLessEqual(set(r['selected_profiles']), {style, NETWORK_BODY.get(style, style)}, style)

    def test_trees_branch_and_cathedrals_have_arches(self):
        from stl_model_inspector.printprep import supports
        from stl_model_inspector.support_checks import surface_collision
        for style in ('tree-network', 'cathedral-network'):
            q, r = supports(SHELF, style=style, radius=1.5, spacing=5.)
            self.assertTrue(r['after']['closed_consistent_edges'])
            self.assertEqual(surface_collision(SHELF, q, 10**8)['status'], 'no-surface-intersection-detected')
            if style == 'tree-network': self.assertGreater(len(r['tips']), 2 * r['columns'])
            else: self.assertGreater(r['arch_count'], 10)

    @unittest.skipUnless(shutil.which('node'), 'Node.js required')
    def test_browser_designs(self):
        from stl_model_inspector.support_checks import surface_collision
        script = '''const [,W,f,d]=process.argv,E=require(W+"/engine.js"),P=require(W+"/prep.js"),fs=require("fs"),b=fs.readFileSync(f),t=E.parse(b.buffer.slice(b.byteOffset,b.byteOffset+b.length));
        console.log(JSON.stringify(Object.entries(P.STYLES).map(([s,name])=>{const r=P.prepare(t,{style:s,turn:false});fs.writeFileSync(d+"/"+s+".stl",P.toStl(r.supports.t));fs.writeFileSync(d+"/model.stl",P.toStl(r.model));return [s,name,r.state,r.supports.count,r.supports.tips]})))'''
        with tempfile.TemporaryDirectory() as d:
            export_stl(Path(d) / 'in.stl', SHELF)
            out = json.loads(subprocess.run(['node', '-e', script, str(ROOT / 'web'), d + '/in.stl', d], capture_output=True, text=True, check=True).stdout)
            self.assertEqual({s: name for s, name, *_ in out}, GALLERY)
            model = load_stl(d + '/model.stl')
            for style, _, state, count, tips in out:
                with self.subTest(style):
                    q = load_stl(f'{d}/{style}.stl')
                    self.assertEqual(state, 'enough'); self.assertTrue(inspect(q)['closed_consistent_edges'])
                    if style in ('normal', 'tree-network', 'cathedral-network'): self.assertEqual(surface_collision(model, q, 10**8)['status'], 'no-surface-intersection-detected')
                    if style == 'tree-network': self.assertGreater(tips, 2 * count)


if __name__ == '__main__':
    unittest.main()
