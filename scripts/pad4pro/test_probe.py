# SPDX-License-Identifier: GPL-3.0-or-later
import unittest
from unittest.mock import patch
import probe


class ProbeTests(unittest.TestCase):
    def test_ring(self):
        rows = '8333333\n1\t100\t3\n2 100 4\n3 0 5\n4 9223372036854775807 6\n'
        self.assertEqual(probe.parse(rows), {100})

    def test_no_pauses(self):
        result = probe.pooled([{'present_ns':[0,10**7,2*10**7]},
                               {'present_ns':[10**10,10**10+4*10**7]}])
        self.assertEqual(result['fps'],50)
        self.assertEqual(result['p95_ms'],40)

    def test_separate_layers(self):
        raw = ('RequestedLayerState{abc SurfaceView[dev.pad4pro.lab/dev.pad4pro.lab.MainActivity](BLAST)#110 parentId=2}\n'
               'RequestedLayerState{PadLab display#201 parentId=3}\n'
               'RequestedLayerState{iDroid panel#301 parentId=5}')
        self.assertTrue(probe.layer_for(raw,probe.LAB,False).endswith('#110'))
        self.assertEqual(probe.layer_for(raw,probe.LAB,True),'PadLab display#201')
        self.assertEqual(probe.layer_for(raw,probe.OFFICIAL,True),'iDroid panel#301')
        with self.assertRaises(SystemExit):
            probe.layer_for(raw+raw,probe.LAB,True)
        with self.assertRaises(SystemExit):
            probe.layer_for(raw,probe.OFFICIAL,False)

    def test_empty(self):
        with self.assertRaises(ValueError):
            probe.summarize([100,100])

    def test_no_input_without_consent(self):
        with patch('probe.shell',return_value='OPD2409') as shell, \
             patch('sys.argv',['probe','motion']), patch('sys.stderr'):
            with self.assertRaises(SystemExit):
                probe.main()
            shell.assert_called_once_with('getprop ro.product.model')

    def test_foreground(self):
        with patch('probe.shell',return_value='other'):
            with self.assertRaises(SystemExit):
                probe.guard()


class LaunchTests(unittest.TestCase):
    def test_stat(self):
        stat = '29 (System Settings) S '+'0 '*18+'1234 0 0'
        self.assertEqual(probe.app_start(stat,'29','System Settings',100,12,13),12.34)
        for pid,app,tap,seen in [('29','Terminal',12,13), ('28','System Settings',12,13),
                                 ('29','System Settings',12.5,13),('29','System Settings',12,12.2)]:
            self.assertIsNone(probe.app_start(stat,pid,app,100,tap,seen))

    @patch('probe.guard')
    @patch('probe.time.sleep')
    def test_new_client(self, sleep, guard):
        old='client 1 opened (25 Terminal)'
        obs=['100','',old,'10 0','10.1 0\n'+old+'\n10.2 0',
             '10.3 0\nclient 2 opened (27 Terminal)\n10.4 0',
             '27 (Terminal) S '+'0 '*18+'1010']
        report={}
        with patch('probe.shell',side_effect=obs):
            probe.measure_dock(report,'Terminal')
        self.assertEqual(report['gpu_seen_s'],10.4)
        self.assertEqual(report['gpu_last_absent_s'],10.1)
        self.assertEqual(report['process_start_s'],10.1)


if __name__ == '__main__':
    unittest.main()
