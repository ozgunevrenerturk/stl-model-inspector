import unittest
import numpy as np

from stl_model_inspector.printprep import _support_candidates


class SupportCandidateSampling(unittest.TestCase):
    def test_candidates_are_inside_triangles(self):
        triangles = np.array([[[0., 0, 0], [4, 0, 0], [0, 4, 0]]])
        points, face_ids = _support_candidates(triangles, [0], 4)
        self.assertEqual(points.shape, (4, 3))
        self.assertEqual(face_ids.tolist(), [0, 0, 0, 0])
        self.assertTrue((points[:, 0] >= 0).all())
        self.assertTrue((points[:, 1] >= 0).all())
        self.assertTrue(((points[:, 0] + points[:, 1]) <= 4).all())

    def test_candidate_budget_is_enforced(self):
        triangles = np.array([
            [[0., 0, 0], [4, 0, 0], [0, 4, 0]],
            [[10., 0, 0], [14, 0, 0], [10, 4, 0]],
        ])
        points, face_ids = _support_candidates(triangles, [0, 1], 3)
        self.assertEqual(points.shape, (3, 3))
        self.assertEqual(face_ids.shape, (3,))

    def test_spatial_order_is_independent_of_input_face_order(self):
        triangles = np.array([
            [[0., 0, 0], [4, 0, 0], [0, 4, 0]],
            [[10., 0, 0], [14, 0, 0], [10, 4, 0]],
            [[20., 0, 0], [24, 0, 0], [20, 4, 0]],
        ])
        points_a, _ = _support_candidates(triangles, [0, 1, 2], 5)
        points_b, _ = _support_candidates(triangles, [2, 1, 0], 5)
        np.testing.assert_allclose(points_a, points_b)


if __name__ == "__main__":
    unittest.main()
