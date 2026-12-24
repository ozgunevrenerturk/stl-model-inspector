"""Regressions found by running realistic parts instead of tetrahedra and cubes."""
import errno
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from stl_model_inspector.core import inspect, load_stl
from stl_model_inspector.repair import export_stl, repair
from stl_model_inspector.reporting import export_reports, findings, summary_text, verdict

try:
    import vtk
except ImportError:
    vtk = None
DATA = Path(__file__).resolve().parents[1] / 'datasets'


def ascii_stl(triangles, name):
    body = ''.join(
        'facet normal 0 0 0\nouter loop\n' + ''.join('vertex %r %r %r\n' % tuple(map(float, v)) for v in f)
        + 'endloop\nendfacet\n' for f in triangles)
    return f'solid {name}\n{body}endsolid {name}\n'


def sphere(radius=20, resolution=60):
    from stl_model_inspector.optimize import triangles
    s = vtk.vtkSphereSource()
    s.SetRadius(radius); s.SetThetaResolution(resolution); s.SetPhiResolution(resolution); s.Update()
    return triangles(s.GetOutput())


class Files(unittest.TestCase):
    def setUp(self):
        self.t = load_stl(DATA / 'tetrahedron.stl')
        self.dir = tempfile.TemporaryDirectory(); self.addCleanup(self.dir.cleanup)
        self.path = Path(self.dir.name)

    def test_non_ascii_solid_names(self):
        for encoding in ('utf-8', 'utf-8-sig', 'cp1254'):
            p = self.path / 'a.stl'; p.write_bytes(ascii_stl(self.t, 'Parça_göbek_şase').encode(encoding))
            np.testing.assert_allclose(load_stl(p), self.t)

    def test_broken_text_reports_the_line(self):
        p = self.path / 'a.stl'; p.write_text(ascii_stl(self.t, 'parça').replace('endloop', 'oops', 1), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'line 7'): load_stl(p)

    def test_export_without_hard_links(self):
        target = self.path / 'usb.stl'
        with mock.patch('os.link', side_effect=OSError(errno.EPERM, 'exFAT')):
            export_stl(target, self.t); before = target.read_bytes()
            with self.assertRaises(FileExistsError): export_stl(target, self.t)
        self.assertEqual(target.read_bytes(), before)
        self.assertEqual(os.listdir(self.path), ['usb.stl'])

    def test_sample_part_repairs_to_watertight(self):
        broken = inspect(load_stl(DATA / 'bracket_broken.stl'))
        self.assertEqual(verdict(broken), 'Problems found'); self.assertGreaterEqual(len(findings(broken)), 3)
        _, r = repair(load_stl(DATA / 'bracket_broken.stl'))
        self.assertTrue(r['after']['closed_consistent_edges'])
        self.assertAlmostEqual(r['after']['signed_volume_candidate'], inspect(load_stl(DATA / 'bracket.stl'))['signed_volume_candidate'], places=1)

    def test_readable_reports(self):
        r = {'file': '<b>.stl', **inspect(load_stl(DATA / 'open_tetrahedron.stl'))}
        self.assertIn('3 open edges', summary_text(r))
        p = self.path / 'r.html'; export_reports(p, [r]); text = p.read_text(encoding='utf-8')
        self.assertIn('Problems found', text); self.assertNotIn('<b>', text)

    def test_cli_summary(self):
        out = subprocess.run([sys.executable, '-m', 'stl_model_inspector.cli', '--summary', str(DATA / 'bracket.stl')],
                             capture_output=True, text=True, env={**os.environ, 'PYTHONPATH': str(DATA.parent / 'src'), 'PYTHONIOENCODING': 'utf-8'})
        self.assertEqual(out.returncode, 0, out.stderr); self.assertIn('Watertight', out.stdout)


@unittest.skipIf(vtk is None, 'VTK required')
class Geometry(unittest.TestCase):
    def test_supports_on_curved_model(self):
        from stl_model_inspector.printprep import supports
        q, r = supports(sphere())
        self.assertGreater(r['pin_count'], 20); self.assertTrue(r['after']['closed_consistent_edges'])
        self.assertEqual(r['surface_collision']['status'], 'no-solid-overlap-detected')

    def test_supports_inside_a_bore(self):
        from stl_model_inspector.printprep import supports
        q, r = supports(load_stl(DATA / 'bracket.stl'), radius=.8)
        self.assertGreater(r['on_model_count'], 0)

    def test_no_supports_inside_overlapping_solids(self):
        from stl_model_inspector.printprep import supports
        s = sphere(resolution=40); _, r = supports(np.concatenate((s, s + [15, 0, 0])))
        self.assertGreater(r['columns'], 0)

    def test_no_overhang_message(self):
        from stl_model_inspector.optimize import triangles
        from stl_model_inspector.printprep import supports
        c = vtk.vtkCubeSource(); c.Update()
        with self.assertRaisesRegex(ValueError, 'needs no supports'): supports(triangles(c.GetOutput()))

    def test_connector_avoids_hollow_centre(self):
        from stl_model_inspector.connectors import connected_split
        from stl_model_inspector.split import validate
        s = vtk.vtkSuperquadricSource(); s.SetToroidal(1); s.SetSize(20); s.SetThetaResolution(48); s.SetPhiResolution(48); s.Update()
        from stl_model_inspector.optimize import triangles
        t = triangles(s.GetOutput())
        for q in connected_split(t, 0, 0, 1.8, 5, .6): validate(q)
        with self.assertRaisesRegex(ValueError, 'does not fit'): connected_split(t, 0, 0, 4.5, 5, .6)

    def test_intersections_match_known_counts(self):
        from stl_model_inspector.geometry import intersection_candidates
        rng = np.random.default_rng(5)
        soup = rng.random((1500, 3, 3)) * .15 + rng.random((1500, 1, 3))
        flat = soup.copy(); flat[:, :, 2] = np.round(flat[:, :, 2].mean(1) * 3)[:, None] / 3
        # Counts recorded from the original scalar implementation (0.34.0).
        for t, expected in ((soup, (486, 3098, 644)), (flat, (3628, 6488, 2860))):
            pairs, checked, unresolved, complete = intersection_candidates(t, np.arange(len(t)), 1e-5, 1000000)
            self.assertEqual((len(pairs), checked, unresolved, complete), (*expected, True))


if __name__ == '__main__':
    unittest.main()
