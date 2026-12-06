from __future__ import annotations
import random

EFFECTS=("Chase","Rimbalzo","Onda","Casuale","Strobo controllato","Riempimento",
         "Pari e dispari","Respiro a gradini","Specchio","Doppio giro","Incontro","Battito doppio")
REACTIONS=("Sei bande classico","Tutte sul beat","Chase sul beat","Bassi e alti","Casuale sul beat",
           "Pattern per bande","Build-up / drop","Voci e melodia")
from .classic import CLASSIC, Classic
EFFECTS=tuple(dict.fromkeys((*EFFECTS,*CLASSIC,"Radar","Scacchiera mobile","Orbita ternaria","Scintille")))
GROUP_MASKS=(0b000011,0b001100,0b110000)


def pattern(name,k):
    if name=="Radar":return (1,3,7,14,28,56,48,32,0)[k%9]
    if name=="Scacchiera mobile":return (9,18,36,54,45,27)[k%6]
    if name=="Orbita ternaria":return (7,14,28,56,49,35)[k%6]
    if name=="Scintille":return random.Random(k+611).choice((5,10,17,34,40,20,0))
    if name=="Rimbalzo":return 1<<(5-abs(k%10-5))
    if name=="Onda":return (1<<(k%6))|(1<<((k+1)%6))
    if name=="Casuale":return 1<<random.Random(k+417).randrange(6)
    if name=="Strobo controllato":return 63 if k%2==0 else 0
    if name=="Riempimento":return (1<<(k%7))-1
    if name=="Pari e dispari":return (21,42)[k%2]
    if name=="Respiro a gradini":return (0,12,30,63,30,12)[k%6]
    if name=="Specchio":return (33,18,12,18)[k%4]
    if name=="Doppio giro":return (1<<(k%6))|(1<<((k+3)%6))
    if name=="Incontro":return (1,32,2,16,4,8,12,0)[k%8]
    if name=="Battito doppio":return (63,0,63,0,0,0)[k%6]
    return 1<<(k%6)


class Show:
    def __init__(self):
        self.reset(0)
    def reset(self,now):
        self.flash_active=False;self.sequence=None;self.classic=Classic();self.next_step=0.; self.mode="Manuale"; self.base=0; self.held=set(); self.strobe=False; self.strobe_at=now
        self.extra=False; self.group=False; self.mobile_extra=False; self.start=now; self.steps=[]
        self.pulse=0; self.pulse_to=0; self.last_onset=-1e9; self.step=0
        self.auto_name="Respiro a gradini"; self.auto_at=0; self.auto_start=now; self.auto_energy=0.; self.auto_beat=0; self.auto_mask=0; self.auto_section="";self._reset_music()
    def select(self,mode,now):
        self.sequence=None;self.classic=Classic();self.next_step=0.; self.mode=mode; self.start=now; self.base=0; self.held.clear(); self.strobe=False
        self.pulse=0; self.pulse_to=0; self.last_onset=now; self.step=0
        self.auto_at=0; self.auto_start=now; self.auto_energy=0.; self.auto_beat=0; self.auto_mask=0; self.auto_section="";self._reset_music()
    def _reset_music(self):
        self.voice_seen=-1e9;self.audio_mask=0;self.audio_to=0.;self.audio_prev=0
        self.audio_off=[-1e9]*6;self.music_cursor=0;self.single_cursor=0;self.flash_phase=None
        self.auto_quiet_at=-1e9; self.auto_hold_until=0.;self.auto_drop_seen=-1e9
        self.auto_pulse_ms=0;self.burst_at=None;self.burst_kind=None;self.burst_period=.5
        self.suspense_begin=None
    def _music_edges(self,now,mask):
        for i in range(6):
            if self.audio_prev&(1<<i) and not mask&(1<<i):self.audio_off[i]=now
        self.audio_prev=mask
        return mask
    def _music_choice(self,now,desired,gap_ms):
        # Prefer exact single-light retriggers for melodic/scalar passages,
        # then small pairs, and only as a last fallback entire banks.
        gap=max(.11,min(.22,gap_ms/1000*.18))
        available=sum(1<<i for i in range(6) if not self.audio_prev&(1<<i) and now-self.audio_off[i]>=gap)
        preferred=desired&available
        if preferred:
            singles=[i for i in range(6) if preferred==(1<<i)]
            if singles:
                self.single_cursor=(singles[0]+1)%6
            return preferred
        desired_bits=[i for i in range(6) if desired&(1<<i)]
        # First attempt: one single desired lamp, rotating for fluid movement.
        for offset in range(6):
            i=(self.single_cursor+offset)%6
            bit=1<<i
            if i in desired_bits and available&bit:
                self.single_cursor=(i+1)%6
                return bit
        # Second attempt: a desired adjacent pair.
        for width in (2,3):
            for start in range(6):
                mask=sum(1<<((start+j)%6) for j in range(width))
                if desired&mask and available&mask:
                    return available&mask
        # Fallback: any desired available light.
        if available&desired:
            singles=[1<<i for i in range(6) if available&desired&(1<<i)]
            if singles:
                pick=singles[0]
                self.single_cursor=((pick.bit_length()-1)+1)%6
                return pick
            return available&desired
        # Final fallback: rotate across the three cassoni only if really needed.
        for k in range(3):
            i=(self.music_cursor+k)%3;g=GROUP_MASKS[i]&available
            if g:
                self.music_cursor=(i+1)%3
                return g if bin(g).count('1')<3 else (g & -g)
        return 0
    @staticmethod
    def key_mask(key,p):
        if 1<=key<=3:
            return sum(1<<i for i,g in enumerate(p["groups"]) if g==key)
        return 63 if key==11 else (1<<(key-4) if 4<=key<=9 else 0)
    def press_key(self,key,p):
        if key==11:
            # Only selected ALL outputs are overridden; excluded extras keep
            # their independent manual state when the momentary key is used.
            self.base=0
            if p.get("all_extra",True):self.extra=False
            if p.get("all_group",True):self.group=False
            if p.get("all_mobile_extra",False):self.mobile_extra=False
        else:
            self.base &= ~self.key_mask(key,p)
            if key==10:self.group=False
        self.held.add(key)
    def release_key(self,key,p):
        self.base &= ~self.key_mask(key,p)
        if key==10 or key==11 and p.get("all_group",True):self.group=False
        if key==11:
            self.held.clear();self.base=0
            if p.get("all_extra",True):self.extra=False
            if p.get("all_mobile_extra",False):self.mobile_extra=False
        else:self.held.discard(key)
    def render(self,now,p,frame,gap_ms):
        speed=p["speed"]/1000
        self.flash_active=False
        drop=(self.mode in ("Musica","Automatico") and p.get("drop_flash",True)
              and 0<=now-frame.last_drop<p.get("drop_duration",1200)/1000 and now-frame.at<.28)
        highlight=(self.mode=="Automatico" and p.get("highlight_flash",False) and not drop and
                   0<=now-frame.last_highlight<.60 and now-frame.at<.28 and not frame.quiet)
        # Automatic drop bursts are tied to the measured beat, not an unsynchronised timer.
        if (drop or highlight) and self.mode=="Automatico" and not self.strobe:
            self.flash_active=True
            self.auto_section="DROP · luci a tempo" if drop else "Punto forte · accento"
            # Latch an anchor for each burst: constantly switching to the last
            # detected onset made the lamp phase jump at every imperfect beat.
            kind="drop" if drop else "highlight"
            anchor=frame.last_drop if drop else frame.last_highlight
            if self.burst_kind!=kind or self.burst_at!=anchor:
                self.burst_kind=kind;self.burst_at=anchor
                self.burst_period=max(.30,min(1.,60/(frame.bpm or 110)))
            prefer=p.get("drop_pulse_ms",180)/1000
            period=self.burst_period
            subdivision=period/4 if period/4>=.125 and prefer<=period*.32 else period/2
            phase=max(0.,now-self.burst_at)%(2*subdivision)
            return self._music_edges(now,63 if phase<subdivision else 0)
        if self.strobe or (self.mode=="Effetto" and p["effect"]=="Strobo controllato") or drop:
            self.flash_active=True
            start=self.strobe_at if self.strobe else frame.last_drop if drop else self.start
            # Keep requested ON time independently from the relay's OFF
            # recovery time. A monotonic phase machine does not skip an ON
            # window when the event loop wakes a little late.
            on=max(.100,p.get("strobe_step",250)/1000)
            off=max(.100,p.get("strobe_off",250)/1000,gap_ms/1000+.020,.334-on)
            if self.flash_phase is None or self.flash_phase[0]!=start:
                self.flash_phase=(start,True,now+on)
            elif now>=self.flash_phase[2]:
                phase=not self.flash_phase[1]
                self.flash_phase=(start,phase,now+(on if phase else off))
            return self._music_edges(now,63 if self.flash_phase[1] else 0)
        self.flash_phase=None;self.burst_kind=None
        if self.mode=="Manuale":
            mask=self.base
            for key in self.held:
                mask |= self.key_mask(key,p)
            return mask
        if self.mode=="Effetto" and p["effect"] in CLASSIC:
            if self.sequence is None:self.sequence=getattr(self.classic,CLASSIC[p["effect"]])()
            if now>=self.next_step:self.next_step=now+next(self.sequence)*speed/.2
            return self.classic.mask
        if self.mode=="Effetto":
            return pattern(p["effect"],int((now-self.start)/max(speed,gap_ms/1000 if p["effect"]=="Strobo controllato" else .001)))
        if self.mode=="Timeline":
            if not self.steps:return 0
            elapsed=int((now-self.start)*1000); total=sum(s[0] for s in self.steps)
            if not p["loop"] and elapsed>=total: self.select("Manuale",now); return 0
            t=elapsed%total
            for duration,m in self.steps:
                if t<duration:return m
                t-=duration
            return 0
        if now-frame.at>.28 or frame.rms==0 and frame.energy==0:
            self.pulse=0;self.audio_mask=0;self.audio_to=0.
            return self._music_edges(now,0)
        if self.mode=="Automatico" or p["reaction"]=="Voci e melodia":
            if self.mode=="Automatico" and getattr(frame,"quiet",False):
                self.auto_section="Pausa musicale";self.suspense_begin=None
                return self._music_edges(now,0)
            if self.mode=="Automatico" and getattr(frame,"suspense",False):
                if self.suspense_begin is None:self.suspense_begin=now
                # Contrast lasts a short, deliberate accent, not the entire
                # vocal/buildup phrase, which caused unwanted long blackouts.
                if now-self.suspense_begin<.32:
                    self.auto_section="Preparazione al drop"
                    return self._music_edges(now,0)
            else:self.suspense_begin=None
            if frame.energy<.035:
                self.auto_mask=0;self.audio_mask=0;self.audio_to=0.
                return self._music_edges(now,0)
            if now>=self.audio_to:self._music_edges(now,0)
            beat=frame.last_beat>self.last_onset and 0<=now-frame.last_beat<.20
            voice=frame.last_accent>self.voice_seen and 0<=now-frame.last_accent<.20
            if voice:self.voice_seen=frame.last_accent
            if beat:self.last_onset=frame.last_beat
            period=60/(frame.bpm or 110)
            if beat or (voice and now-self.last_onset>.17 and now>=self.audio_to):
                self.auto_energy=.72*self.auto_energy+.28*frame.energy
                section=("Drop" if 0<=now-frame.last_drop<1.6 else
                         "Crescita" if frame.building else
                         "Voce" if voice and (not beat or frame.vocal>.64) else
                         "Carica" if frame.bpm>=108 and (frame.bands[0]>.68 or self.auto_energy>.45) else
                         "Batteria" if frame.bands[1]>.58 and frame.bands[0]<.52 else
                         "Calma" if frame.bpm and frame.bpm<92 and frame.energy<.34 else
                         "Ritmo" if beat else "Melodia")
                if self.mode=="Musica":section="Voce" if voice else "Melodia"
                if section!=self.auto_section or self.auto_beat%8==0:
                    choices={"Voce":("Onda","Specchio"),"Drop":("Specchio","Doppio giro"),
                             "Crescita":("Riempimento","Incontro"),"Carica":("Doppio giro","Specchio","Onda"),
                             "Batteria":("Pari e dispari","Doppio giro"),
                             "Calma":("Respiro a gradini","Onda"),"Ritmo":("Onda","Specchio","Incontro"),
                             "Melodia":("Onda","Rimbalzo","Incontro")}[section]
                    self.auto_name=choices[(self.auto_beat//8)%len(choices)];self.auto_section=section
                k=self.auto_beat
                # During verses, melody and rising scales prefer individual
                # lights. All groups join only for genuine drop accents.
                if section=="Drop":
                    desired=63 if k%2==0 else (1<<(k%6))|(1<<((k+3)%6))
                elif section=="Crescita":
                    desired=1<<(k%6)  # visible ascending / travelling motion
                elif section=="Voce":
                    desired=1<<((k+(1 if voice else 0))%6)
                elif section=="Calma":
                    desired=1<<((2*k)%6)
                elif section=="Batteria":
                    desired=1<<((2*k+1)%6)
                elif section=="Carica":
                    desired=((1<<(k%6))|(1<<((k+3)%6))) if k%4==0 else 1<<(k%6)
                elif section=="Ritmo":
                    desired=((1<<((k+1)%6))|(1<<((k+4)%6))) if k%4==0 else 1<<((k*2)%6)
                else:
                    desired=1<<((k+2)%6)
                self.audio_mask=self._music_choice(now,desired,gap_ms)
                self.auto_mask=self.audio_mask;self.auto_beat+=1
                # Shorter notes improve articulation in melodies and verses.
                # A strong section can stay a little brighter than a quiet one.
                if section in ("Voce","Crescita","Melodia","Calma"):
                    self.audio_to=now+min(.23,max(.13,.33*period))
                else:
                    self.audio_to=now+min(.31,max(.27,.53*period)) if beat else now+min(.24,max(.13,.34*period))
            return self._music_edges(now,self.audio_mask if now<self.audio_to else 0)
        reaction=p["reaction"]
        if reaction in ("Bassi e alti","Pattern per bande"):
            masks=(7,0,56) if reaction=="Bassi e alti" else GROUP_MASKS
            mask=0
            for active,group in zip(frame.active,masks):
                if active:mask|=group
            return mask
        if frame.last_beat>self.last_onset and now-frame.last_beat<.28:
            self.last_onset=frame.last_beat
            if reaction=="Sei bande classico":
                ranked=sorted(range(6),key=lambda i:frame.six[i],reverse=True)
                count=max(3,min(5,sum(v>t for v,t in zip(frame.six,(.12,.10,.08,.06,.04,.04)))))
                self.pulse=sum(1<<i for i in ranked[:count])
            elif reaction=="Tutte sul beat": self.pulse=63
            elif reaction=="Casuale sul beat":self.pulse=pattern("Casuale",self.step)
            elif reaction=="Build-up / drop":
                if now-frame.last_drop<.75:self.pulse=63
                elif frame.building:self.pulse=(1<<(2+self.step%5))-1
                else:self.pulse=pattern("Specchio",self.step)
            else:self.pulse=1<<(self.step%6)
            self.step+=1;self.pulse_to=frame.last_beat+p["audio"]["release"]/1000
        if reaction=="Build-up / drop" and now-frame.last_drop<p["audio"]["release"]/1000:return 63
        return self.pulse if now<self.pulse_to else 0


def physical(logical,patch):
    return sum(1<<relay for i,relay in enumerate(patch) if logical&(1<<i))


def logical(mask,patch):
    return sum(1<<i for i,relay in enumerate(patch) if mask&(1<<relay))
