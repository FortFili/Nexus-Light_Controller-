"""NEXUS 2.9: 2nd mobile pin, isolated global controls, music fog and DSP."""
import copy
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
import unittest
from nexus.config import DEFAULT,validate
from nexus.audio import Analyzer,AudioEngine,Frame,demo_block
from nexus.desk import Desk,fog_pulse_for_music
from nexus.effects import Show
from nexus.protocol import firmware_markers,Op
from nexus.network import Link

ROOT=Path(__file__).resolve().parents[1]

class V29(unittest.TestCase):
    def make_desk(self,**kw):
        p=copy.deepcopy(DEFAULT);p.update(kw)
        d=Desk(p,{},AudioEngine(p['audio']));d.arm()
        return d
    def test_mobile_extra_profile_migration(self):
        old=copy.deepcopy(DEFAULT);old['names']=old['names'][:8]
        old.pop('all_mobile_extra');old.pop('mobile_extra_fx');old.pop('highlight_flash')
        updated=validate(old)
        self.assertEqual(len(updated['names']),9)
        self.assertEqual(updated['names'][8],'Uscita mobile')
        self.assertFalse(updated['mobile_extra_fx']);self.assertFalse(updated['all_mobile_extra'])
        self.assertTrue(updated['all_extra']);self.assertTrue(updated['all_group'])
    def test_mobile_gpio_and_firmware_marker(self):
        sketch=(ROOT/'firmware/esp_mobile/esp_mobile.ino').read_text()
        self.assertIn('OUTPUT_PINS[] = {23, 22}',sketch)
        self.assertIn('MIC_BCK = 26, MIC_WS = 25, MIC_DATA = 33',sketch)
        self.assertIn('bank.allowed=NX_ROLE==1 ? 0xbf : uint8_t(0x02', (ROOT/'firmware/common/node.hpp').read_text())
        self.assertEqual(firmware_markers('audio')[0],b'NEXUS/FW/mobile/v6')
        self.assertIn(b'NEXUS/FW/mobile/v4',firmware_markers('audio'))
    def test_mobile_extra_manual_direct_independent(self):
        d=self.make_desk()
        d.show.mobile_extra=True;d.tick()
        self.assertEqual(d.link.masks['audio']&3,2)
        d.show.group=True;d.tick()
        self.assertEqual(d.link.masks['audio']&3,3)
        d.show.group=False;d.tick()
        self.assertEqual(d.link.masks['audio']&3,2)
        d.show.mobile_extra=False;d.tick()
        self.assertEqual(d.link.masks['audio'],0)
    def test_key_a_inclusion_3_optional(self):
        with patch('nexus.desk.time.monotonic') as clock:
            clock.return_value=100
            d=self.make_desk(all_extra=True,all_group=True,all_mobile_extra=True)
            d.show.press_key(11,d.p);d.tick()
            self.assertEqual(d.link.key_mask,0xbf)
            self.assertEqual(d.link.mobile_key_mask,3)
            clock.return_value=100.13;d.tick()
            self.assertEqual(d.link.states['audio'].mask&3,3)
            d.show.release_key(11,d.p);d.tick()
            self.assertEqual(d.link.mobile_key_mask,0)
            self.assertEqual(d.link.states['audio'].mask&3,0)
    def test_key_a_respects_exclusions(self):
        d=self.make_desk(all_extra=False,all_group=True,all_mobile_extra=False)
        d.show.press_key(11,d.p);d.tick()
        self.assertEqual(d.link.key_mask,63)
        self.assertEqual(d.link.mobile_key_mask,1)
    def test_mobile_extra_excluded_from_effect_by_default(self):
        d=self.make_desk(effect='Strobo controllato',mobile_extra_fx=False)
        d.show.select('Effetto',50);d.tick()
        self.assertEqual(d.link.mobile_key_mask&2,0)
        d.p['mobile_extra_fx']=True
        d.tick()
        self.assertEqual(d.link.mobile_key_mask&2,2)
    def test_scene_capture_and_timeline_9th_track(self):
        d=self.make_desk()
        d.show.base=1;d.show.extra=True;d.show.group=True;d.show.mobile_extra=True
        d.tick();scene=d.capture()
        self.assertEqual(scene,{'mask':1,'extra':True,'group':True,'mobile_extra':True})
        p=validate(dict(d.p,scenes={'Test':scene},shows={'Show':[[100,256],[100,0]]}))
        d.p=p;d.scene('Test')
        self.assertTrue(d.show.mobile_extra)
        s=Show();s.select('Timeline',100);s.steps=p['shows']['Show']
        self.assertEqual(s.render(100.01,p,Frame(),340),256)
        self.assertEqual(s.render(100.11,p,Frame(),340),0)
    def test_fog_pulses_derived_from_music_not_user_timer(self):
        f=Frame(intensity=.8,drop_strength=.9)
        self.assertGreater(fog_pulse_for_music(f,True),fog_pulse_for_music(f,False))
        self.assertTrue(200<=fog_pulse_for_music(f,True)<=1200)
        with patch('nexus.desk.time.monotonic') as clock:
            clock.return_value=10.
            d=self.make_desk(fog_music=True,fog_remote_confirmed=True,fog_ms=4700,interval=99)
            d.show.select('Automatico',10.)
            d.audio.frame=Frame(at=10,rms=.1,energy=.7,last_drop=10,last_beat=10,drop_strength=.9)
            d.tick();self.assertFalse(d.link.states['relay'].mask&64)
            clock.return_value=10.05;d.audio.frame=replace(d.audio.frame,at=10.05);d.tick()
            self.assertEqual((d.link.states['relay'].fogmax,d.link.states['relay'].pause),(1200,5000))
            clock.return_value=20.
            d.audio.frame=replace(d.audio.frame,at=20.,last_drop=20,last_beat=20,drop_strength=.8)
            d.tick()
            self.assertTrue(d.link.states['relay'].mask&64)
            self.assertLess(d.link.fog_to-20,1.3)
    def test_highlight_triggers_fog_not_cyclic_timer(self):
        with patch('nexus.desk.time.monotonic') as clock:
            clock.return_value=10
            d=self.make_desk(fog_music=True,fog_remote_confirmed=True,fog_ms=5000,interval=70)
            d.show.select('Automatico',10)
            d.audio.frame=Frame(at=10,energy=.7,intensity=.9,last_beat=10.)
            d.tick()
            clock.return_value=20.
            d.audio.frame=replace(d.audio.frame,at=20.,last_highlight=20.,last_beat=20)
            d.tick()
            self.assertTrue(d.link.states['relay'].mask&64)
            d.link.request('relay',Op.FOGSTOP)
            clock.return_value=20.1;d.tick()
            self.assertFalse(d.link.states['relay'].mask&64)
    def test_synthetic_song_no_false_drops_between_regular_kicks(self):
        a=Analyzer(16000);drops=[]
        for n in range(2200):
            f=a.process(demo_block(n*128,128),n*.008,DEFAULT['audio'])
            if f.drops>len(drops):drops.append(f.last_drop)
        self.assertTrue(any(15.8<t<16.2 for t in drops))
        self.assertFalse(any(t<11 for t in drops))
    def test_mobile_fast_channel_keeps_both_bits(self):
        keys={r:{'key':'11'*32} for r in ('relay','audio')}
        link=Link(keys,{'relay':'','audio':''},lambda *args:None)
        link.publish_mobile_keys(3)
        self.assertEqual(link.mobile_key_mask,3)
        link.publish_mobile_keys(255)
        self.assertEqual(link.mobile_key_mask,3)
    def test_dashboard_new_status_widgets_present(self):
        ui=(ROOT/'nexus/pages.py').read_text()
        self.assertIn('w.fog_status',ui)
        self.assertIn('w.mobile_extra_status',ui)
        self.assertIn('w.stage.fog_clicked',ui)

class InclusionSafety(unittest.TestCase):
    def test_excluded_extra_remains_independent_when_a_released(self):
        p=copy.deepcopy(DEFAULT);p.update(all_mobile_extra=False,all_extra=False,all_group=False)
        d=Desk(p,{},AudioEngine(p['audio']));d.arm()
        d.show.extra=True;d.show.group=True;d.show.mobile_extra=True
        d.show.press_key(11,p);d.tick()
        self.assertTrue(d.show.extra)
        self.assertTrue(d.show.group)
        self.assertTrue(d.show.mobile_extra)
        d.show.release_key(11,p);d.tick()
        self.assertTrue(d.show.extra)
        self.assertTrue(d.show.group)
        self.assertTrue(d.show.mobile_extra)
        self.assertEqual(d.link.masks['relay']&128,128)
        self.assertEqual(d.link.masks['audio']&3,3)
