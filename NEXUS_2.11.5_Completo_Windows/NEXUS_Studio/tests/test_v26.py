import copy, unittest
from dataclasses import replace
from unittest.mock import patch
import numpy as np
from nexus.audio import Analyzer,Frame,AudioEngine
from nexus.config import DEFAULT
from nexus.effects import Show
from nexus.desk import Desk

class V26(unittest.TestCase):
    def test_midrange_accents(self):
        rate=16000;t=np.arange(rate*6)/rate;x=np.zeros(len(t))
        starts=(.5,1.3,2.1,2.9,3.7,4.5,5.3)
        for start in starts:
            u=t-start;v=np.maximum(u,0);env=np.where((u>=0)&(u<.22),(1-np.exp(-v*90))*np.exp(-v*9),0.)
            x+=env*(.17*np.sin(2*np.pi*550*t)+.09*np.sin(2*np.pi*1350*t)+.06*np.sin(2*np.pi*2350*t))
        a=Analyzer(rate);hits=[]
        for i in range(0,len(t),128):
            f=a.process(x[i:i+128],i/rate,DEFAULT['audio'])
            if f.accents>len(hits):hits.append(f.last_accent)
        self.assertGreaterEqual(sum(any(abs(h-start)<.10 for h in hits) for start in starts),6)
        self.assertLessEqual(len(hits),len(starts)+1)
    def test_auto_on_beat_with_one_second_rearm(self):
        p=copy.deepcopy(DEFAULT);p['drop_flash']=False;p['group_fx']=False;p['extra_fx']=False
        with patch('nexus.desk.time.monotonic') as clock:
            clock.return_value=10.;a=AudioEngine(p['audio']);d=Desk(p,{},a);d.arm();d.show.select('Automatico',10.)
            beat=10.1;lit=0
            for i in range(520):
                now=10.1+i*.01;clock.return_value=now
                is_beat=i%50==0
                if is_beat:beat=now
                a.frame=Frame(at=now,rms=.1,energy=.55,bpm=120,last_beat=beat,bands=(.8,.5,.4))
                d.tick()
                if is_beat:lit+=bool(d.link.states['relay'].mask&63)
            self.assertGreaterEqual(lit,10)
    def test_vocal_event_without_kick(self):
        p=copy.deepcopy(DEFAULT);p['drop_flash']=False;s=Show();s.select('Automatico',10)
        f=Frame(at=10.5,rms=.1,energy=.3,last_accent=10.5,vocal=.8)
        self.assertNotEqual(s.render(10.5,p,f,1000),0)
        self.assertEqual(s.auto_section,'Voce')
        self.assertEqual(s.render(10.8,p,replace(f,at=10.8),1000),0)
    def test_strobe_real_phases(self):
        p=copy.deepcopy(DEFAULT);p.update(effect='Strobo controllato',strobe_step=350);s=Show();s.select('Effetto',10)
        for t,expected in [(10,63),(10.34,63),(10.36,0),(11.37,0),(11.39,63),(11.75,0)]:
            self.assertEqual(s.render(t,p,Frame(),1000),expected)
    def test_fog_conflicting_period_does_not_run(self):
        p=copy.deepcopy(DEFAULT);p.update(fog_rule='Intervallo',interval=5,fog_ms=700)
        d=Desk(p,{},AudioEngine(p['audio']));d.arm();d.link.cool_to=0;d.enable_rules(True);d.tick()
        self.assertFalse(d.rules);self.assertFalse(d.link.states['relay'].mask&64)
