import copy
import dataclasses
import tempfile
import time
import unittest
from pathlib import Path
import numpy as np
from nexus.audio import Analyzer,demo_block,Frame,AudioEngine
from nexus.config import DEFAULT,validate,write_json
from nexus.effects import Show,EFFECTS,pattern,physical,logical
from nexus.protocol import Op,encode,decode,derive
from nexus.desk import Desk


class Core(unittest.TestCase):
    def test_audio_tempo_volume_drop(self):
        for gain in (1,.02):
            analyzer=Analyzer(16000);drops=[]
            for n in range(2300):
                f=analyzer.process(demo_block(n*128,128)*gain,n*.008,DEFAULT["audio"])
                if n==1250:self.assertAlmostEqual(f.bpm,120,delta=2)
                if f.drops>len(drops):drops.append(f.last_drop)
            self.assertTrue(any(15.9<t<16.2 for t in drops))
    def test_silence(self):
        a=Analyzer(48000)
        for i in range(200):f=a.process(np.zeros(384),i*.008,DEFAULT["audio"])
        self.assertEqual((f.beats,f.bpm,f.drops),(0,0,0))
    def test_profile(self):
        p=copy.deepcopy(DEFAULT);p["patch"]=[3,4,0,5,1,2];p["shows"]["Prova"]=[[100,63],[230,0]]
        self.assertEqual(validate(p),p)
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/"profilo.json";write_json(file,p);write_json(file,p)
            self.assertTrue(file.is_file());self.assertEqual(len(list(Path(tmp).iterdir())),1)
        p["patch"]=[1]*6
        with self.assertRaises(ValueError):validate(p)
    def test_masks_and_keys(self):
        p=copy.deepcopy(DEFAULT);patch=[2,4,5,1,0,3]
        for m in range(64):self.assertEqual(logical(physical(m,patch),patch),m)
        s=Show();s.held={1,4};self.assertEqual(s.render(1,p,Frame(),100),3)
        s.held.remove(1);self.assertEqual(s.render(2,p,Frame(),100),1)
        for effect in EFFECTS:
            masks=[pattern(effect,i) for i in range(36)]
            self.assertTrue(all(0<=m<=63 for m in masks));self.assertGreater(len(set(masks)),1)
    def test_timeline(self):
        s=Show();p=copy.deepcopy(DEFAULT);p["loop"]=False;s.select("Timeline",10);s.steps=[[200,3],[300,32]]
        self.assertEqual([s.render(t,p,Frame(),100) for t in (10,10.22,10.51)],[3,32,0])
        self.assertEqual(s.mode,"Manuale")
    def test_sim_fog(self):
        p=copy.deepcopy(DEFAULT);d=Desk(p,{},AudioEngine(p["audio"]));d.arm()
        d.link.cool_to=0;d.fog(1500);self.assertFalse(d.link.states["relay"].mask&64)
        d.fog(1500,True);self.assertTrue(d.link.states["relay"].mask&64)
        until=d.link.fog_to;d.fog(600);self.assertEqual(d.link.fog_to,until)
        d.link.tick(until+.001);self.assertFalse(d.link.states["relay"].mask&64)
        self.assertGreater(d.link.states["relay"].remaining,0);d.off()
        self.assertFalse(any(s.armed or s.mask for s in d.link.states.values()))
    def test_wire(self):
        key=derive("11"*32,"udp");pkt=encode(key,"relay",Op.SET,111,222,42,b"\xbf")
        self.assertEqual(decode(key,pkt,"relay"),(Op.SET,111,222,42,b"\xbf"))
        self.assertIsNone(decode(key,pkt,"audio"));self.assertIsNone(decode(key,pkt[:-1],"relay"))
        self.assertIsNone(decode(key,pkt[:-1]+bytes([pkt[-1]^1]),"relay"))
