# SPDX-License-Identifier: GPL-3.0-or-later
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

import upgrade_lab as u
from pair import check_pair, KERNEL


class UpgradeTests(TestCase):
    def test_pair_rejects_non_kernel_change(self):
        with tempfile.TemporaryDirectory() as td:
            a,b,c=[Path(td)/n for n in 'abc']
            for path,code,dex in [(a,'old','same'),(b,'new','same'),(c,'new','other')]:
                with ZipFile(path,'w') as z:
                    z.writestr(KERNEL,code)
                    z.writestr('classes.dex',dex)
            check_pair(a,b)
            with self.assertRaises(ValueError):
                check_pair(a,c)
            with self.assertRaises(ValueError):
                check_pair(a,a)

    def test_no_downgrade(self):
        with patch('upgrade_lab.signer',return_value='same'), patch('upgrade_lab.version',side_effect=[2,1]):
            with self.assertRaises(ValueError):
                u.validate_change('a','b')

    def test_no_key_change(self):
        with patch('upgrade_lab.signer',side_effect=['a','b']):
            with self.assertRaises(ValueError):
                u.validate_change('a','b')

    def test_no_official(self):
        with patch('upgrade_lab.output',return_value="package: name='dev.idroid.panel' versionCode='310'"):
            with self.assertRaises(ValueError):
                u.version('x')

    def test_live(self):
        with patch('upgrade_lab.shell',return_value='123'):
            with self.assertRaises(ValueError):
                u.idle()
        with patch('upgrade_lab.shell',return_value=''), patch('upgrade_lab.sandbox',return_value='libikernel.so'):
            with self.assertRaises(ValueError):
                u.idle()

    def test_wallpaper_only_changes_fwprep(self):
        from wallpaper import FW, payload_diff
        with tempfile.TemporaryDirectory() as td:
            base, new, bad = [Path(td)/n for n in ('base','new','bad')]
            for path,fw,kernel in [(base,'old','original'),(new,'new','original'),(bad,'new','other')]:
                with ZipFile(path,'w') as z:
                    z.writestr(KERNEL,kernel)
                    z.writestr(FW,fw)
            payload_diff(base,new)
            with self.assertRaises(ValueError):
                payload_diff(base,bad)
            with self.assertRaises(ValueError):
                payload_diff(base,base)
