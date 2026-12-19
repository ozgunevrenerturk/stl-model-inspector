import unittest
from stl_model_inspector.support_benchmark import benchmark_profiles
from stl_model_inspector.support_profiles import PROFILES
class BenchmarkTests(unittest.TestCase):
 def test_benchmark(self):
  rows=benchmark_profiles(); self.assertEqual(len(rows),len(PROFILES)); self.assertEqual(rows[0]['volume_reduction'],0)
  self.assertTrue(all(r['closed'] and r['volume']>0 for r in rows))
 def test_scaling(self):
  a=benchmark_profiles(); b=benchmark_profiles(2,20)
  for x,y in zip(a,b): self.assertAlmostEqual(y['volume']/x['volume'],8)
