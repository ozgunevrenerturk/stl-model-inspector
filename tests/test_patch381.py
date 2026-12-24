import unittest
from threading import Event

import numpy as np

from stl_model_inspector.printprep import supports


class SupportCancellation(unittest.TestCase):
    def test_cancel_before_planning(self):
        stop = Event()
        stop.set()
        with self.assertRaisesRegex(RuntimeError, 'cancelled'):
            supports(np.zeros((1, 3, 3)), cancel_event=stop)
