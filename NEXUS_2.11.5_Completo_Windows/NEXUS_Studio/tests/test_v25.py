import copy,time,unittest
from dataclasses import replace
from unittest.mock import patch
from nexus.config import DEFAULT,validate
from nexus.effects import Show
from nexus.audio import Frame,AudioEngine
from nexus.desk import Desk
from nexus.protocol import Op

class V25(unittest.TestCase):
    def test_auto_follows_actual_onsets(self):
        p=copy.deepcopy(DEFAULT);p['drop_flash']=False;s=Show();s.select('Automatico',10)
        f=Frame(at=10.1,energy=.45,bpm=120,last_beat=10.1,bands=(.8,.4,.3))
        m=s.render(10.1,p,f,200);self.assertNotEqual(m,0)
        self.assertEqual(s.render(10.35,p,replace(f,at=10.35),200),m)
        self.assertNotEqual(s.render(10.6,p,replace(f,at=10.6,last_beat=10.6),200),m)
        self.assertEqual(s.render(11.0,p,replace(f,at=11.,energy=0),200),0)
        self.assertEqual(s.render(12.,p,f,200),0)
    def test_strobe_exclusions_all_modes(self):
        p=copy.deepcopy(DEFAULT);p.update(group_fx=False,extra_fx=False,effect='Strobo controllato')
        d=Desk(p,{},AudioEngine(p['audio']));d.arm();d.show.select('Effetto',time.monotonic());d.tick()
        self.assertEqual(d.link.key_mask,63);self.assertEqual(d.link.mobile_key_mask,0)
        p.update(group_fx=True,extra_fx=True);d.tick();self.assertEqual(d.link.key_mask,191);self.assertEqual(d.link.mobile_key_mask,1)
    def test_timing_profile(self):
        p=copy.deepcopy(DEFAULT);p.update(speed=12345,strobe_step=4200)
        self.assertEqual(validate(p)['speed'],12345);self.assertEqual(validate(p)['strobe_step'],4200)
    def test_fog_cycle_5s_after_real_stop(self):
        p=copy.deepcopy(DEFAULT);p.update(fog_rule='Intervallo',fog_ms=500,interval=5)
        with patch('nexus.desk.time.monotonic') as clock:
            clock.return_value=100.;d=Desk(p,{},AudioEngine(p['audio']));d.arm()
            d.link.states['relay']=replace(d.link.states['relay'],pause=5000,remaining=0)
            d.link.cool_to=0;d.enable_rules(True);d.tick();self.assertTrue(d.link.states['relay'].mask&64)
            clock.return_value=100.1;d.tick()
            clock.return_value=100.5;d.tick();self.assertFalse(d.link.states['relay'].mask&64)
            clock.return_value=100.51;d.tick();self.assertAlmostEqual(d.next_fog,105.5)
            clock.return_value=105.49;d.tick();self.assertFalse(d.link.states['relay'].mask&64)
            clock.return_value=105.50;d.tick();self.assertTrue(d.link.states['relay'].mask&64)
