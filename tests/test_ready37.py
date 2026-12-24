"""Print ready must never say "ready" when something still needs attention."""
import io
import json
import shutil
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import numpy as np

from stl_model_inspector.core import inspect, load_stl
from stl_model_inspector.ready import describe, main, make_ready, overhang_samples, support_reach
from stl_model_inspector.repair import export_stl

try:
    import vtk
except ImportError:
    vtk = None
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'datasets'


def box(size, at=(0, 0, 0)):
    v = np.array([[x, y, z] for x in (0, 1) for y in (0, 1) for z in (0, 1)], float) * size + at
    quads = ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3))
    return np.array([[v[q[0]], v[q[i]], v[q[i + 1]]] for q in quads for i in (1, 2)])


def run(*args):
    out = io.StringIO()
    with redirect_stdout(out), redirect_stderr(out):
        code = main([str(a) for a in args])
    return code, out.getvalue()


class Attention(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory(); self.addCleanup(self.dir.cleanup)
        self.out = Path(self.dir.name) / 'a.3mf'

    def test_one_tip_does_not_vouch_for_a_large_ceiling(self):
        ceiling = np.array([[[0, 0, 20], [0, 40, 20], [40, 0, 20]], [[40, 0, 20], [0, 40, 20], [40, 40, 20]]], float)
        samples = overhang_samples(ceiling, [0, 1])
        self.assertAlmostEqual(samples[1].sum(), 1600)
        self.assertEqual(support_reach(*samples, []), 0)
        self.assertLess(support_reach(*samples, [[13.3, 13.3, 20], [26.6, 26.6, 20]]), .1)
        grid = [[x, y, 20] for x in range(0, 41, 4) for y in range(0, 41, 4)]
        self.assertGreater(support_reach(*samples, grid), .99)

    def test_advice_follows_the_support_state(self):
        r = make_ready(load_stl(DATA / 'bracket.stl'), add_supports=False)[2]
        self.assertEqual((r['support_state'], r['attention']), ('left-to-slicer', []))
        # Reach and count must agree with the state produced by make_ready.
        for state, reach, count, wanted in (
            ('partial', .4, 2, 'Keep slicer supports on'),
            ('missing', 0., 0, 'Turn on supports'),
            ('enough', .95, 12, 'Review layer preview'),
        ):
            with self.subTest(state=state):
                text = '\n'.join(describe({**r, 'support_state': state,
                                           'support_reach': reach, 'supports': count,
                                           'support_style': 'normal' if count else None}))
                self.assertIn(wanted, text)
                self.assertNotIn('supports off', text)
                if state == 'enough':
                    self.assertIn('95%', text)
                    self.assertIn('experimental', text)
                    self.assertNotIn('CHECK', text)

    @unittest.skipIf(vtk is None, 'VTK required')
    def test_failed_supports_are_not_a_success(self):
        with mock.patch('stl_model_inspector.printprep.supports', side_effect=ValueError('No support column fits')):
            code, text = run(DATA / 'bracket.stl', self.out)
        self.assertEqual(code, 1); self.assertIn('no support fits', text); self.assertTrue(self.out.exists())

    @unittest.skipIf(vtk is None, 'VTK required')
    def test_crossing_surfaces_are_reported(self):
        both = np.concatenate((box((20, 20, 20)), box((20, 20, 20), (7, 5, 3))))
        self.assertTrue(inspect(both)['closed_consistent_edges'])  # edge checks alone cannot see it
        r = make_ready(both, add_supports=False)[2]
        self.assertGreater(r['crossing_faces'], 0); self.assertIn('crossing-surfaces', r['attention'])
        self.assertEqual(make_ready(box((20, 20, 20)))[2]['crossing_faces'], 0)

    @unittest.skipIf(vtk is None, 'VTK required')
    def test_surfaces_inside_a_solid_need_no_support(self):
        table = np.concatenate((box((6, 6, 30), (17, 17, 0)), box((40, 40, 4), (0, 0, 29))))
        r = make_ready(table)[2]
        self.assertTrue(r['turned']); self.assertEqual(r['support_state'], 'not-needed')
        upright = make_ready(table, turn=False)[2]
        self.assertEqual(upright['support_state'], 'enough'); self.assertGreater(upright['supports'], 50)

    def test_without_vtk_crossings_are_unknown_not_passed(self):
        with mock.patch.dict('sys.modules', vtk=None):
            r = make_ready(box((20, 20, 20)), add_supports=False)[2]
        self.assertIsNone(r['crossing_faces']); self.assertIn('Not checked', '\n'.join(describe(r)))

    def test_units(self):
        inches = Path(self.dir.name) / 'inch.stl'; export_stl(inches, box((1, 1, 1)))
        code, text = run(inches, self.out, '--no-supports')
        self.assertEqual(code, 1); self.assertIn('set the file units', text)
        code, text = run(inches, self.out.with_name('b.3mf'), '--units', 'in')
        self.assertEqual(code, 0, text); self.assertIn('25.4 x 25.4 x 25.4', text)
        with self.assertRaises(ValueError): make_ready(box((1, 1, 1)), units='ft')


SCRIPT = '''const [,W,...files]=process.argv,E=require(W+"/engine.js"),P=require(W+"/prep.js"),fs=require("fs");
console.log(JSON.stringify(files.map(f=>{const b=fs.readFileSync(f),r=P.prepare(E.parse(b.buffer.slice(b.byteOffset,b.byteOffset+b.length)));
return {state:r.state,crossings:r.crossings,attention:r.attention,turned:r.turned,reach:r.supports.covered,size:P.bounds(r.model).size,volume:r.after.signed_volume_candidate}})))'''


@unittest.skipUnless(vtk is not None and shutil.which('node'), 'VTK and Node.js required')
class SameDecisions(unittest.TestCase):
    """Support positions may differ; every decision shown to a person may not."""

    def test_python_and_browser_agree(self):
        from stl_model_inspector.optimize import triangles
        ring = vtk.vtkSuperquadricSource(); ring.SetToroidal(1); ring.SetSize(20); ring.SetThetaResolution(48); ring.SetPhiResolution(48); ring.Update()
        ball = vtk.vtkSphereSource(); ball.SetRadius(20); ball.SetThetaResolution(40); ball.SetPhiResolution(40); ball.Update()
        ball = triangles(ball.GetOutput())
        table = np.concatenate((box((6, 6, 30), (17, 17, 0)), box((40, 40, 4), (0, 0, 29))))
        shapes = dict(box=box((20, 30, 10)), ring=triangles(ring.GetOutput()), ball=ball, balls=np.concatenate((ball, ball + [15, 0, 0])), table=table, tiny=box((1, 1, 1)))
        with tempfile.TemporaryDirectory() as d:
            files = [DATA / 'bracket.stl', DATA / 'bracket_broken.stl']
            for name, t in shapes.items():
                p = Path(d) / f'{name}.stl'; export_stl(p, t); files.append(p)
            web = json.loads(subprocess.run(['node', '-e', SCRIPT, str(ROOT / 'web'), *map(str, files)], capture_output=True, text=True, check=True).stdout)
            for path, js in zip(files, web):
                with self.subTest(path.stem):
                    model, _, py = make_ready(load_stl(path))
                    self.assertEqual(js['state'], py['support_state']); self.assertEqual(js['attention'], py['attention'])
                    self.assertEqual(js['crossings'], py['crossing_faces']); self.assertEqual(js['turned'], py['turned'])
                    self.assertAlmostEqual(js['reach'], py['support_reach'], delta=.1)
                    np.testing.assert_allclose(sorted(js['size'][:2]) + js['size'][2:], sorted(np.ptp(model.reshape(-1, 3), axis=0)[:2]) + [np.ptp(model[:, :, 2])], atol=1e-3)
                    self.assertAlmostEqual(js['volume'], inspect(model)['signed_volume_candidate'], places=3)


if __name__ == '__main__':
    unittest.main()
