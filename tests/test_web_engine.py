"""The browser engine must agree with the Python engine."""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

from stl_model_inspector.core import inspect, load_stl

ROOT = Path(__file__).resolve().parents[1]
KEYS = ('triangle_count', 'boundary_edges', 'non_manifold_edges', 'winding_conflict_edges', 'edge_connected_components', 'closed_consistent_edges')
SCRIPT = '''const E=require(process.argv[1]),fs=require("fs");const b=fs.readFileSync(process.argv[2]);
const r=E.inspect(E.parse(b.buffer.slice(b.byteOffset,b.byteOffset+b.length)));delete r.open_edges;console.log(JSON.stringify(r));'''


@unittest.skipUnless(shutil.which('node'), 'Node.js required')
class WebEngine(unittest.TestCase):
    def test_same_result(self):
        for path in sorted((ROOT / 'datasets').glob('*.stl')):
            with self.subTest(path.name):
                run = subprocess.run(['node', '-e', SCRIPT, str(ROOT / 'web' / 'engine.js'), str(path)], capture_output=True, text=True, check=True)
                web, py = json.loads(run.stdout), inspect(load_stl(path))
                for key in KEYS: self.assertEqual(web[key], py[key], key)
                for key, ids in web['issues'].items(): self.assertEqual(ids, py['issues'][key], key)
                self.assertAlmostEqual(web['surface_area'], py['surface_area'], places=6)
                if py['signed_volume_candidate'] is None: self.assertIsNone(web['signed_volume_candidate'])
                else: self.assertAlmostEqual(web['signed_volume_candidate'], py['signed_volume_candidate'], places=6)

    def test_calculators(self):
        subprocess.run(['node', str(ROOT / 'web' / 'test.js')], check=True, capture_output=True)


if __name__ == '__main__':
    unittest.main()
