# SPDX-License-Identifier: GPL-3.0-or-later
from unittest import TestCase
from guest_state import parse


class StateTests(TestCase):
    def test_expected(self):
        old = parse('yes no yes no yes yes no no'.replace(' ', '\n'))
        self.assertFalse(old['jpeg_selected'])
        self.assertTrue(old['stock_heic'])
        self.assertFalse(any(old['registry_fields'].values()))
        new = parse('no no no yes yes yes yes yes'.replace(' ', '\n'))
        self.assertTrue(new['jpeg_selected'])
        self.assertTrue(all(new['registry_fields'].values()))

    def test_no_false_success(self):
        for marks in ('yes no no yes yes yes', 'no yes no yes yes yes',
                      'no no no no yes yes', 'no no no yes yes no'):
            self.assertFalse(parse((marks+' yes yes').replace(' ', '\n'))['jpeg_selected'])
        with self.assertRaises(ValueError):
            parse('no\nno')


class BootTests(TestCase):
    def test_old_boot_and_repeat(self):
        from unittest.mock import patch
        from boot_watch import collect
        stat = '12 (SecurityAgent) S '+'0 '*18
        rows = '15.1 0\ngpu-host: client 4 opened (12 SecurityAgent)\n15.2 0'
        seen = {}
        with patch('boot_watch.shell',side_effect=[stat+'500', stat+'1510']) as read:
            t = collect(rows,10,100,seen,10)
            self.assertFalse(seen)
            collect(rows,10,100,seen,t)
            self.assertEqual(seen['SecurityAgent']['gpu_interval_s'], [5.1,5.2])
            collect(rows,10,100,seen,t)
            self.assertEqual(read.call_count,2)
