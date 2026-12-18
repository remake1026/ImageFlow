"""Exercise the title-bar close button through the normal application event loop."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class WindowCloseTests(unittest.TestCase):
    def test_close_button_exits_process_and_saves_session(self):
        program = """
from app.qt.QtCore import QTimer
from main import MainWindow, main

show = MainWindow.show
def show_and_close(window):
    show(window)
    QTimer.singleShot(0, window._title_bar._close_button.click)
MainWindow.show = show_and_close
raise SystemExit(main())
"""
        with tempfile.TemporaryDirectory() as folder:
            env = dict(os.environ, IMAGEFLOW_DATA_DIR=folder, QT_QPA_PLATFORM="offscreen")
            result = subprocess.run([sys.executable, "-c", program], cwd=Path(__file__).resolve().parents[1],
                                    env=env, capture_output=True, timeout=15)
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads(Path(folder, "presets.json").read_text(encoding="utf-8"))
            self.assertIn("last_session", data)
            self.assertFalse(Path(folder, "instance.lock").exists())
