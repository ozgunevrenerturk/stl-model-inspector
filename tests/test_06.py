import unittest
from stl_model_inspector.reporting import report_lines
class ReportTest(unittest.TestCase):
    def test_unchecked(self):
        lines=report_lines({'issues':{'invalid_faces':[0,1]},'not_checked':['wall_thickness'],'closed_consistent_edges':True})
        self.assertIn('Invalid faces: 2',lines)
        self.assertIn('NOT CHECKED',lines)
        self.assertIn('• wall thickness',lines)
        self.assertIn('Closed consistent edges: Yes',lines)
