import unittest, subprocess, sys, json
from pathlib import Path
D=Path(__file__).resolve().parents[1]/'datasets'
class Validation(unittest.TestCase):
 def invoke(self,name,*flags):
  return subprocess.run([sys.executable,'-m','stl_model_inspector.cli',*flags,str(D/name)],capture_output=True,text=True)
 def test_closed(self):
  r=self.invoke('tetrahedron.stl','--require-watertight'); self.assertEqual(r.returncode,0); self.assertTrue(json.loads(r.stdout)[0]['validation']['passed'])
 def test_open(self):
  r=self.invoke('open_tetrahedron.stl','--require-watertight'); self.assertEqual(r.returncode,1); self.assertFalse(json.loads(r.stdout)[0]['validation']['passed'])
 def test_legacy(self): self.assertEqual(self.invoke('open_tetrahedron.stl').returncode,0)
 def test_unknown(self): self.assertEqual(self.invoke('tetrahedron.stl','--require-check','wall_thickness').returncode,1)
 def test_limit(self): self.assertEqual(self.invoke('tetrahedron.stl','--max-faces','3').returncode,1)
 def test_duplicate(self): self.assertEqual(self.invoke('duplicate_face.stl','--fail-on-non-manifold').returncode,1)
