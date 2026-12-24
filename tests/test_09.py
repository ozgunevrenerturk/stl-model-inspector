import unittest
import numpy as np
from stl_model_inspector.geometry import section_contours
from stl_model_inspector.advanced import sampled_surface_distance
from stl_model_inspector import load_stl
from pathlib import Path
class NewGeometry(unittest.TestCase):
 def setUp(self): self.t=load_stl(Path(__file__).resolve().parents[1]/'datasets/tetrahedron.stl')
 def test_closed_section(self):
  r=section_contours(self.t,2,.5); self.assertEqual(r['closed_contours'],1); self.assertAlmostEqual(r['loop_unsigned_areas'][0],.125); self.assertAlmostEqual(r['contour_perimeter'],1+2**.5/2)
 def test_open_section(self):
  r=section_contours(self.t[:1],2,.5); self.assertIsNone(r['contour_perimeter'])
 def test_surface_distance(self):
  try: import vtkmodules  # noqa: F401
  except ImportError: self.skipTest('optional VTK unavailable')
  a=np.array([[[0,0,0],[2,0,0],[0,2,0]]],float); b=np.array([[[0,0,0],[1,1,0],[0,2,0]],[[0,0,0],[2,0,0],[1,1,0]]],float)
  r=sampled_surface_distance(a,b); self.assertAlmostEqual(r['first_to_second']['maximum'],0); self.assertAlmostEqual(r['second_to_first']['maximum'],0)
  r=sampled_surface_distance(a,b+[0,0,3]); self.assertAlmostEqual(r['first_to_second']['maximum'],3)
