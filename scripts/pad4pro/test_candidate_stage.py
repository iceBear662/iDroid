# SPDX-License-Identifier: GPL-3.0-or-later
"""Exercise real app sources, without signing or contacting a device."""
from pathlib import Path
import tempfile
import unittest
import lab


class CandidateStageTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        lab.stage(self.root)
        self.java = self.root/'app/src/dev/idroid/panel'

    def test_layer_names(self):
        code = (self.root/'app/jni/display.c').read_text()
        self.assertIn('ASurfaceControl_create(new_parent, "PadLab display")', code)
        self.assertIn('ASurfaceControl_createFromWindow(new_window, "PadLab display host")', code)
        self.assertNotIn('iDroid panel', code)
        self.assertIn('Java_dev_pad4pro_lab_DisplayLink_setFling', code)

    def test_no_official_update_prompt(self):
        for path in self.java.glob('*.java'):
            self.assertNotIn('UpdateCheck.onLaunch(', path.read_text(), path.name)
