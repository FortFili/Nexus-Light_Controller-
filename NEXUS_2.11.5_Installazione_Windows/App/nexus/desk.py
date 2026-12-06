from __future__ import annotations
import queue
import struct
import time
from dataclasses import replace
from .classic import CLASSIC
from .effects import Show, physical, logical
from .protocol import Op, Snapshot, LIMITS, ERRORS, ROLES
from .network import Link


class Demo:
    def __init__(self):
        now=time.monotonic()
        self.states={r:Snapshot(online=True,rssi=-43 if r=="relay" else -48,
                       group=r=="audio",mic=1 if r=="audio" else 0,latency=1.6,ip="Simulazione") for r in ROLES}
        self.masks=dict.fromkeys(ROLES,0); self.key_mask=0;self.mobile_key_mask=0
        self.prev_keys={r:0 for r in ROLES}; self.edges={r:[now-20]*8 for r in ROLES}
        self.fog_to=0.; self.cool_to=0.;self.manual_fog=False; self.events=queue.SimpleQueue()
        self.want_stream=set();self.cal_to={}
    def touch(self):pass
    def publish_keys(self,mask):self.key_mask=int(mask)&0xbf
    def publish_mobile_keys(self,mask):self.mobile_key_mask=int(mask)&3
    def stop(self):pass
    def request(self,role,op,d=b""):
        s=self.states[role]; now=time.monotonic(); rc=0
        if op==Op.ARM:
            if s.calibrating:rc=2
            else:s=replace(s,armed=True)
        elif op==Op.OFF:
            if role=="relay" and (self.fog_to or self.manual_fog):self.cool_to=now+s.pause/1000;self.fog_to=0;self.manual_fog=False
            for i in range(8):
                if s.mask&(1<<i):self.edges[role][i]=now
            s=replace(s,armed=False,mask=0);self.masks[role]=0
        elif op==Op.FOG:
            ms,confirmed=struct.unpack("<HB",d)
            if not s.armed:rc=1
            elif not 100<=ms<=s.fogmax or (ms>1000 and not confirmed):rc=3
            elif self.fog_to or now<self.cool_to:rc=4
            else:self.fog_to=now+ms/1000;s=replace(s,mask=s.mask|64)
        elif op==Op.FOGHOLD:
            if not s.armed:rc=1
            elif d not in (b"\x00",b"\x01"):rc=3
            elif d==b"\x01" and (self.fog_to or self.manual_fog):rc=4
            elif d==b"\x01":
                self.manual_fog=True;s=replace(s,mask=s.mask|64)
            else:
                self.manual_fog=False;self.cool_to=now+s.pause/1000;s=replace(s,mask=s.mask&~64)
        elif op==Op.FOGSTOP:
            if self.fog_to or self.manual_fog:
                self.fog_to=0;self.manual_fog=False;self.cool_to=now+s.pause/1000;s=replace(s,mask=s.mask&~64)
        elif op==Op.CONFIG:
            flags,mic,gap,fmax,pause,lease=LIMITS.unpack(d)
            if s.armed and ((s.mask&64) or (flags,mic,gap,lease)!=(int(s.low)|(2 if s.group else 0),s.mic,s.gap,s.lease)):rc=2
            else:s=replace(s,low=bool(flags&1),group=bool(flags&2),mic=mic,gap=gap,fogmax=fmax,pause=pause,lease=lease)
        elif op==Op.CALIBRATE:
            if s.armed or s.calibrating:rc=2
            elif not s.mic:rc=3
            else:self.cal_to[role]=now+2.13;s=replace(s,calibrating=True)
        self.states[role]=s;self.events.put((role,op,rc,ERRORS[rc]))
    def tick(self,now):
        for r,s in self.states.items():
            if s.calibrating and now>=self.cal_to[r]:
                s=replace(s,calibrating=False,noise=12);del self.cal_to[r]
            mask=s.mask
            if s.armed:
                held=self.key_mask if r=="relay" else self.mobile_key_mask
                for i in range(8 if r=="relay" else 2):
                    if i==6:continue
                    bit=1<<i
                    if (self.prev_keys[r]&bit) and not (held&bit):
                        mask &= ~bit;self.edges[r][i]=now
                    elif (held&bit) and not (mask&bit) and now-self.edges[r][i]>=.100:
                        mask |= bit;self.edges[r][i]=now
                self.prev_keys[r]=held
            if r=="relay" and self.fog_to and now>=self.fog_to:
                # Simulation advances expiry at its scheduled time, not the
                # delayed GUI tick time (the physical ESP ticks independently).
                self.cool_to=self.fog_to+s.pause/1000
                self.fog_to=0;mask&=~64
            allowed=0xbf if r=="relay" else (2 | int(s.group))
            held=self.key_mask if r=="relay" else self.mobile_key_mask
            wanted=self.masks[r] | held
            for i in range(8):
                bit=1<<i
                if held&bit:continue
                if s.armed and allowed&bit and (mask^wanted)&bit and (mask&bit or now-self.edges[r][i]>=s.gap/1000):
                    mask^=bit;self.edges[r][i]=now
            self.states[r]=replace(s,mask=mask,stream=r in self.want_stream and bool(s.mic),
                                   remaining=max(0,round((self.cool_to-now)*1000)) if r=="relay" else 0)


def fog_pulse_for_music(frame, is_drop, mode="Corta"):
    """Event-driven pulse in milliseconds, independent of the manual timer."""
    strength=max(0.,min(1.,frame.drop_strength if is_drop and frame.drop_strength else frame.intensity))
    long_mode=(mode=="Lunga")
    if long_mode:
        return round((2600 if is_drop else 1800)+(2400 if is_drop else 1500)*strength)
    if is_drop:
        return round(650+500*strength)
    return round(250+450*strength)


class Desk:
    def __init__(self,profile,keys,audio):
        self.p=profile; self.keys=keys; self.audio=audio; self.show=Show()
        self.demo=True; self.link=Demo();self.rules=False; self.next_fog=0;self.last_drop=0
        self.last_arms={r:False for r in ROLES};self.status="Pronto in simulazione."
        self.continuous=False;self.fog_retry=0;self.pending_ota=None;self.events=[];self.last_logical=0
        self.awaiting_fog_config=None
        self.fog_seen=False;self.fog_pending=0.;self.fog_off_at=0.
        self.fog_last_drop=-1e9; self.fog_last_highlight=-1e9
        self.awaiting_music_fog_config=None; self.fog_config_retry_at=0.
        self.music_fog_next=0.; self.music_fog_pending_until=0.; self.music_fog_pending_drop=False
        self.music_fog_state="Disattivato"
        # Last requested output state, for rapid effects preview (not hardware telemetry).
        self.display_relay_mask=0; self.display_mobile_mask=0; self.display_at=0.
    def switch(self,demo):
        self.off();self.link.stop();self.demo=demo
        self.link=Demo() if demo else Link(self.keys,self.p["ip"],self.audio.from_esp)
        if not demo:self.link.start()
        self.last_arms=dict.fromkeys(ROLES,False);self.pending_ota=None
        self.audio.select(self.p["source"],demo)
        self.status="Simulazione attiva." if demo else "Ricerca ESP32 sulla rete locale."
    def arm(self):
        for r,s in self.link.states.items():
            if s.online and not s.armed:self.link.request(r,Op.ARM)
    def off(self):
        self.continuous=False;self.awaiting_fog_config=None;self.awaiting_music_fog_config=None
        self.show.reset(time.monotonic());self.rules=False;self.pending_ota=None
        self.link.publish_keys(0);self.link.publish_mobile_keys(0)
        self.display_relay_mask=0;self.display_mobile_mask=0;self.display_at=time.monotonic()
        for r,s in self.link.states.items():
            self.link.masks[r]=0
            if s.online:self.link.request(r,Op.OFF)
        self.status="TUTTO OFF richiesto."
    def control(self):
        return self.link.states["relay"].armed
    def fog(self,ms,confirmed=False):
        self.link.request("relay",Op.FOG,struct.pack("<HB",ms,int(confirmed)))
    def start_auto_fog(self):
        """One-click: apply the user's cycle to ESP-CUCINA and start on confirmation."""
        s=self.link.states["relay"]
        if not s.armed:return False
        from .protocol import LIMITS
        requested=(int(self.p["fog_ms"]),int(self.p["interval"])*1000)
        if (s.fogmax,s.pause)!=requested:
            flags=int(s.low)|(2 if s.group else 0)
            data=LIMITS.pack(flags,s.mic,s.gap,requested[0],requested[1],s.lease)
            self.awaiting_fog_config=requested
            self.link.request("relay",Op.CONFIG,data)
            self.status="Applicazione durata e pausa su ESP-CUCINA…"
        else:
            self.enable_rules(True)
        return True
    def enable_rules(self,on):
        self.rules=bool(on and self.control())
        if self.rules:self.continuous=False
        if not on:self.awaiting_fog_config=None
        self.next_fog=time.monotonic();self.last_drop=time.monotonic()
        self.fog_seen=False;self.fog_pending=0.;self.fog_off_at=0.
    def scene(self,name):
        s=self.p["scenes"][name];self.show.select("Manuale",time.monotonic())
        self.show.base=s["mask"] if self.control() else 0
        self.show.extra=s["extra"] and self.control()
        self.show.group=s["group"] and self.link.states["audio"].armed
        self.show.mobile_extra=s.get("mobile_extra",False) and self.link.states["audio"].armed
    def capture(self):
        # Scenes save the user's desired manual state, not an outdated 250ms
        # network acknowledgement. With effects, capture the actual snapshot.
        if self.show.mode=="Manuale":
            return {"mask":self.show.base & 63,
                    "extra":bool(self.show.extra),"group":bool(self.show.group),
                    "mobile_extra":bool(self.show.mobile_extra)}
        a,b=self.link.states["relay"],self.link.states["audio"]
        return {"mask":logical(a.mask,self.p["patch"]),"extra":bool(a.mask&128),
                "group":bool(b.mask&1),"mobile_extra":bool(b.mask&2)}
    def tick(self):
        now=time.monotonic(); self.link.touch()
        if self.demo:self.link.tick(now)
        ss=self.link.states; a=ss["relay"]; b=ss["audio"]
        if self.last_arms["relay"] and not a.armed:
            self.show.reset(now);self.rules=False;self.continuous=False
        if self.last_arms["audio"] and not b.armed:
            self.show.group=False;self.show.mobile_extra=False
        self.last_arms={r:s.armed for r,s in ss.items()}
        src=self.p["source"];self.audio.select(src,self.demo)
        self.link.want_stream=({"audio","relay"} if src=="esp:auto" else
                               {src[4:]} if src.startswith("esp:") else set())
        frame=self.audio.frame
        lamp=self.show.render(now,self.p,frame,max(a.gap,b.gap if b.online and b.group and self.p["group_fx"] else 0))
        self.last_logical=lamp&63
        held=0
        for key in self.show.held:
            held|=self.show.key_mask(key,self.p)
        momentary_mobile=self.show.mode=="Manuale" and bool(10 in self.show.held or (11 in self.show.held and self.p.get("all_group",True)))
        momentary_extra=self.show.mode=="Manuale" and 11 in self.show.held and self.p.get("all_extra",True)
        momentary_mobile_extra=self.show.mode=="Manuale" and 11 in self.show.held and self.p.get("all_mobile_extra",False)
        direct_relay=0;direct_mobile=0
        if self.show.mode=="Manuale":
            direct_relay=physical(held,self.p["patch"])|(128 if momentary_extra else 0)
            direct_mobile=int(momentary_mobile)|(2 if momentary_mobile_extra else 0)
            # Never let a delayed SET resurrect a released keyboard light.
            lamp &= ~held
        extra=self.show.extra
        patterned=self.show.mode in ("Effetto","Timeline","Automatico")
        if patterned and self.p["extra_fx"]:
            extra=bool(lamp&128) if self.show.mode=="Timeline" or self.p["effect"] in CLASSIC and self.show.mode=="Effetto" else bool(lamp&32)
        if self.show.mode in ("Musica","Automatico") and self.p["extra_fx"]:
            extra=now-frame.last_beat<self.p["audio"]["release"]/1000 and now-frame.at<.28 and frame.active[0]
        if self.continuous and not a.armed:self.continuous=False
        # Manual: latched relay command. Never cycle impulses. The ESP local
        # owner timeout and OFF still force the output inactive.
        if self.awaiting_fog_config and (a.fogmax,a.pause)==self.awaiting_fog_config:
            self.awaiting_fog_config=None;self.enable_rules(True)

        group=self.show.group
        if patterned and self.p["group_fx"]:
            group=bool(lamp&64) if self.show.mode=="Timeline" or self.p["effect"] in CLASSIC and self.show.mode=="Effetto" else bool(lamp&1)
        if self.show.mode in ("Musica","Automatico") and self.p["group_music"] and self.p["group_fx"]:
            pulse=min(self.p.get("mobile_pulse_ms",135)/1000,
                      max(.060,(60/(frame.bpm or 110))*.20))
            beat=0<=now-frame.last_beat<pulse
            voice=0<=now-frame.last_accent<min(pulse*.7,.100) and frame.vocal>.40
            group=bool(now-frame.at<.28 and not getattr(frame,"quiet",False) and
                       not getattr(frame,"suspense",False) and (beat or voice))
        if self.show.mode in ("Musica","Automatico") and not self.p["group_music"]:group=False
        if self.show.flash_active:
            if self.p["group_fx"] and (self.show.mode not in ("Musica","Automatico") or self.p["group_music"]):group=bool(lamp&63)
            if self.p["extra_fx"]:extra=bool(lamp&63)
        if not self.p["extra_fx"]:extra=self.show.extra
        if not self.p["group_fx"]:group=self.show.group
        mobile_extra=self.show.mobile_extra
        if patterned and self.p.get("mobile_extra_fx",False):
            mobile_extra=bool(lamp&256) if self.show.mode=="Timeline" else bool(lamp&63)
        if self.show.mode in ("Musica","Automatico") and self.p.get("mobile_extra_fx",False):
            mobile_extra=bool(now-frame.at<.28 and not frame.quiet and not frame.suspense and
                              (self.show.flash_active or 0<=now-frame.last_beat<.12))
        if self.show.flash_active and self.p.get("mobile_extra_fx",False):mobile_extra=bool(lamp&63)
        if momentary_mobile_extra:mobile_extra=False
        # Keyboard edges own the outputs until release; normal SET cannot race them.
        if momentary_mobile:group=False
        if momentary_extra:extra=False
        # Keep the music/strobe on the same low-latency channel as the keyboard.
        # SET obeys the mechanical effect gap (often 1000ms); KEYS retains the
        # local 100ms recovery, and OFF is immediate on both devices.
        fast_pattern=self.show.mode in ("Musica","Automatico") or self.show.flash_active
        if fast_pattern:
            if a.armed:
                direct_relay |= physical(lamp,self.p["patch"])|(128 if extra else 0)
            if b.armed:direct_mobile |= (1 if b.group and group else 0) | (2 if mobile_extra else 0)
            lamp=0;extra=False;group=False;mobile_extra=False
        self.link.publish_keys(direct_relay if a.armed else 0)
        self.link.publish_mobile_keys(direct_mobile if b.armed else 0)
        relay_mask=(physical(lamp,self.p["patch"])|(128 if extra else 0)) if a.armed else 0
        masks={"relay":relay_mask,"audio":(int(b.armed and b.group and group) |
                                               (2 if b.armed and mobile_extra else 0))}
        if self.demo:self.link.masks.update(masks)
        else:self.link.publish(masks)
        # State packets arrive too slowly to capture the fast KEYS flashes.
        # Preview what the controller SENT, not a stale ESP confirmation.
        # No audio engine, ESP or network scheduling changes.
        self.display_relay_mask=(direct_relay | masks["relay"]) if a.armed and a.online else 0
        self.display_mobile_mask=(direct_mobile | masks["audio"]) if b.armed and b.online else 0
        self.display_at=now
        if self.rules and a.armed and (self.p["fog_ms"]>a.fogmax or (self.p["fog_rule"]=="Intervallo" and self.p["interval"]*1000<a.pause)):
            self.enable_rules(False);self.link.request("relay",Op.FOGSTOP)
            self.status="Ciclo interrotto: tempi richiesti incompatibili con la scheda."
        music_fog=(self.p.get("fog_music",False) and a.armed and self.show.mode=="Automatico"
                   and self.p.get("fog_remote_confirmed",False) and not self.rules and not self.continuous)
        if not self.p.get("fog_music",False):
            self.music_fog_state="Disattivato nelle impostazioni"
        elif not self.p.get("fog_remote_confirmed",False):
            self.music_fog_state="Conferma collegamento al comando remoto"
        elif not a.online or not a.armed:
            self.music_fog_state="ESP-CUCINA non collegato o uscite disabilitate"
        elif self.show.mode!="Automatico":
            self.music_fog_state="Attiva AUTO musica per usare il fumo a ritmo"
        elif self.rules or self.continuous:
            self.music_fog_state="Interrompi prima la modalità fumo manuale/ciclo"
        if music_fog:
            # Music controls duration from each accent, NOT the user's manual
            # automatic-cycle duration and pause. Use a short remote pulse.
            long_mode=self.p.get("fog_music_length","Corta")=="Lunga"
            # ESP-CUCINA firmware requires a pause >= 5000 ms (Limits.valid).
            # The old 4500 ms short preset was rejected, preventing ALL short-mode fog.
            requested=(5000,6000) if long_mode else (1200,5000)
            if self.awaiting_music_fog_config==requested and (a.fogmax,a.pause)==requested:
                self.awaiting_music_fog_config=None
            if (a.fogmax,a.pause)!=requested and self.awaiting_music_fog_config!=requested and now>=self.fog_config_retry_at:
                flags=int(a.low)|(2 if a.group else 0)
                self.link.request("relay",Op.CONFIG,LIMITS.pack(flags,a.mic,a.gap,*requested,a.lease))
                self.awaiting_music_fog_config=requested
                self.fog_config_retry_at=now+3.
            fresh=now-frame.at<.23
            new_drop=bool(fresh and frame.last_drop>self.fog_last_drop and
                          0<=now-frame.last_drop<.23)
            new_highlight=bool(fresh and frame.last_highlight>self.fog_last_highlight and
                               0<=now-frame.last_highlight<.23 and frame.intensity>.55)
            if new_drop:
                self.fog_last_drop=frame.last_drop
                # Preserve a brief event that arrived while CONFIG was being ACKed.
                self.music_fog_pending_until=now+.65
                self.music_fog_pending_drop=True
            if new_highlight:
                self.fog_last_highlight=frame.last_highlight
                if self.music_fog_pending_until<now:
                    self.music_fog_pending_until=now+.45
                    self.music_fog_pending_drop=False
            strong_accent=bool(fresh and ((0<=now-frame.last_beat<.14) or
                               (0<=now-frame.last_accent<.16 and frame.vocal>.48)) and
                               frame.intensity>.63 and (frame.bands[0]>.49 or frame.vocal>.55) and
                               not frame.quiet and not frame.suspense)
            if (a.fogmax,a.pause)!=requested:
                self.music_fog_state="Configurazione ESP-CUCINA in corso…"
            elif a.mask&64:
                self.music_fog_state="Fumo in erogazione"
            elif a.remaining:
                self.music_fog_state=f"Pausa della scheda: {a.remaining/1000:.1f} s"
            else:
                self.music_fog_state="Pronto · in ascolto dei punti forti"
            recently_detected=bool(fresh and (new_drop or new_highlight or
                                   now<self.music_fog_pending_until))
            if (not frame.quiet and (recently_detected or strong_accent) and now>=self.music_fog_next and
                (a.fogmax,a.pause)==requested and not a.remaining and not a.mask&64):
                is_drop=bool(new_drop or (recently_detected and self.music_fog_pending_drop))
                pulse=min(requested[0],fog_pulse_for_music(frame,is_drop,
                          self.p.get("fog_music_length","Corta")))
                self.fog(pulse,pulse>1000)
                self.music_fog_state=f"Richiesta fumo · {pulse} ms"+(
                    " · DROP" if is_drop else " · ACCENTO")
                self.music_fog_pending_until=0.
                # Device cooldown begins after OFF, not at command time.
                self.music_fog_next=now+(requested[1]+pulse)/1000+.12
        else:
            self.awaiting_music_fog_config=None
            self.music_fog_pending_until=0.
        if self.rules and a.armed:
            if a.mask&64:
                self.fog_seen=True;self.fog_pending=0.
            elif self.fog_seen:
                self.fog_seen=False;self.fog_off_at=now
            # Update from the actual falling edge, not the command timestamp.
            self.next_fog=self.fog_off_at+self.p["interval"] if self.fog_off_at else 0.
            if not a.mask&64 and not a.remaining and now>=self.fog_pending:
                interval=self.p["fog_rule"]=="Intervallo" and now>=self.next_fog
                drop=(self.p["fog_rule"]=="Drop" and now-frame.last_drop<.25 and frame.last_drop>self.last_drop)
                if interval or drop:
                    self.fog(min(self.p["fog_ms"],a.fogmax),True)
                    self.fog_pending=now+max(2.,min(self.p["fog_ms"],a.fogmax)/1000+1.)
                    self.last_drop=now
        if self.demo:self.link.tick(now)
        self.events=[]
        while not self.link.events.empty():
            item=self.link.events.get();self.events.append(item)
            role,op,rc,msg=item
            if role=="relay" and op==Op.CONFIG and rc:
                self.awaiting_fog_config=None;self.awaiting_music_fog_config=None;self.rules=False
                self.fog_config_retry_at=now+4.
                if self.p.get("fog_music",False):
                    self.music_fog_state=f"Errore configurazione ESP-CUCINA: {msg}"
            if role=="relay" and op==Op.FOG:
                if rc:
                    self.music_fog_state=f"Fumo non erogato: {msg}"
                elif self.p.get("fog_music",False):
                    self.music_fog_state="Comando fumo confermato"
            if role=="relay" and op==Op.FOGHOLD and rc:
                self.continuous=False
            if rc or op not in (Op.STREAM,None):
                self.status=f"{ {'relay':'ESP-CUCINA','audio':'ESP-MOBILE'}.get(role,role.upper())} · {op.name if op else 'Rete'} · {msg}"
    def close(self):
        self.off();self.link.stop();self.audio.close()
