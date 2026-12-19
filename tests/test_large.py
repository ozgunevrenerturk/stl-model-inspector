import unittest, tempfile, struct
from pathlib import Path
import numpy as np
from stl_model_inspector import load_stl, inspect
class Large(unittest.TestCase):
 def test_reported_count(self):
  n=525502
  dt=np.dtype([('normal','<f4',3),('vertices','<f4',(3,3)),('attribute','<u2')])
  a=np.zeros(n,dtype=dt); a['vertices'][:,1,0]=1; a['vertices'][:,2,1]=1
  a['vertices'][:,:,0]+=np.arange(n,dtype=np.float32)[:,None]*2
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'large.stl'
   with p.open('wb') as f: f.write(bytes(80)+struct.pack('<I',n)); a.tofile(f)
   r=inspect(load_stl(p)); self.assertEqual(r['triangle_count'],n); self.assertEqual(r['boundary_edges'],3*n); self.assertEqual(r['edge_connected_components'],n); self.assertEqual(r['surface_area'],n/2)
