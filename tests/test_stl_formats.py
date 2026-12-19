import struct
import tempfile
import unittest
from pathlib import Path

import numpy as np

from stl_model_inspector import load_stl


class STLFormatCompatibility(unittest.TestCase):
    def write(self, folder, name, data):
        path = Path(folder) / name
        path.write_bytes(data)
        return path

    def test_ascii_keywords_are_case_insensitive(self):
        data = b"""solid UpperCase
FACET NORMAL 0 0 1
OUTER LOOP
VERTEX 0 0 0
VERTEX 1 0 0
VERTEX 0 1 0
ENDLOOP
ENDFACET
ENDSOLID UpperCase
"""
        with tempfile.TemporaryDirectory() as folder:
            triangles = load_stl(self.write(folder, "upper.stl", data))
        np.testing.assert_allclose(triangles, [[[0, 0, 0], [1, 0, 0], [0, 1, 0]]])

    def test_multiple_ascii_solids(self):
        facet = b"""facet normal 0 0 1
outer loop
vertex 0 0 0
vertex 1 0 0
vertex 0 1 0
endloop
endfacet
"""
        data = b"solid first\n" + facet + b"endsolid first\nsolid second\n" + facet + b"endsolid second\n"
        with tempfile.TemporaryDirectory() as folder:
            triangles = load_stl(self.write(folder, "multi.stl", data))
        self.assertEqual(triangles.shape, (2, 3, 3))

    def test_binary_trailing_metadata_is_ignored(self):
        record = np.zeros(1, dtype=np.dtype([
            ("normal", "<f4", 3), ("vertices", "<f4", (3, 3)), ("attribute", "<u2")
        ]))
        record["vertices"] = [[[0, 0, 0], [1, 0, 0], [0, 1, 0]]]
        payload = bytes(80) + struct.pack("<I", 1) + record.tobytes() + b"vendor-note"
        with tempfile.TemporaryDirectory() as folder:
            triangles = load_stl(self.write(folder, "trailing.stl", payload))
        self.assertEqual(triangles.shape, (1, 3, 3))

    def test_truncated_binary_has_clear_error(self):
        data = bytes(80) + struct.pack("<I", 2) + bytes(50)
        with tempfile.TemporaryDirectory() as folder:
            path = self.write(folder, "truncated.stl", data)
            with self.assertRaisesRegex(ValueError, "Truncated binary STL"):
                load_stl(path)

    def test_malformed_ascii_has_line_number(self):
        data = b"solid broken\nfacet normal 0 0 1\nvertex 0 0 0\nendsolid\n"
        with tempfile.TemporaryDirectory() as folder:
            path = self.write(folder, "broken.stl", data)
            with self.assertRaisesRegex(ValueError, "line"):
                load_stl(path)



    def test_each_ascii_solid_must_be_closed(self):
        facet = b"""facet normal 0 0 1
outer loop
vertex 0 0 0
vertex 1 0 0
vertex 0 1 0
endloop
endfacet
"""
        data = (
            b"solid first\n" + facet + b"endsolid first\n"
            + b"solid second\n" + facet
        )
        with tempfile.TemporaryDirectory() as folder:
            path = self.write(folder, "unclosed-second-solid.stl", data)
            with self.assertRaisesRegex(ValueError, "unclosed SOLID|ENDSOLID"):
                load_stl(path)

    def test_truncated_binary_header_may_begin_with_solid(self):
        payload = b"solid vendor binary header".ljust(80, b"\0") + struct.pack("<I", 2) + bytes(50)
        with tempfile.TemporaryDirectory() as folder:
            path = self.write(folder, "solid-truncated-binary.stl", payload)
            with self.assertRaisesRegex(ValueError, "Truncated binary STL"):
                load_stl(path)

    def test_binary_header_may_begin_with_solid(self):
        record = np.zeros(1, dtype=np.dtype([
            ("normal", "<f4", 3), ("vertices", "<f4", (3, 3)), ("attribute", "<u2")
        ]))
        record["vertices"] = [[[0, 0, 0], [1, 0, 0], [0, 1, 0]]]
        payload = b"solid vendor binary header".ljust(80, b"\0") + struct.pack("<I", 1) + record.tobytes()
        with tempfile.TemporaryDirectory() as folder:
            triangles = load_stl(self.write(folder, "solid-binary.stl", payload))
        np.testing.assert_allclose(triangles, [[[0, 0, 0], [1, 0, 0], [0, 1, 0]]])

if __name__ == "__main__":
    unittest.main()
