import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

from stl_model_inspector.core import inspect, load_stl
from stl_model_inspector.optimize import triangles, transform
from stl_model_inspector.printprep import _support_candidates, supports
from stl_model_inspector.repair import export_stl, repair
from stl_model_inspector.support_checks import sampled_coverage
from stl_model_inspector.support_profiles import profile_mesh_between

try:
    import vtk
except ImportError:
    vtk = None


class V25GeometricIntegrity(unittest.TestCase):
    def test_float32_export_rejects_newly_collapsed_face(self):
        geometry = np.array([[
            [100_000_000.0, 0.0, 0.0],
            [100_000_001.0, 0.0, 0.0],
            [100_000_000.0, 1.0, 0.0],
        ]])
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "collapsed.stl"
            with self.assertRaisesRegex(ValueError, "collapse"):
                export_stl(target, geometry)
            self.assertFalse(target.exists())
            self.assertEqual(list(Path(folder).iterdir()), [])

    def test_repair_orients_independent_disjoint_shells(self):
        source = load_stl(Path(__file__).resolve().parents[1] / "datasets/tetrahedron.stl")
        reversed_second = source[::-1, ::-1] + np.array([10.0, 0.0, 0.0])
        candidate, report = repair(np.concatenate((source, reversed_second)))
        self.assertEqual(report["shell_orientation"]["component_count"], 2)
        self.assertEqual(report["shell_orientation"]["flipped_components"], [1])
        self.assertEqual(report["after"]["edge_connected_components"], 2)
        self.assertEqual(
            [item["status"] for item in report["after"]["component_signed_orientation"]],
            ["positive", "positive"],
        )
        self.assertEqual(len(candidate), 8)

    def test_angled_support_keeps_a_flat_bed_foot(self):
        base = np.array([4.0, 3.0, 2.0])
        tip = np.array([1.0, 2.0, 5.0])
        support = profile_mesh_between(base, tip, 0.2, "normal")
        self.assertAlmostEqual(float(support[:, :, 2].min()), base[2], places=8)
        self.assertTrue(inspect(support)["closed_consistent_edges"])

    def test_support_candidates_allocate_by_face_area(self):
        triangles_in = np.array([
            [[0.0, 0.0, 0.0], [1.0, 0.0, 0.0], [0.0, 1.0, 0.0]],
            [[10.0, 0.0, 0.0], [20.0, 0.0, 0.0], [10.0, 10.0, 0.0]],
        ])
        _, source_faces = _support_candidates(triangles_in, [0, 1], 10)
        counts = np.bincount(source_faces, minlength=2)
        self.assertEqual(counts.tolist(), [4, 6])

    @unittest.skipIf(vtk is None, "VTK unavailable")
    def test_tiny_contact_cannot_certify_whole_large_triangle(self):
        model = np.array([[[0.0, 0.0, 2.0], [1000.0, 0.0, 2.0], [0.0, 1000.0, 2.0]]])
        center = model[0].mean(axis=0)
        support = np.array([[
            [center[0] - 0.005, center[1] - 0.005, 1.7],
            [center[0] + 0.005, center[1] - 0.005, 1.7],
            [center[0], center[1] + 0.005, 1.7],
        ]])
        result = sampled_coverage(model, support, [0], 0.2, 0.2, budget=16384)
        self.assertEqual(result["hits"], 1)
        self.assertLess(result["estimated_covered_area_fraction"], 0.00011)
        self.assertFalse(result["certified"])
        self.assertEqual(result["status"], "estimate-only")

    @unittest.skipIf(vtk is None, "VTK unavailable")
    def test_voxel_thickening_reports_grid_quantization(self):
        source = Path(__file__).resolve().parents[1] / "datasets/tetrahedron.stl"
        mesh = load_stl(source)
        # A smaller-than-one-cell requested offset is rounded upward and stated.
        candidate, report = transform(mesh, "thicken", resolution=32, offset=0.01)
        self.assertGreater(len(candidate), 0)
        info = report["thickening"]
        self.assertFalse(info["exact_surface_offset"])
        self.assertGreaterEqual(info["nominal_axis_offset"], info["requested_offset"])


    def test_nested_shell_winding_is_preserved_as_ambiguous(self):
        source = load_stl(Path(__file__).resolve().parents[1] / "datasets/tetrahedron.stl")
        inner = source * 0.2
        candidate, report = repair(np.concatenate((source, inner[:, ::-1, :])))
        self.assertEqual(
            report["shell_orientation"]["status"],
            "overlapping_or_nested_component_bounds_preserved",
        )
        self.assertEqual(report["shell_orientation"]["flipped_components"], [])
        self.assertEqual(len(candidate), 8)

    @unittest.skipIf(vtk is None, "VTK unavailable")
    def test_unknown_collision_status_blocks_support_export(self):
        sphere = vtk.vtkSphereSource()
        sphere.SetRadius(2.0)
        sphere.SetThetaResolution(16)
        sphere.SetPhiResolution(16)
        sphere.Update()
        model = triangles(sphere.GetOutput())
        with patch(
            "stl_model_inspector.support_checks.surface_collision",
            return_value={"status": "unknown-budget", "pairs": 0},
        ):
            with self.assertRaisesRegex(ValueError, "No support column fits"):
                supports(model, radius=0.01, gap=0.02, max_columns=1, candidate_budget=128)


if __name__ == "__main__":
    unittest.main()
