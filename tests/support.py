"""Shared test setup. Import this module first in every test file."""
import faulthandler
import os
import sys

# Run Qt without a display and make pyqtgraph use PyQt5.
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("PYQTGRAPH_QT_LIB", "PyQt5")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

# Safety net: if a test ever hangs, dump the stack and exit instead of blocking forever.
faulthandler.dump_traceback_later(120, exit=True)


def get_app():
    """One QApplication shared by all tests (a QCoreApplication would break the GUI tests)."""
    from PyQt5.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])
