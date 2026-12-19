import unittest
import numpy as np
try: import vtk
except ImportError: vtk=None
from stl_model_inspector.optimize import triangles
from stl_model_inspector.repair import repair, advanced_repair
from stl_model_inspector.connectors import connected_split
from stl_model_inspector.split import validate
@unittest.skipIf(vtk is None,'VTK required')
class ConnectorTests(unittest.TestCase):
    def setUp(self):
        s=vtk.vtkCubeSource(); s.Update(); self.t,_=repair(triangles(s.GetOutput()))
    def test_pin(self):
        a,b=connected_split(self.t,0,0,.15,.15,.025,resolution=64)
        self.assertGreater(a[:,:,0].max(),.1)
        self.assertGreater(validate(a)['signed_volume_candidate'],.5)
        from stl_model_inspector.optimize import polydata
        distance=vtk.vtkImplicitPolyDataDistance(); distance.SetInput(polydata(b))
        self.assertGreater(distance.EvaluateFunction((.075,0,0)),0)
        self.assertLess(distance.EvaluateFunction((.3,0,0)),0)
    def test_magnet(self):
        for q in connected_split(self.t,2,0,.15,.15,.025,mode='magnet',resolution=64):
            self.assertLess(validate(q)['signed_volume_candidate'],.5)
    def test_invalid(self):
        with self.assertRaises(ValueError): connected_split(self.t,0,0,.001,.15,.025,resolution=64)
    def test_advanced(self):
        q,r=advanced_repair(self.t[:-1],hole_radius=2,max_sampled_deviation=2)
        validate(q)
