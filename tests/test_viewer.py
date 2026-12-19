import unittest, os
import numpy as np
from stl_model_inspector.viewer import Viewer

@unittest.skipUnless(os.environ.get('STL_TEST_RENDER')=='1','opt-in rendering test')
class Rendering(unittest.TestCase):
    def test_full_mesh_and_camera(self):
        v=Viewer()
        try:
            n=525502
            t=np.tile([[[0.,0,0],[1,0,0],[0,1,0]]],(n,1,1)); t[:,:,0]+=np.arange(n)[:,None]%725; t[:,:,1]+=np.arange(n)[:,None]//725
            bad=np.zeros(n,bool); bad[0]=True
            v.set_mesh(t,bad)
            self.assertEqual(v.mapper.GetInput().GetNumberOfCells(),n)
            a=v.frame(320,240); self.assertEqual(len(a),len(b'P6\n320 240\n255\n')+320*240*3)
            c=v.renderer.GetActiveCamera(); scale=c.GetParallelScale(); v.zoom(2); self.assertAlmostEqual(c.GetParallelScale(),scale/2)
            self.assertNotEqual(a,v.frame(320,240)); v.orbit(30,20); v.pan(20,10,240); v.reset('Top'); self.assertNotEqual(a,v.frame(320,240,True))
            v.section(True,"X",.5); self.assertEqual(v.mapper.GetNumberOfClippingPlanes(),1); v.section(False); self.assertEqual(v.mapper.GetNumberOfClippingPlanes(),0)
        finally:v.close()
