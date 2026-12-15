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
        import re
        java = (self.java/'DisplayLink.java').read_text()
        methods = set(re.findall(r'native (?:void|long|boolean) (\w+)\(', java))
        self.assertEqual(methods, {'setSurface','setPacing','onScreenNative','setFrameRate',
                                   'setPanel','setAlpha','frameCount','frameSizeNative',
                                   'listeningNative','setCursorImage','setCursorPos'})
        self.assertEqual(set(re.findall(r'Java_dev_pad4pro_lab_DisplayLink_(\w+)\(', code)), methods)
        self.assertNotIn('Java_dev_idroid_panel_', code)

    def test_no_official_update_prompt(self):
        for path in self.java.glob('*.java'):
            self.assertNotIn('UpdateCheck.onLaunch(', path.read_text(), path.name)

    def test_macos_unicode_ime(self):
        mac = (self.java/'MacControls.java').read_text()
        self.assertNotIn('TYPE_TEXT_VARIATION_VISIBLE_PASSWORD', mac)
        self.assertNotIn('TYPE_TEXT_FLAG_NO_SUGGESTIONS', mac)
        self.assertIn('TYPE_TEXT_VARIATION_NORMAL', mac)
        self.assertIn('Character.codePointAt(text, i)', mac)
        self.assertIn('MacUnicodeHex.utf16Units(codePoint)', mac)
        helper = (self.java/'MacUnicodeHex.java').read_text()
        self.assertIn('package dev.pad4pro.lab;', helper)
        self.assertIn('0xD800', helper)
        self.assertIn('0x27', helper)

    def test_macos_audio(self):
        from check_lab import verify_mac_audio
        from io import BytesIO
        from zipfile import ZipFile
        source = self.root/'build/guest-audio-mac'
        self.assertTrue(source.is_symlink())
        self.assertEqual(source.readlink(), lab.ROOT/'build/guest-audio-mac')
        main = (self.java/'MainActivity.java').read_text()
        self.assertIn('this::syncMacVolume', main)
        self.assertNotIn('setStreamVolume(', main)
        folder = 'assets/audio-mac/iDroidAudio.driver/Contents/'
        with ZipFile(BytesIO(), 'w') as z:
            with self.assertRaises(KeyError):
                verify_mac_audio(z)
            z.write(lab.ROOT/'guest/audio/Info-mac.plist', folder+'Info.plist')
            z.writestr(folder+'MacOS/iDroidAudio', b'bad')
            with self.assertRaises(ValueError):
                verify_mac_audio(z)

    def test_existing_signer_only(self):
        missing = self.root/'missing-key'
        with self.assertRaises(RuntimeError):
            lab.signing(missing, create=False)
        self.assertFalse(missing.exists())

    def test_separate_build_root(self):
        other = self.root/'other'
        other.mkdir()
        lab.stage(other, build_root=self.root/'compiled')
        for item in ('android/ikernel','gpu','guest-audio-mac','guest-location'):
            self.assertEqual((other/'build'/item).readlink(), self.root/'compiled'/item)
