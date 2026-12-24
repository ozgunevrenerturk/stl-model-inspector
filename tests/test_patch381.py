import numpy as np
import pytest
from threading import Event
from stl_model_inspector.printprep import supports

def test_cancel_before_planning():
    stop=Event(); stop.set()
    with pytest.raises(RuntimeError, match='cancelled'):
        supports(np.zeros((1,3,3)),cancel_event=stop)
