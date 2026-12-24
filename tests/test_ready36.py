"""One-step print preparation, in Python and in the browser engine."""
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np

from stl_model_inspector.core import inspect, load_stl
from stl_model_inspector.ready import lay_down, main, make_ready
from stl_model_inspector.repair import repair
from stl_model_inspector.three_mf import read

try:
    import vtk
except ImportError:
    vtk = None
ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'datasets'
VOLUME = inspect(load_stl(DATA / 'bracket.stl'))['signed_volume_candidate']


def damaged(seed):
    rng = np.random.default_rng(seed)
    t = load_stl(DATA / 'bracket.stl')
    t = t[rng.random(len(t)) > .02].copy()
    flip = rng.random(len(t)) < .02
    t[flip] = t[flip][:, ::-1]
    return t


class Ready(unittest.TestCase):
    def test_random_damage_is_closed_at_the_right_volume(self):
        for seed in range(8):
            _, r = repair(damaged(seed), curved=True)
            self.assertTrue(r['after']['closed_consistent_edges'], seed)
            self.assertAlmostEqual(r['after']['signed_volume_candidate'], VOLUME, delta=.01 * VOLUME)

    def test_lays_a_tipped_part_flat(self):
        t = load_stl(DATA / 'bracket.stl')
        tipped = t @ np.array([[1, 0, 0], [0, 0, -1], [0, 1, 0]], float).T @ np.array([[.8, -.6, 0], [.6, .8, 0], [0, 0, 1]]).T
        tipped = tipped @ np.array([[1, 0, 0], [0, .8, -.6], [0, .6, .8]]).T
        q, turned = lay_down(tipped)
        self.assertTrue(turned)
        self.assertAlmostEqual(q[:, :, 2].min(), 0)
        n = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
        flat = (q[:, :, 2].max(axis=1) < 1e-3)
        self.assertGreater(np.linalg.norm(n[flat], axis=1).sum() / 2, 500)
        self.assertAlmostEqual(inspect(q)['signed_volume_candidate'], VOLUME, places=2)

    def test_reports_size_and_rejects_bad_input(self):
        t = load_stl(DATA / 'bracket.stl')
        self.assertFalse(make_ready(t, (50, 50, 50), add_supports=False)[2]['fits'])
        spun = make_ready(t, (45, 65, 50), add_supports=False, turn=False)[2]
        self.assertTrue(spun['fits']); self.assertTrue(spun['turned'])
        with self.assertRaises(ValueError): make_ready(t, (0, 1, 1))
        with self.assertRaisesRegex(ValueError, 'could not be closed'): make_ready(t[:1])

    def test_command_never_overwrites(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / 'part.3mf'
            args = [str(DATA / 'bracket_broken.stl'), str(out), '--no-supports']
            self.assertEqual(main(args), 0)
            before = out.read_bytes()
            self.assertAlmostEqual(inspect(read(out))['signed_volume_candidate'], VOLUME, places=0)
            self.assertEqual(main(args), 2)
            self.assertEqual(out.read_bytes(), before)

    @unittest.skipIf(vtk is None, 'VTK required')
    def test_supports_are_separate_closed_shells(self):
        model, columns, r = make_ready(load_stl(DATA / 'bracket_broken.stl'))
        self.assertGreater(r['supports'], 0)
        self.assertEqual(r['supports_on_model'], r['supports'])
        whole = inspect(np.concatenate((model, columns)))
        self.assertTrue(whole['closed_consistent_edges'])
        self.assertEqual(whole['edge_connected_components'], 1 + r['supports'])


SCRIPT = '''const [,W,file,out]=process.argv,E=require(W+"/engine.js"),P=require(W+"/prep.js"),fs=require("fs");
const b=fs.readFileSync(file),r=P.prepare(E.parse(b.buffer.slice(b.byteOffset,b.byteOffset+b.length)));
P.to3mf(r.model,r.supports.t,[110,110,0]).then(d=>{fs.writeFileSync(out,d);fs.writeFileSync(out+".m.stl",P.toStl(r.model));fs.writeFileSync(out+".s.stl",P.toStl(r.supports.t));
console.log(JSON.stringify({ok:r.ok,count:r.supports.count,covered:r.supports.covered,fits:r.fits}))});'''


@unittest.skipUnless(shutil.which('node'), 'Node.js required')
class Browser(unittest.TestCase):
    def test_file_opens_in_the_python_engine(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / 'a.3mf'
            run = subprocess.run(['node', '-e', SCRIPT, str(ROOT / 'web'), str(DATA / 'bracket_broken.stl'), str(out)], capture_output=True, text=True, check=True)
            r = json.loads(run.stdout)
            self.assertTrue(r['ok'] and r['fits']); self.assertGreater(r['count'], 0); self.assertGreater(r['covered'], .8)
            whole = inspect(read(out))
            self.assertTrue(whole['closed_consistent_edges'])
            self.assertEqual(whole['edge_connected_components'], 1 + r['count'])
            model = load_stl(str(out) + '.m.stl')
            self.assertAlmostEqual(inspect(model)['signed_volume_candidate'], VOLUME, places=0)
            if vtk is not None:
                from stl_model_inspector.support_checks import surface_collision
                s = surface_collision(model, load_stl(str(out) + '.s.stl'), 20000000)
                self.assertEqual(s['status'], 'no-surface-intersection-detected')


if __name__ == '__main__':
    unittest.main()
