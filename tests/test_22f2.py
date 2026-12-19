import unittest,tempfile
from pathlib import Path
from stl_model_inspector.community import load_profile,save_profile,validate_profile
class Community(unittest.TestCase):
 def test_roundtrip(self):
  data=load_profile('community/example.json')
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'profile.json';save_profile(p,data);self.assertEqual(load_profile(p),data)
   with self.assertRaises(FileExistsError):save_profile(p,data)
 def test_invalid(self):
  data=load_profile('community/example.json');data['parameters']['wall']=100
  with self.assertRaises(ValueError):validate_profile(data)

 def test_display_fields_reject_terminal_and_markup_payloads(self):
  data=load_profile('community/example.json')
  for field,value in [('name','\x1b[31mred'),('author','Name\nforged'),('name','<img src=x>')]:
   bad=dict(data);bad[field]=value
   with self.assertRaises(ValueError):validate_profile(bad)

 def test_optional_metadata_and_schema_evolution(self):
  data=load_profile('community/example.json')
  data.update(description='A plain text profile',license='CC-BY-4.0',tags=['tube','twisted'])
  validate_profile(data)
  data['tags']=['tube','TUBE']
  with self.assertRaises(ValueError):validate_profile(data)

 def test_expected_author_must_match_authenticated_actor(self):
  data=load_profile('community/example.json')
  with self.assertRaisesRegex(ValueError,'authenticated contributor'):
   validate_profile(data,expected_author='some-other-account')
  validate_profile(data,expected_author=data['author'])
