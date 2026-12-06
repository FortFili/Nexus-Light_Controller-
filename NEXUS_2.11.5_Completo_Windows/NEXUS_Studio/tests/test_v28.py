import copy
import unittest
from dataclasses import replace
from unittest.mock import patch
from nexus.config import DEFAULT,validate
from nexus.effects import Show
from nexus.audio import AudioEngine,Frame
from nexus.desk import Desk
from nexus.protocol import Op, firmware_markers

class V28(unittest.TestCase):
    def make_desk(self, **kwargs):
        p=copy.deepcopy(DEFAULT); p.update(kwargs)
        d=Desk(p,{},AudioEngine(p['audio']));d.arm()
        return d
    def test_profile_backward_compat_and_controls(self):
        old=copy.deepcopy(DEFAULT)
        for k in ('all_extra','all_group','fog_music','mobile_pulse_ms','drop_pulse_ms'):old.pop(k)
        v=validate(old)
        self.assertTrue(v['all_extra']);self.assertTrue(v['all_group'])
        self.assertFalse(v['fog_music'])
        self.assertEqual(validate(dict(v,mobile_pulse_ms=33))['mobile_pulse_ms'],70)
    def test_a_press_release_both_devices_and_extra(self):
        with patch('nexus.desk.time.monotonic') as clock:
            clock.return_value=100
            d=self.make_desk()
            d.show.press_key(11,d.p);d.tick()
            self.assertEqual(d.link.key_mask,191)
            self.assertEqual(d.link.mobile_key_mask,1)
            clock.return_value=100.11;d.tick()
            self.assertEqual(d.link.states['relay'].mask & 191,191)
            self.assertEqual(d.link.states['audio'].mask&1,1)
            d.show.release_key(11,d.p);d.tick()
            self.assertEqual(d.link.key_mask,0)
            self.assertEqual(d.link.mobile_key_mask,0)
            self.assertEqual(d.link.states['relay'].mask&191,0)
            self.assertEqual(d.link.states['audio'].mask&1,0)
    def test_all_selection_is_respected(self):
        d=self.make_desk(all_extra=False,all_group=False)
        d.show.press_key(11,d.p);d.tick()
        self.assertEqual(d.link.key_mask,63)
        self.assertEqual(d.link.mobile_key_mask,0)
        d.show.release_key(11,d.p);d.tick()
        self.assertEqual(d.link.key_mask,0)
    def test_m_direct_packet_not_set_queue(self):
        d=self.make_desk()
        d.show.press_key(10,d.p);d.tick()
        self.assertEqual(d.link.mobile_key_mask,1)
        self.assertEqual(d.link.masks['audio'],0)
        d.show.release_key(10,d.p);d.tick()
        self.assertEqual(d.link.mobile_key_mask,0)
    def test_mobile_auto_is_short_and_opt_out(self):
        with patch('nexus.desk.time.monotonic') as clock:
            clock.return_value=20
            d=self.make_desk(drop_flash=False)
            d.show.select('Automatico',20)
            f=Frame(at=20,rms=.1,energy=.55,bpm=120,last_beat=20,bands=(.7,.6,.4))
            d.audio.frame=f;d.tick()
            self.assertEqual(d.link.mobile_key_mask,1)
            clock.return_value=20.18
            d.audio.frame=replace(f,at=20.18)
            d.tick();self.assertEqual(d.link.mobile_key_mask,0)
            d.p['group_music']=False
            clock.return_value=20.5
            d.audio.frame=replace(f,at=20.5,last_beat=20.5)
            d.tick();self.assertEqual(d.link.mobile_key_mask,0)
    def test_silence_and_pre_drop_are_dark(self):
        p=copy.deepcopy(DEFAULT);s=Show();s.select('Automatico',10)
        f=Frame(at=10,rms=.1,energy=.25,bpm=100,last_beat=10,suspense=True)
        self.assertEqual(s.render(10,p,f,100),0)
        self.assertEqual(s.auto_section,'Preparazione al drop')
        self.assertEqual(s.render(11,p,replace(f,at=11,quiet=True,suspense=False),100),0)
        self.assertEqual(s.auto_section,'Pausa musicale')
    def test_drop_pulse_changes_in_time(self):
        p=copy.deepcopy(DEFAULT)
        p['drop_pulse_ms']=100
        s=Show();s.select('Automatico',100)
        f=Frame(at=100,rms=.1,energy=.9,bpm=120,last_beat=100,last_drop=100)
        self.assertEqual(s.render(100,p,f,100),63)
        self.assertEqual(s.render(100.14,p,replace(f,at=100.14),100),0)
        self.assertEqual(s.render(100.26,p,replace(f,at=100.26),100),63)
    def test_fog_on_drop_is_opt_in_and_respects_pause(self):
        with patch('nexus.desk.time.monotonic') as clock:
            clock.return_value=10.
            d=self.make_desk(fog_music=True,fog_remote_confirmed=True,fog_ms=700,interval=5)
            d.show.select('Automatico',10)
            # Demo can persist CONFIG immediately; music fog waits for state confirmation.
            d.audio.frame=Frame(at=10,rms=.1,energy=.5,last_drop=10,last_beat=10,bpm=110)
            d.tick();self.assertFalse(d.link.states['relay'].mask&64)
            clock.return_value=10.05;d.audio.frame=replace(d.audio.frame,at=10.05);d.tick()
            self.assertEqual(d.link.states['relay'].fogmax,1200)
            # New drop triggers only if device is ready.
            clock.return_value=20.;d.audio.frame=replace(d.audio.frame,at=20,last_drop=20,last_beat=20);d.tick()
            self.assertTrue(d.link.states['relay'].mask&64)
            clock.return_value=20.8;d.tick()
            self.assertFalse(d.link.states['relay'].mask&64)
            clock.return_value=21;d.audio.frame=replace(d.audio.frame,at=21,last_drop=21,last_beat=21);d.tick()
            self.assertFalse(d.link.states['relay'].mask&64)
    def test_fog_music_off_by_default(self):
        self.assertFalse(DEFAULT['fog_music'])
    def test_protocol_markers_new_and_old(self):
        self.assertIn(b'NEXUS/FW/cucina/v4',firmware_markers('relay'))
        self.assertIn(b'NEXUS/FW/mobile/v4',firmware_markers('audio'))
        self.assertIn(b'NEXUS/FW/cucina/v3',firmware_markers('relay'))
