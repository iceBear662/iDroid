# SPDX-License-Identifier: GPL-3.0-or-later
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from zipfile import ZipFile
from video_build import GPU, KERNEL, check_video
from wallpaper import FW


class VideoTests(unittest.TestCase):
    def test_payloads(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)/'original.apk'
            candidate=Path(d)/'candidate.apk'
            def write(path, changes):
                with ZipFile(path,'w') as z:
                    for name in [KERNEL,*GPU,FW,'classes.dex']:
                        z.writestr(name,b'new' if name in changes else b'original')
            write(base,set())
            with patch('video_build.BASE',base), patch('video_build.sha',return_value='digest'), \
                 patch('video_build.HASH','digest'):
                write(candidate,{KERNEL,*GPU})
                check_video(candidate)
                for names in ({KERNEL},set(GPU),{KERNEL,*GPU,FW},{KERNEL,*GPU,'classes.dex'}):
                    write(candidate,names)
                    with self.assertRaises(ValueError):
                        check_video(candidate)

    def test_no_probe_while_official_live(self):
        import video_probe
        with patch('video_probe.shell',side_effect=['OPD2409','0','149']), \
             patch('video_probe.sandbox') as sandbox:
            with self.assertRaises(ValueError):
                video_probe.measure('video')
            sandbox.assert_not_called()
