import copy,time,unittest
from unittest.mock import patch
from nexus.config import DEFAULT,validate
from nexus.effects import Show
from nexus.audio import Frame,AudioEngine
from nexus.desk import Desk
from dataclasses import replace
class V23(unittest.TestCase):
    def test_old_profile_migration(self):
        p=copy.deepcopy(DEFAULT);p['revision']=21;p['names'][:6]=['Rosso','Ambra','Verde','Ciano','Blu','Viola'];p['scenes']={'a':{'mask':3,'extra':False,'group':True}}
        v=validate(p);self.assertEqual(v['names'][:6],['Viola','Rosso','Verde','Viola','Rosso','Blu']);self.assertEqual(v['scenes'],p['scenes'])
    def test_strobe_sync_and_release(self):
        p=copy.deepcopy(DEFAULT);p['strobe_step']=200;p['effect']='Strobo controllato'
        with patch('nexus.desk.time.monotonic') as clock:
            clock.return_value=10.;d=Desk(p,{},AudioEngine(p['audio']));d.arm()
            d.link.states={r:replace(s,gap=200) for r,s in d.link.states.items()}
            d.show.select('Effetto',10.);d.tick()
            self.assertEqual(d.link.key_mask&63,63);self.assertEqual(d.link.mobile_key_mask,1)
            clock.return_value=10.21;d.tick()
            self.assertEqual(d.link.key_mask&63,0);self.assertEqual(d.link.mobile_key_mask,0)
            d.show.select('Manuale',10.21);d.show.held={4};d.tick();self.assertEqual(d.link.key_mask&63,1)
            clock.return_value=10.32;d.tick();self.assertEqual(d.link.states['relay'].mask&1,1)
            d.show.held.clear();d.tick();self.assertEqual(d.link.key_mask&63,0);self.assertEqual(d.link.states['relay'].mask&1,0)
    def test_drop_limits(self):
        p=copy.deepcopy(DEFAULT);s=Show();s.select('Musica',10);f=Frame(at=10,last_drop=10)
        self.assertEqual(s.render(10,p,f,200),63);self.assertTrue(s.flash_active)
        f=replace(f,at=10.26);self.assertEqual(s.render(10.26,p,f,200),0)
        f=replace(f,at=12);s.render(12,p,f,200);self.assertFalse(s.flash_active)
