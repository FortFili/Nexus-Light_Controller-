"""Regressions for the 2.10.0 audio gate, fast-beat and mobile GPIO changes."""
import copy
import unittest
from dataclasses import replace
from pathlib import Path
import numpy as np
from nexus.audio import Analyzer, Frame, downmix_pcm
from nexus.config import DEFAULT
from nexus.effects import Show
from nexus.protocol import firmware_markers


ROOT=Path(__file__).resolve().parents[1]


class V210(unittest.TestCase):
    def test_mobile_extra_is_gpio22_and_new_marker(self):
        code=(ROOT/'firmware/esp_mobile/esp_mobile.ino').read_text()
        self.assertIn('OUTPUT_PINS[] = {23, 22}',code)
        self.assertIn('NEXUS/FW/mobile/v6',code)
        self.assertEqual(firmware_markers('audio')[0], b'NEXUS/FW/mobile/v6')
        self.assertIn(b'NEXUS/FW/mobile/v5',firmware_markers('audio'))
        self.assertEqual(firmware_markers('relay')[0], b'NEXUS/FW/cucina/v5')

    def test_stereo_loopback_antiphase_will_not_cancel(self):
        t=np.arange(128,dtype=np.float32)
        wave=(.40*np.sin(2*np.pi*t/32)).astype('<f4')
        source=np.column_stack((wave,-wave)).astype('<f4').tobytes()
        mixed=downmix_pcm(source,2)
        self.assertGreater(float(np.std(mixed)),.20)
        paired=np.column_stack((wave,wave)).astype('<f4').tobytes()
        np.testing.assert_allclose(downmix_pcm(paired,2),wave,rtol=0,atol=1e-6)

    def test_pause_must_be_continuous_not_gap_between_beats(self):
        a=Analyzer(16000)
        rate=16000
        for i in range(260):
            at=i*.008
            t=(np.arange(128)+i*128)/rate
            # Regular source with dynamics, but never full-band silent.
            samples=(.13*np.sin(2*np.pi*440*t)*(0.4+0.6*((i%63)<13))).astype(np.float32)
            f=a.process(samples,at,DEFAULT['audio'])
            if i>=30:self.assertFalse(f.quiet)
        for i in range(100):
            f=a.process(np.zeros(128,dtype=np.float32),2.08+i*.008,DEFAULT['audio'])
        self.assertTrue(f.quiet)

    def test_suspense_has_short_blackout_not_long_silence(self):
        p=copy.deepcopy(DEFAULT);show=Show();show.select('Automatico',10)
        frame=Frame(at=10.,rms=.2,energy=.45,bpm=120,last_beat=10.,suspense=True,
                    bands=(.7,.6,.4))
        self.assertEqual(show.render(10.,p,frame,1000),0)
        self.assertEqual(show.auto_section,'Preparazione al drop')
        # Same musical passage returns to rhythm, rather than forcing black.
        frame=replace(frame,at=10.5,last_beat=10.5)
        self.assertNotEqual(show.render(10.5,p,frame,1000),0)

    def test_beats_can_use_a_recently_released_bank(self):
        p=copy.deepcopy(DEFAULT);show=Show();show.select('Automatico',10)
        first=Frame(at=10.05,rms=.15,energy=.55,bpm=120,last_beat=10.05,bands=(.8,.4,.5))
        self.assertNotEqual(show.render(10.05,p,first,1000),0)
        show.render(10.31,p,replace(first,at=10.31),1000)
        second=replace(first,at=10.55,last_beat=10.55)
        self.assertNotEqual(show.render(10.55,p,second,1000),0)

    def test_burst_anchor_does_not_jump_when_beat_updates(self):
        p=copy.deepcopy(DEFAULT);show=Show();show.select('Automatico',10)
        f=Frame(at=10,rms=.2,energy=.8,bpm=120,last_drop=10,last_beat=10)
        show.render(10,p,f,100)
        anchor=show.burst_at
        show.render(10.25,p,replace(f,at=10.25,last_beat=10.25),100)
        self.assertEqual(show.burst_at,anchor)

    def test_startup_has_brand_author_and_minimum_duration(self):
        code=(ROOT/'main.py').read_text()
        self.assertIn('Filippo Grosso',code)
        self.assertIn('SVILUPPATO DA',code)
        self.assertIn('MIN_VISIBLE_MS = 2350',code)

if __name__=='__main__':unittest.main()
