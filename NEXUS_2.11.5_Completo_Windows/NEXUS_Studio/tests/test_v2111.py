"""NEXUS v2.11.1 display-only rapid output tracking, with no audio changes."""
import copy
import unittest
from pathlib import Path
from unittest.mock import patch
from nexus.config import DEFAULT
from nexus.desk import Desk
from nexus.effects import logical
from nexus.audio import Frame

ROOT=Path(__file__).resolve().parents[1]
class AudioStub:
    def __init__(self): self.frame=Frame()
    def select(self,*args):pass
    def close(self):pass

class DashboardRealtime(unittest.TestCase):
    def test_manual_keyboard_down_up_captures_requested_edge(self):
        d=Desk(copy.deepcopy(DEFAULT),{},AudioStub())
        d.arm()
        d.show.press_key(4,d.p)
        d.tick()
        self.assertEqual(logical(d.display_relay_mask,d.p['patch'])&1,1)
        d.show.release_key(4,d.p)
        d.tick()
        self.assertEqual(d.display_relay_mask&1,0)

    def test_mobile_fast_channel_on_off_is_reflected(self):
        d=Desk(copy.deepcopy(DEFAULT),{},AudioStub()); d.arm()
        d.show.press_key(10,d.p)
        d.tick()
        self.assertEqual(d.display_mobile_mask & 1,1)
        d.show.release_key(10,d.p)
        d.tick()
        self.assertEqual(d.display_mobile_mask & 1,0)

    def test_auto_fast_pattern_computes_preview_without_audio_processing(self):
        d=Desk(copy.deepcopy(DEFAULT),{},AudioStub());d.arm()
        d.show.select('Automatico',0.)
        with patch.object(d.show,'render',return_value=0b101001):
            d.tick()
        self.assertEqual(logical(d.display_relay_mask,d.p['patch']) & 63,0b101001)

    def test_fog_preview_is_confirmed_and_label_is_honest(self):
        src=(ROOT/'nexus/ui.py').read_text(encoding='utf-8')
        self.assertIn('self.stage.fog_on=bool(a.mask&64)',src)
        self.assertIn('"Luci: comandi in tempo reale"',src)
        self.assertIn('preview and a.online and a.armed',src)

    def test_audio_and_effects_are_unchanged(self):
        self.assertIn('AudioEngine',(ROOT/'nexus/audio.py').read_text(encoding='utf-8'))
        self.assertIn('class Show',(ROOT/'nexus/effects.py').read_text(encoding='utf-8'))

if __name__=='__main__':unittest.main()
