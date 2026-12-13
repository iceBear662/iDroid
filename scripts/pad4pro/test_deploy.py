# SPDX-License-Identifier: GPL-3.0-or-later
import unittest
from unittest.mock import patch
import deploy_lab as d


class DeployTest(unittest.TestCase):
    def test_write_requires_consent(self):
        for action in ('install','stage'):
            with patch('sys.argv',['deploy',action]), patch('sys.stderr'), patch('deploy_lab.shell') as adb:
                with self.assertRaises(SystemExit):
                    d.main()
                adb.assert_not_called()

    def test_no_overwrite(self):
        with patch('deploy_lab.shell',return_value='package:'+d.PKG),patch('subprocess.run') as run:
            with self.assertRaises(ValueError):
                d.install()
            run.assert_not_called()

    def test_distinct_uids(self):
        with patch('deploy_lab.identity',side_effect=[('10001','/a'),('10001','/b')]):
            with self.assertRaises(ValueError):
                d.check_app()

    def test_storage(self):
        with patch('deploy_lab.shell',return_value='/dev/x 90000000 80000000 10000000 88% /data'):
            with self.assertRaises(ValueError):
                d.check_storage()

    def test_wrong_root(self):
        with patch('deploy_lab.shell',side_effect=['11000','/data/user/0/'+d.ORIG]):
            with self.assertRaises(ValueError):
                d.identity(d.PKG)

    @patch('deploy_lab.sp.run')
    @patch('deploy_lab.sandbox')
    def test_recover_transfer(self, sandbox, run):
        from pathlib import Path
        p=Path(__file__)
        dest='files/mac/firmware/test.dmg'
        tmp=dest+'.'+'f'*32
        sandbox.side_effect=[f'{p.stat().st_size} {tmp}', 'digest  '+tmp, '']
        d.stage_file(p,'digest',dest)
        run.assert_not_called()
        self.assertTrue(sandbox.call_args.args[0].endswith('mv '+tmp+' '+dest))

    @patch('deploy_lab.sp.run')
    @patch('deploy_lab.sandbox')
    def test_no_replace_corrupt_dest(self, sandbox, run):
        from pathlib import Path
        p=Path(__file__)
        dest='files/mac/firmware/test.dmg'
        sandbox.side_effect=[f'{p.stat().st_size} {dest}', 'bad  '+dest]
        with self.assertRaises(ValueError):
            d.stage_file(p,'digest',dest)
        run.assert_not_called()
        self.assertEqual(sandbox.call_count,2)

    def test_variant_does_not_enable_install(self):
        with patch('sys.argv',['deploy','install','--variant','wallpaper','--exclusive']), \
             patch('sys.stderr'), patch('deploy_lab.shell') as adb:
            with self.assertRaises(SystemExit):
                d.main()
            adb.assert_not_called()
