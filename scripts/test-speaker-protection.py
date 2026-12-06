#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""gts9p-speaker-protection's decisions, without a tablet: which calibrations
it accepts, and how it finds a control whose name ALSA cut to 44 characters."""
import importlib.machinery
import importlib.util
from pathlib import Path
import unittest

PATH = Path(__file__).resolve().parents[1] / 'packaging/gts9p/usr/libexec/gts9p-speaker-protection'
loader = importlib.machinery.SourceFileLoader('gts9p_speaker_protection', str(PATH))
spec = importlib.util.spec_from_loader(loader.name, loader)
sp = importlib.util.module_from_spec(spec)
loader.exec_module(sp)


def cal(rdcs=(8640, 8722, 8724, 8816), temp=28, vsc=2232, isc=152):
    return {amp: {'rdc': r, 'temp': temp, 'vsc': vsc, 'isc': isc}
            for (amp, _s, _slot), r in zip(sp.AMPS, rdcs)}


class Calibration(unittest.TestCase):
    def test_a_normal_unit_is_accepted(self):
        sp.check_calibration(cal())
        sp.check_calibration(cal(isc=16776995))     # -221 as the file stores it

    def reject(self, c, word):
        with self.assertRaises(sp.Failure) as raised:
            sp.check_calibration(c)
        self.assertEqual(raised.exception.state, 'implausible')
        self.assertIn(word, raised.exception.detail)

    def test_out_of_range_resistance(self):
        self.reject(cal(rdcs=(8640, 8722, 8724, 0)), 'outside')
        self.reject(cal(rdcs=(8640, 8722, 8724, 20000)), 'outside')

    def test_one_speaker_far_from_the_others(self):
        self.reject(cal(rdcs=(8640, 8722, 8724, 10500)), 'from the others')

    def test_calibration_temperature(self):
        self.reject(cal(temp=-3), 'temperature')
        self.reject(cal(temp=80), 'temperature')

    def test_sense_offsets(self):
        self.reject(cal(vsc=0x100000), 'vsc')
        self.reject(cal(isc=0x7FFFFF), 'isc')

    def test_signed24(self):
        self.assertEqual(sp.signed24(16776995), -221)
        self.assertEqual(sp.signed24(152), 152)


class Names(unittest.TestCase):
    NAMES = [
        'Rear Left DSP1 Protection cd PL_TEMPERATURE',
        'Rear Left DSP1 Protection cd CAL_R',
        'Rear Left DSP1 Protection cd CAL_R_SELECTED',
        'Front Left DSP1 Protection cd L_TEMPERATURE',
        'Front Left DSP1 Protection f204 N_CAL_STATE',
        'Front Right DSP1 Protection cd _TEMPERATURE',
        'Front Right DSP1 Protection cd CAL_R',
    ]

    def test_truncated_names(self):
        r = lambda amp, alg, full: sp.resolve(self.NAMES, amp, alg, full)
        self.assertEqual(r('Rear Left', 'cd', 'CSPL_TEMPERATURE'), 'Rear Left DSP1 Protection cd PL_TEMPERATURE')
        self.assertEqual(r('Front Left', 'cd', 'CSPL_TEMPERATURE'), 'Front Left DSP1 Protection cd L_TEMPERATURE')
        self.assertEqual(r('Front Right', 'cd', 'CSPL_TEMPERATURE'), 'Front Right DSP1 Protection cd _TEMPERATURE')
        self.assertEqual(r('Front Left', 'f204', 'VIMON_CAL_STATE'), 'Front Left DSP1 Protection f204 N_CAL_STATE')

    def test_the_exact_name_wins_over_a_shorter_tail(self):
        # CAL_R must not pick CAL_R_SELECTED, and vice versa.
        self.assertEqual(sp.resolve(self.NAMES, 'Rear Left', 'cd', 'CAL_R'), 'Rear Left DSP1 Protection cd CAL_R')
        self.assertEqual(sp.resolve(self.NAMES, 'Rear Left', 'cd', 'CAL_R_SELECTED'),
                         'Rear Left DSP1 Protection cd CAL_R_SELECTED')

    def test_missing_control(self):
        self.assertIsNone(sp.resolve(self.NAMES, 'Rear Right', 'cd', 'CAL_R'))

    def test_word(self):
        self.assertEqual(sp.word(8640), '0x00,0x00,0x21,0xc0')
        self.assertEqual(sp.word(-221), '0xff,0xff,0xff,0x23')


if __name__ == '__main__':
    unittest.main()
