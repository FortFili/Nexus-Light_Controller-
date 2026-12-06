from __future__ import annotations
from collections import deque
from dataclasses import dataclass
import math
import queue
import sys
import threading
import time
import numpy as np


@dataclass(frozen=True)
class Frame:
    at: float=0
    rms: float=0
    energy: float=0
    bands: tuple=(0.,0.,0.)
    active: tuple=(False,False,False)
    wave: tuple=()
    spectrum: tuple=()
    history: tuple=()
    flux: float=0
    threshold: float=0
    bpm: float=0
    beats: int=0
    last_beat: float=-1e9
    drops: int=0
    last_drop: float=-1e9
    building: bool=False
    six: tuple=(0.,)*6
    vocal: float=0.
    last_accent: float=-1e9
    accents: int=0
    quiet: bool=False
    suspense: bool=False
    intensity: float=0.
    last_highlight: float=-1e9
    highlights: int=0
    drop_strength: float=0.
    music_style: str="In ascolto"


class Analyzer:
    def __init__(self,rate):
        self.rate=rate
        self.n=2**round(math.log2(rate*.028))
        self.buffer=np.zeros(self.n,np.float32); self.window=np.hanning(self.n).astype(np.float32)
        f=np.fft.rfftfreq(self.n,1/rate)
        self.slices=[(f>=lo)&(f<hi) for lo,hi in ((35,240),(240,2300),(2300,min(16001,rate/2+1)))]
        self.legacy_bins=[(f>=lo)&(f<hi) for lo,hi in ((20,150),(150,400),(400,900),(900,2500),(2500,7000),(7000,16000))]
        self.indices=np.unique(np.clip(np.round(np.geomspace(1,len(f)-1,48)),0,len(f)-1).astype(int))
        self.prev=np.zeros_like(f); self.flux_hist=deque(maxlen=80); self.trace=deque(maxlen=96)
        self.ioi=deque(maxlen=12); self.bands=np.zeros(3); self.refs=np.full(3,.002)
        self.peak=.008; self.baseline=.12; self.last=-1e9; self.last_drop=-1e9
        self.count=0; self.drop_count=0; self.bpm=0.; self.age=0; self.build=0.
        self.kick_ref=0.; self.last_body=-1e9; self.prev_rms=0.
        self.bass_ref=.00025;self.last_full_bass=None;self.drop_ready=0.
        # Accent detector for the voice/melodic range, independent of the kick.
        self.vbins=(f>=300)&(f<3300)
        self.vref=.0008;self.vocal=0.;self.v_prev=0.;self.vhist=deque(maxlen=65)
        self.last_accent=-1e9;self.accents=0;self.v_env=0.;self.v_armed=True
        self.quiet_since=None;self.suspense_until=0.;self.last_active=-1e9
        self.lull_since=None;self.was_lull=False;self.previous_energy=0.
        self.last_highlight=-1e9;self.highlights=0;self.drop_strength=0.
    def process(self,samples,now,p):
        samples=np.asarray(samples,dtype=np.float32)
        size=min(self.n,len(samples))
        if not size: return Frame()
        self.buffer[:-size]=self.buffer[size:]
        self.buffer[-size:]=samples[-size:]
        dt=size/self.rate; x=self.buffer-self.buffer.mean()
        mag=np.abs(np.fft.rfft(x*self.window))*(2/self.window.sum())
        rms=float(np.sqrt(np.mean(x*x))); sens=p["sensitivity"]/100
        self.peak=max(rms,self.peak*math.exp(-dt/2.5),.0008)
        gain=min(80.,.52/self.peak)*sens
        energy=min(1.,rms*gain)
        band=np.array([np.linalg.norm(mag[s]) for s in self.slices])
        self.refs=np.maximum(np.maximum(.001,band),self.refs*math.exp(-dt/2.8))
        levels=np.clip(band/self.refs*.78*sens,0,1)
        alpha=1-math.exp(-dt/(.008+.105*p["smooth"]/100))
        self.bands+=alpha*(levels-self.bands)
        if rms<.00012: self.bands*=.6
        active=tuple(bool(v>=p[k]/100 and rms>.00012) for v,k in zip(self.bands,("low","mid","high")))
        positive=np.maximum(0,mag-self.prev)
        flux=float((np.linalg.norm(positive)+.70*np.linalg.norm(positive[self.slices[0]]))/
                   max(.0012,self.peak))
        self.prev=mag
        hist=np.asarray(self.flux_hist)
        if len(hist)>5:
            center=float(np.median(hist)); spread=float(np.median(np.abs(hist-center)))
            base=max(.032,center+2.6*spread,.6*float(hist.mean()))
        else: base=.14
        limit=base*(p["threshold"]/100)/max(.10,sens)
        self.flux_hist.append(flux); self.age+=1
        self.trace.append((min(2.,flux),min(2.,limit)))
        bass_flux=float(np.linalg.norm(positive[self.slices[0]]))/max(.0012,self.peak)
        self.kick_ref=max(bass_flux,self.kick_ref*math.exp(-dt/1.6))
        body=bass_flux>max(.035,self.kick_ref*.18)
        if body and flux>limit and rms>.00012: self.last_body=now
        # Con una cassa regolare gli hi-hat in levare non raddoppiano il BPM.
        attack=rms>self.prev_rms*1.025 and rms-self.prev_rms>max(.000015,self.peak*.0015)
        self.prev_rms=rms
        beat=(self.age>4 and rms>.00012 and flux>limit and (body or (attack and now-self.last_body>1.45))
              and now-self.last>=p["cooldown"]/1000)
        self.baseline+=(1-math.exp(-dt/1.6))*(energy-self.baseline)
        if rms>.00012 and energy>.065:self.last_active=now
        # Do not mistake gaps between kick drums or thin vocal passages for
        # musical silence. Require a sustained near-silent *full-band* signal.
        near_silent=(rms<max(.00012,self.peak*.070) and energy<.085)
        if near_silent:
            if self.quiet_since is None:self.quiet_since=now
        else:self.quiet_since=None
        # Remember a real musical break rather than every gap between kicks.
        # The next strong bass transient can be a drop even if mids also went silent.
        low_ratio=float(band[0]/max(.00025,self.bass_ref))
        low_break=(low_ratio<.38 and self.bass_ref>.001 and self.baseline>.16) or (
            energy<.085 and self.baseline>.24)
        if low_break:
            if self.lull_since is None:self.lull_since=now
        elif self.lull_since is not None and now-self.lull_since<.25:
            self.lull_since=None
        if .09<energy<.47 and self.bands[1]+self.bands[2]>.5:
            self.build=min(2.,self.build+dt)
        else: self.build=max(0.,self.build-dt*.3)
        if beat:
            interval=now-self.last
            if .20<=interval<=1.8:
                self.ioi.append(interval)
                periods=np.asarray([v*2 if v<.30 else v/2 if v>1.3 else v for v in self.ioi])
                prior=60/(self.bpm or 115)
                def votes(v):
                    return np.count_nonzero(np.abs(periods-v)<v*.075)+1.2*math.exp(-abs(math.log(v/prior))/.16)
                best=max(periods,key=votes)
                median=float(np.median(periods[np.abs(periods-best)<best*.075]))
                self.bpm=round(60/median,1) if len(self.ioi)>=2 else 0
            elif interval>2.5: self.ioi.clear(); self.bpm=0
            self.count+=1; self.last=now
        # Un drop richiede prima una frase con basso attenuato e poi un rientro
        # energico. Le normali pause fra due colpi non riarmano il rilevatore.
        self.bass_ref=max(.00025,band[0],self.bass_ref*math.exp(-dt/12))
        full_bass=band[0]>.64*self.bass_ref and rms>.00012
        break_s=max(1.05,1.9*60/(self.bpm or 110))
        if self.last_full_bass is not None and now-self.last_full_bass>break_s and levels[1]+levels[2]>.32:
            self.drop_ready=now+1.5
        if full_bass:
            had_lull=(self.lull_since is not None and
                      now-self.lull_since>max(.90,1.8*60/(self.bpm or 110)))
            if had_lull and (self.build>.12 or self.baseline>.18):
                self.drop_ready=max(self.drop_ready,now+.20)
            strong_return=(energy>.24 and bass_flux>max(.055,self.kick_ref*.25)
                           and (flux>limit*.90 or had_lull))
            classic_return=(self.drop_ready>now and now-self.last<.18 and
                            energy>self.baseline*max(1.10,min(1.6,p["threshold"]/150*1.25)))
            if now-self.last_drop>2.4 and (classic_return or had_lull and strong_return):
                self.drop_count+=1;self.last_drop=now;self.drop_ready=0.;self.build=0
                self.drop_strength=min(1.,.32+.34*min(1.4,energy)+.20*min(1.5,bass_flux/max(.055,limit))
                                        +(.12 if had_lull else 0))
            self.last_full_bass=now
            self.lull_since=None
        self.drop_strength=max(0.,self.drop_strength-dt*.17)
        # Syllable-like attacks: use changes in mid-band energy and spectral
        # shape, rather than treating every high-hat or bass hit as a voice.
        vm=float(np.linalg.norm(mag[self.vbins]))
        self.vref=max(.0008,vm,self.vref*math.exp(-dt/3.5))
        vlevel=min(1.,vm/self.vref)
        self.vocal+=(1-math.exp(-dt/.035))*(vlevel-self.vocal)
        novelty=float(np.linalg.norm(positive[self.vbins]))/max(.0012,self.peak)
        histv=np.asarray(self.vhist)
        vbase=max(.018,float(np.median(histv))+2.8*float(np.median(np.abs(histv-np.median(histv))))) if len(histv)>8 else .045
        self.vhist.append(novelty)
        rise=max(0.,vlevel-self.v_prev)
        self.v_prev=vlevel
        self.v_env+=(1-math.exp(-dt/.20))*(vlevel-self.v_env)
        body_share=vm/max(.0008,float(np.linalg.norm(mag)))
        if vlevel<.34 or novelty<vbase*.65:self.v_armed=True
        if (self.age>6 and rms>.00012 and body_share>.38 and vlevel>.27 and
                self.v_armed and novelty>vbase/max(.6,min(1.8,sens)) and
                (rise>.035 or vlevel>self.v_env+.12) and
                now-self.last_accent>=.32):
            self.last_accent=now;self.accents+=1;self.v_armed=False
        if rms<.00012:self.vocal*=.75
        if now-self.last>3: self.bpm=0
        peaks=np.maximum.reduceat(mag[1:],self.indices-1)
        spectrum=np.clip((20*np.log10(np.maximum(1e-7,peaks*gain))+57)/57,0,1)
        wave=np.clip(x[np.linspace(0,self.n-1,96).astype(int)]*gain*1.6,-1,1)
        six=np.array([np.sqrt(np.mean(mag[s]**2)) if s.any() else 0. for s in self.legacy_bins]);six/=max(1e-8,six.max())
        quiet=bool(self.quiet_since is not None and now-self.quiet_since>.54)
        # A bass reduction alone is NOT evidence of a drop preparation: voice
        # passages often have little bass but must continue lighting the stage.
        suspense=bool(self.drop_ready>now and now-self.last_drop>.60 and not quiet and
                      .075<energy<.44 and self.build>.62 and
                      band[0]<self.bass_ref*.48 and
                      (self.bands[1]+self.bands[2])>.44)
        intensity=min(1.,.43*energy+.26*float(levels[0])+.31*min(1.,flux/max(.065,limit)))
        # A highlight is a strong accent, not merely an isolated hi-hat. It is
        # separate from drops, so fog and section transitions can react to both.
        # Salient bass-backed beats can trigger a section accent without
        # requiring a dramatic drop; distinguish them from pure high-hat hits.
        stronger_than_background=(energy>=max(.18,self.baseline*.91) and
                                   flux>limit*1.04 and float(levels[0])>.43)
        highlight=bool(beat and intensity>.55 and stronger_than_background and
                       now-self.last_highlight>2.0 and now-self.last_drop>.50)
        if highlight:self.last_highlight=now;self.highlights+=1
        if 0<=now-self.last_drop<1.6:style="Drop"
        elif quiet:style="Silenzio"
        elif suspense:style="Attesa"
        elif self.build>.7:style="Crescita"
        elif self.vocal>.64 and self.bands[0]<.66:style="Voce / melodia"
        elif self.bpm>=128 and self.bands[0]>.50:style="Ritmo veloce"
        elif self.bands[0]>.62:style="Bassi forti"
        elif energy<.28:style="Parte calma"
        else:style="Ritmo"
        self.previous_energy=energy
        return Frame(now,rms,energy,tuple(self.bands),active,tuple(wave),tuple(spectrum),tuple(self.trace),
                     flux,limit,self.bpm,self.count,self.last,self.drop_count,self.last_drop,
                     self.drop_ready>now or self.build>.65,tuple(six),self.vocal,self.last_accent,self.accents,
                     quiet,suspense,intensity,self.last_highlight,self.highlights,self.drop_strength,style)


def devices():
    items=[]
    if sys.platform=="win32":
        import pyaudiowpatch as pa
        api=pa.PyAudio()
        try:
            for i in range(api.get_device_count()):
                d=api.get_device_info_by_index(i)
                if int(d["maxInputChannels"])<1: continue
                host=api.get_host_api_info_by_index(d["hostApi"])["name"]
                kind="Loopback" if d.get("isLoopbackDevice") else "Ingresso"
                name=f"{kind} · {d['name']} ({host})"
                items.append((name,i,int(d["defaultSampleRate"]),int(d["maxInputChannels"])))
        finally: api.terminate()
    else:
        import sounddevice as sd
        for i,d in enumerate(sd.query_devices()):
            if d["max_input_channels"]:
                host=sd.query_hostapis(d["hostapi"])["name"]
                items.append((f"Ingresso · {d['name']} ({host})",i,int(d["default_samplerate"]),d["max_input_channels"]))
    return items


class InputStream:
    def __init__(self,item,sink):
        _,idx,self.rate,maxch=item
        self.channels=maxch if sys.platform=="win32" and item[0].startswith("Loopback") else min(2,maxch)
        chunk=max(64,round(self.rate*.008)); self.api=None
        if sys.platform=="win32":
            import pyaudiowpatch as pa
            self.api=pa.PyAudio()
            def callback(data,frames,clock,status):
                sink(data,self.channels,self.rate,bool(status)); return None,pa.paContinue
            try:
                self.stream=self.api.open(format=pa.paFloat32,channels=self.channels,rate=self.rate,
                    input=True,input_device_index=idx,frames_per_buffer=chunk,stream_callback=callback)
            except Exception:
                self.api.terminate(); raise
        else:
            import sounddevice as sd
            def callback(data,frames,clock,status):
                sink(bytes(data),self.channels,self.rate,bool(status))
            self.stream=sd.RawInputStream(device=idx,channels=self.channels,samplerate=self.rate,
                                          blocksize=chunk,dtype="float32",latency="low",callback=callback)
            self.stream.start()
    def close(self):
        try:
            if self.api: self.stream.stop_stream()
            else: self.stream.stop()
        finally:
            self.stream.close()
            if self.api: self.api.terminate()


def demo_block(start,size,rate=16000):
    t=(start+np.arange(size))/rate; pos=t%.5
    kick=np.sin(2*np.pi*(52*pos+1.6*(1-np.exp(-pos*34))))*np.exp(-pos*19)
    hi=np.sin(2*np.pi*3450*t)*np.exp(-(t%.25)*70)
    mid=np.sin(2*np.pi*320*t)*np.exp(-((t+.25)%1)*13)
    phase=t%16; build=np.clip((phase-12)/4,0,1)
    bass_level=np.where(phase>=12,.08,.72)
    return (.76*(kick*bass_level+mid*(.17+.24*build)+hi*(.12+.18*build))).astype(np.float32)


def downmix_pcm(raw: bytes, channels: int) -> np.ndarray:
    """Downmix WASAPI/PC input without canceling out-of-phase stereo bass.

    Normally use the arithmetic mean. When two channels nearly cancel, select
    the stronger channel instead of feeding near-silence to the beat detector.
    """
    channels=max(1,int(channels))
    frames=np.frombuffer(raw, dtype="<f4")
    frames=frames[:(len(frames)//channels)*channels]
    if channels==1:return frames
    stereo=frames.reshape(-1,channels)
    mono=stereo.mean(axis=1)
    power=np.mean(stereo*stereo,axis=0)
    if len(mono) and float(np.mean(mono*mono))<.20*float(power.max()):
        return stereo[:,int(power.argmax())]
    return mono

class AudioEngine:
    def __init__(self,params):
        self.params=dict(params); self.frame=Frame(); self.error=""; self.source_name="In attesa"
        self.q=queue.Queue(4); self.choice=("esp:audio",True)
        self.quit=threading.Event(); self.dropped=0; self._b_at=0; self._gen=0
        self.thread=threading.Thread(target=self._run,name="NEXUS DSP",daemon=True)
    def start(self): self.thread.start()
    def close(self):
        self.quit.set()
        if self.thread.is_alive():self.thread.join(1.5)
    def select(self,source,demo): self.choice=(source,demo)
    def _put(self,item):
        try: self.q.put_nowait(item)
        except queue.Full:
            try: self.q.get_nowait()
            except queue.Empty: pass
            self.dropped+=1
            try: self.q.put_nowait(item[:-1]+(True,))
            except queue.Full: pass
    def from_esp(self,role,data,gap):
        src,demo=self.choice
        if demo or src not in ("esp:"+role,"esp:auto"): return
        now=time.monotonic()
        if role=="audio": self._b_at=now
        if src=="esp:auto" and role=="relay" and now-self._b_at<.32: return
        self._put((self._gen,role,data,1,16000,now,gap))
    def _run(self):
        choice=None; stream=None; analyzer=None; actual=None; retry=0.; demo_tick=0.; pos=0
        sample_clock=0.
        try:
            while not self.quit.is_set():
                now=time.monotonic(); requested=self.choice
                if requested!=choice or (self.error and now>retry):
                    if stream: stream.close(); stream=None
                    self._gen+=1; generation=self._gen; self._b_at=0; self.frame=Frame()
                    choice=requested; analyzer=None; actual=None; self.error=""; demo_tick=now
                    src,demo=choice
                    if src.startswith("pc:"):
                        try:
                            items=devices()
                            if src=="pc:pulse":
                                if sys.platform!="win32":raise ValueError("La cattura WASAPI richiede Windows.")
                                import pyaudiowpatch as pa
                                api=pa.PyAudio()
                                try:idx=api.get_default_wasapi_loopback()["index"]
                                finally:api.terminate()
                                item=next((x for x in items if x[1]==idx),None)
                            elif src=="pc:default":
                                if sys.platform=="win32":
                                    import pyaudiowpatch as pa
                                    api=pa.PyAudio()
                                    try:idx=api.get_default_input_device_info()["index"]
                                    finally:api.terminate()
                                else:
                                    import sounddevice as sd
                                    idx=sd.default.device[0]
                                item=next((x for x in items if x[1]==idx),None)
                            else:item=next((x for x in items if x[0]==src[3:]),None)
                            if item is None: raise ValueError("Ingresso audio non disponibile.")
                            def receive(data,ch,rate,gap,g=generation):
                                self._put((g,"pc",data,ch,rate,time.monotonic(),gap))
                            stream=InputStream(item,receive)
                        except Exception as exc: self.error=str(exc); retry=now+5
                src,demo=choice
                if demo and src.startswith("esp:"):
                    if now<demo_tick:
                        self.quit.wait(min(.008,demo_tick-now)); continue
                    data=demo_block(pos,128); pos+=128
                    demo_tick=max(now-.016,demo_tick)+.008
                    role="demo"; rate=16000; ts=now; gap=False
                else:
                    try: gen,role,raw,ch,rate,ts,gap=self.q.get(timeout=.025)
                    except queue.Empty: continue
                    if gen!=self._gen or time.monotonic()-ts>.065: continue
                    if role=="pc": data=downmix_pcm(raw,ch)
                    else: data=np.frombuffer(raw,"<i2").astype(np.float32)/32768
                step=len(data)/rate
                if actual!=(role,rate) or analyzer is None or abs(ts-sample_clock)>.30:
                    actual=(role,rate); analyzer=Analyzer(rate); sample_clock=ts
                elif gap:
                    # Nessun arretrato da riprodurre. Conserva il tempo già stimato.
                    analyzer.buffer.fill(0);analyzer.prev.fill(0);analyzer.age=0;sample_clock=ts
                else:
                    # Il clock dei campioni è regolare anche se due datagrammi
                    # arrivano insieme. Correzione lenta per la deriva dei clock.
                    predicted=sample_clock+step;sample_clock=predicted+.08*(ts-predicted)
                self.source_name={"demo":"Generatore demo","pc":"Pulse Music / audio Windows" if src=="pc:pulse" else "Ingresso PC","audio":"ESP-MOBILE","relay":"ESP-CUCINA"}[role]
                self.frame=analyzer.process(data,sample_clock,self.params)
        except Exception as exc: self.error=f"Acquisizione interrotta. {exc}"
        finally:
            if stream: stream.close()
