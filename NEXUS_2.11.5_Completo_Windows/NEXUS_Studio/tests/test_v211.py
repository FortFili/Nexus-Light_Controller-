"""Regressions for v2.11: fog firmware-valid preset, short/long, and melodic single lights."""
import copy
import unittest
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from nexus.audio import Frame
from nexus.config import DEFAULT, validate
from nexus.desk import Desk, fog_pulse_for_music
from nexus.effects import Show
from nexus.protocol import Op

ROOT=Path(__file__).resolve().parents[1]
class DummyAudio:
    def __init__(self):self.frame=Frame()
    def select(self,*a):pass
    def close(self):pass

class Fix211(unittest.TestCase):
    def make_desk(self,mode='Corta'):
        p=copy.deepcopy(DEFAULT)
        p.update(fog_music=True,fog_remote_confirmed=True,fog_music_length=mode)
        d=Desk(p,{},DummyAudio());d.arm();d.show.select('Automatico',10.)
        return d

    def test_short_preset_is_accepted_by_firmware_constraints(self):
        # Original v2.10 selected 4500 ms, rejected by Limits.valid() >= 5000.
        with patch('nexus.desk.time.monotonic') as clock:
            clock.return_value=10.
            d=self.make_desk()
            d.audio.frame=Frame(at=10.,rms=.2,energy=.7,last_drop=10.,drop_strength=.8)
            d.tick()
            self.assertEqual((d.link.states['relay'].fogmax,d.link.states['relay'].pause),(1200,5000))
            clock.return_value=10.05
            d.audio.frame=replace(d.audio.frame,at=10.05)
            d.tick()
            self.assertTrue(d.link.states['relay'].mask & 64)
            self.assertTrue(0.2 < d.link.fog_to-10.05 <= 1.2)
            self.assertIn('confermato',d.music_fog_state.lower())

    def test_long_music_fog_is_distinct_and_within_limit(self):
        frame=Frame(intensity=.8,drop_strength=.9)
        self.assertLessEqual(fog_pulse_for_music(frame,True,'Corta'),1200)
        self.assertGreater(fog_pulse_for_music(frame,True,'Lunga'),2500)
        self.assertLessEqual(fog_pulse_for_music(frame,True,'Lunga'),5000)
        with patch('nexus.desk.time.monotonic') as clock:
            clock.return_value=10.
            d=self.make_desk('Lunga');d.audio.frame=replace(frame,at=10,rms=.2,energy=.7,last_drop=10.)
            d.tick()
            self.assertEqual((d.link.states['relay'].fogmax,d.link.states['relay'].pause),(5000,6000))
            clock.return_value=10.05
            d.audio.frame=replace(d.audio.frame,at=10.05)
            d.tick()
            self.assertTrue(d.link.states['relay'].mask&64)

    def test_auto_verse_uses_single_lamp(self):
        p=copy.deepcopy(DEFAULT);p['drop_flash']=False
        show=Show();show.select('Automatico',10.)
        f=Frame(at=10.15,rms=.15,energy=.38,bpm=120,last_beat=10.15,
                last_accent=10.15,vocal=.82,bands=(.45,.8,.55))
        mask=show.render(10.15,p,f,1000)
        self.assertEqual(mask.bit_count(),1)

    def test_auto_rising_section_uses_single_lamp(self):
        p=copy.deepcopy(DEFAULT);p['drop_flash']=False
        show=Show();show.select('Automatico',10.)
        f=Frame(at=10.15,rms=.15,energy=.40,bpm=120,last_beat=10.15,
                building=True,bands=(.5,.7,.5))
        mask=show.render(10.15,p,f,1000)
        self.assertEqual(mask.bit_count(),1)

    def test_compact_fog_marker_no_caption_overlap(self):
        code=(ROOT/'nexus/widgets.py').read_text(encoding='utf-8')
        fog=code.split('def fog_marker(rect):')[1].split('def fixture(')[0]
        self.assertNotIn('Macchina del fumo',fog)
        self.assertIn("state='ON' if active else 'OFF'",fog)
        self.assertIn('fog_w=min(148',code)

    def test_existing_profile_keeps_new_fields(self):
        p=validate(copy.deepcopy(DEFAULT))
        self.assertEqual(p['fog_music_length'],'Corta')
        p['fog_music_length']='Lunga'
        self.assertEqual(validate(p)['fog_music_length'],'Lunga')

if __name__=='__main__':unittest.main()
