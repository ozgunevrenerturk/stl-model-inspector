import tempfile, unittest, json
from pathlib import Path
from stl_model_inspector.community_library import catalog
from stl_model_inspector.community import load_profile,save_profile

class LibraryTests(unittest.TestCase):
    def test_catalog_mixed(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); data=load_profile('community/example.json');save_profile(p/'good.json',data)
            (p/'bad.json').write_text('{broken');(p/'large.json').write_text(' '*16385)
            rows={e['file']:e for e in catalog(p)}
            self.assertEqual(rows['good.json']['status'],'geometry-checked')
            self.assertEqual(rows['good.json']['profile'],data)
            self.assertEqual(rows['good.json']['physical_validation'],'not-checked')
            self.assertEqual(rows['bad.json']['status'],'rejected');self.assertEqual(rows['large.json']['status'],'rejected')
    def test_empty_missing(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(catalog(d),[])
            with self.assertRaises(ValueError):catalog(Path(d)/'missing')
