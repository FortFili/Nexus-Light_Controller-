import copy
import unittest
from dataclasses import replace
from unittest.mock import patch
from nexus.config import DEFAULT,validate
from nexus.effects import Show
from nexus.audio import AudioEngine,Frame
from nexus.desk import Desk
from nexus.protocol import Op,LIMITS,firmware_markers


class V27(unittest.TestCase):
    def test_profile_new_strobe_and_fog_settings(self):
        p=copy.deepcopy(DEFAULT)
        p.update(strobe_step=80,strobe_off=170,interval=5,fog_ms=500,fog_remote_confirmed=True)
        self.assertEqual(validate(p),p)
        self.assertEqual(validate(dict(p,strobe_step=40))['strobe_step'],50)
        self.assertEqual(validate(dict(p,interval=250))['interval'],180)
    def test_keyboard_preempts_base_and_immediate_release(self):
        p=copy.deepcopy(DEFAULT)
        with patch('nexus.desk.time.monotonic') as clock:
            clock.return_value=10.;d=Desk(p,{},AudioEngine(p['audio']));d.arm()
            d.show.base=1;d.tick()
            d.show.press_key(4,p);d.tick();self.assertEqual(d.link.key_mask,1)
            clock.return_value=10.12;d.tick();self.assertTrue(d.link.states['relay'].mask&1)
            d.show.release_key(4,p);d.tick();self.assertEqual(d.link.key_mask,0)
            self.assertFalse(d.link.states['relay'].mask&1)
            clock.return_value=10.25;d.show.press_key(4,p);d.tick()
            self.assertTrue(d.link.states['relay'].mask&1)
            d.show.release_key(4,p);d.tick();self.assertFalse(d.link.states['relay'].mask&1)
    def test_auto_fog_config_is_applied_before_first_cycle(self):
        p=copy.deepcopy(DEFAULT);p.update(fog_rule='Intervallo',interval=5,fog_ms=700)
        with patch('nexus.desk.time.monotonic') as clock:
            clock.return_value=100.;d=Desk(p,{},AudioEngine(p['audio']));d.arm()
            self.assertTrue(d.start_auto_fog())
            self.assertEqual(d.link.states['relay'].fogmax,700)
            self.assertEqual(d.link.states['relay'].pause,5000)
            d.tick();self.assertTrue(d.rules)
            clock.return_value=100.1;d.tick();self.assertTrue(d.link.states['relay'].mask&64)
            clock.return_value=100.8;d.tick();self.assertFalse(d.link.states['relay'].mask&64)
            clock.return_value=100.81;d.tick();self.assertAlmostEqual(d.next_fog,105.8)
            clock.return_value=105.82;d.tick();d.tick();self.assertTrue(d.link.states['relay'].mask&64)
    def test_manual_remote_fog_latched_and_stop(self):
        p=copy.deepcopy(DEFAULT)
        with patch('nexus.desk.time.monotonic') as clock:
            clock.return_value=100.;d=Desk(p,{},AudioEngine(p['audio']));d.arm()
            d.link.request('relay',Op.FOGHOLD,b'\x01')
            clock.return_value=250.;d.tick();self.assertTrue(d.link.states['relay'].mask&64)
            d.link.request('relay',Op.FOGSTOP)
            d.tick();self.assertFalse(d.link.states['relay'].mask&64)
            clock.return_value=251.;d.link.request('relay',Op.FOGHOLD,b'\x01')
            d.tick();self.assertTrue(d.link.states['relay'].mask&64)
            d.off();d.tick();self.assertFalse(d.link.states['relay'].mask&64)
    def test_drop_sync_uses_beat_time(self):
        p=copy.deepcopy(DEFAULT)
        s=Show();s.select('Automatico',10.)
        f=Frame(at=10.01,energy=.7,last_drop=10.,last_beat=10.01,bpm=120,bands=(.8,.4,.7))
        self.assertEqual(s.render(10.01,p,f,340),63)
        self.assertTrue(s.flash_active)
        self.assertEqual(s.render(10.35,p,replace(f,at=10.35),340),0)
        self.assertEqual(s.render(10.52,p,replace(f,at=10.52,last_beat=10.52),340),63)
    def test_v4_handshake_with_v3_compatibility(self):
        for role,marker in (('relay',b'NEXUS/FW/cucina/v5'),('audio',b'NEXUS/FW/mobile/v6')):
            self.assertEqual(firmware_markers(role)[0],marker)
            self.assertIn(marker[:-1]+b'4',firmware_markers(role))
            self.assertIn(marker[:-1]+b'3',firmware_markers(role))
