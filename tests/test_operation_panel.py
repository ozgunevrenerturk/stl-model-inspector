import unittest, os
try:
    import tkinter as _tkinter  # noqa: F401
    TK_AVAILABLE=True
except ImportError:
    TK_AVAILABLE=False
from stl_model_inspector.operation_panel import parse_options, open_operations, MODES
class Parameters(unittest.TestCase):
    def test_validation(self):
        self.assertEqual(parse_options('reduce',{'reduction':'50'}),{'reduction':.5})
        for v in ('nan','inf','0','96'):
            with self.assertRaises(ValueError):parse_options('reduce',{'reduction':v})
    @unittest.skipUnless(os.environ.get('STL_TEST_RENDER')=='1' and TK_AVAILABLE,'desktop display and Tk required')
    def test_actual_widgets(self):
        import tkinter as tk
        from tkinter import ttk
        from unittest.mock import patch
        from types import SimpleNamespace
        root=tk.Tk();self.addCleanup(root.destroy)
        calls=[]; app=SimpleNamespace(root=root,tabs=ttk.Notebook(root),run_operation=lambda *a:calls.append(a));app.tabs.pack()
        select,fields,apply=open_operations(app,'test.stl')
        for mode in MODES:
            select.set(mode);select.event_generate('<<ComboboxSelected>>');root.update()
            if mode=='local-thicken':fields['region'].set('0 0 0 1 1 1')
            with patch('tkinter.messagebox.askyesno',return_value=True):apply()
            self.assertEqual(calls[-1][1],mode)
        self.assertEqual(len(calls),len(MODES))
