import copy,time,unittest
from dataclasses import replace
from nexus.config import DEFAULT
from nexus.effects import Show
from nexus.audio import Frame,AudioEngine
from nexus.desk import Desk
from nexus.protocol import Op

class V24(unittest.TestCase):
    def test_key_owns_previously_on_channel(self):
        p=copy.deepcopy(DEFAULT);s=Show();s.base=63
        s.press_key(1,p);s.press_key(4,p)
        self.assertEqual(s.render(0,p,Frame(),1000),63)
        s.release_key(1,p);self.assertEqual(s.render(.02,p,Frame(),1000),61)
        s.release_key(4,p);self.assertEqual(s.render(.03,p,Frame(),1000),60)
    def test_momentary_off_does_not_wait_gap(self):
        p=copy.deepcopy(DEFAULT);d=Desk(p,{},AudioEngine(p['audio']));d.arm()
        d.show.press_key(4,p);d.tick();self.assertEqual(d.link.states['relay'].mask,1)
        d.show.release_key(4,p);d.tick();self.assertEqual(d.link.masks['relay'],0);self.assertEqual(d.link.states['relay'].mask,0)
        d.show.press_key(10,p);d.tick();self.assertEqual(d.link.states['audio'].mask,1)
        d.show.release_key(10,p);d.tick();self.assertEqual(d.link.states['audio'].mask,0)
    def test_manual_fog_stops_and_keeps_protection(self):
        p=copy.deepcopy(DEFAULT);d=Desk(p,{},AudioEngine(p['audio']));d.arm();d.link.cool_to=0
        d.continuous=True;d.link.request('relay',Op.FOGHOLD,b'\x01');d.tick();self.assertTrue(d.link.states['relay'].mask&64)
        d.continuous=False;d.enable_rules(False);d.link.request('relay',Op.FOGSTOP);d.tick()
        self.assertFalse(d.link.states['relay'].mask&64);self.assertFalse(d.rules)
        self.assertGreater(d.link.states['relay'].remaining,0)
