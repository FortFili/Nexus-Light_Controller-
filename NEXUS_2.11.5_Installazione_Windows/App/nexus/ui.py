from __future__ import annotations
from concurrent.futures import ThreadPoolExecutor
import json
import time
from pathlib import Path
from PySide6.QtCore import Qt,QEvent,QTimer,QPropertyAnimation,QEasingCurve,QSize
from PySide6.QtGui import QFont,QIcon
from PySide6.QtWidgets import (QMainWindow,QApplication,QWidget,QFrame,QVBoxLayout,QHBoxLayout,QStackedWidget,
 QScrollArea,QGraphicsOpacityEffect,QComboBox,QSpinBox,QDoubleSpinBox,QLineEdit,QAbstractSpinBox,
 QTableWidget,QTableWidgetItem,QMessageBox,QInputDialog,QFileDialog,QSizePolicy)
from . import VERSION
from . import pages
from .config import PROFILE,write_json,validate
from .audio import devices,Frame
from .widgets import PALETTES,ICONS,Mark,btn,label,row,stylesheet,vector_icon
from .device_ui import Devices
from .effects import logical
from .protocol import Op

NAV=tuple(ICONS)


class Window(QMainWindow):
    def __init__(self,desk,warning=""):
        super().__init__();self.d=desk;self.p=desk.p
        self.setWindowTitle("NEXUS · Light Controller | Filippo Grosso");self.setWindowIcon(QIcon(str(Path(__file__).resolve().parents[1]/"nexus_icon.png")));self.resize(1210,830);self.setMinimumSize(720,520)
        self.pool=ThreadPoolExecutor(max_workers=2,thread_name_prefix="NEXUS operazione")
        self.tasks=[];self.pc_inputs=[];self.closing=False;self.current=0;self.note_until=0
        self.save_timer=QTimer(self);self.save_timer.setSingleShot(True);self.save_timer.setInterval(260)
        self.save_timer.timeout.connect(self.flush);self.render_time=0;self.rebuilding=False
        self.build()
        self.timer=QTimer(self);self.timer.setTimerType(Qt.PreciseTimer);self.timer.setInterval(8)
        self.timer.timeout.connect(self.tick);self.timer.start()
        self.d.audio.select(self.p["source"],True);self.d.audio.start()
        QApplication.instance().installEventFilter(self)
        if warning:self.note(warning,10000)

    def build(self):
        self.rebuilding=True
        if hasattr(self,"device_page"):self.device_page.close_service()
        old=self.takeCentralWidget()
        if old:old.deleteLater()
        self.colors=PALETTES[self.p["theme"]];self.setStyleSheet(stylesheet(self.colors))
        root=QWidget();self.setCentralWidget(root);h=QHBoxLayout(root);h.setContentsMargins(0,0,0,0);h.setSpacing(0)
        self.side=QWidget();self.side.setObjectName("side");side=QVBoxLayout(self.side);side.setContentsMargins(12,21,12,16);side.setSpacing(6)
        self.brand_text=label("NEXUS","wordmark");side.addLayout(row(Mark(self.colors[4],35),self.brand_text,None));side.addWidget(label("Filippo Grosso","muted"));side.addSpacing(12)
        self.nav={}
        for i,k in enumerate(NAV):
            b=btn(k,lambda i=i:self.goto(i),"nav");b.setCheckable(True);b.setIcon(vector_icon(k,self.colors[4]))
            b.setIconSize(QSize(21,21));b.setToolTip(k);b.setMinimumHeight(40);side.addWidget(b);self.nav[i]=b
        side.addStretch();self.side_status=label("","muted");side.addWidget(self.side_status);h.addWidget(self.side)
        right=QWidget();v=QVBoxLayout(right);v.setContentsMargins(17,15,17,9);v.setSpacing(10);h.addWidget(right,1)
        self.title=label(NAV[self.current],"title");self.mode_badge=label("DEMO","badge")
        self.arm_btn=btn("Abilita uscite",self.arming,"accent");self.blackout=btn("■  TUTTO OFF",self.off,"off")
        self.blackout.setToolTip("Disarma entrambe le schede · Esc")
        v.addLayout(row(self.title,None,self.mode_badge,self.arm_btn,self.blackout))
        self.stack=QStackedWidget();v.addWidget(self.stack,1)
        for build in (pages.dashboard,pages.lights,pages.audio_page,pages.effects,pages.scenes,pages.fog_page,Devices,pages.settings):
            pg=build(self)
            if isinstance(pg,Devices):self.device_page=pg
            scroll=QScrollArea();scroll.setWidgetResizable(True);scroll.setFrameShape(QFrame.NoFrame);scroll.setWidget(pg)
            self.stack.addWidget(scroll)
        self.message=label("","muted");self.message.setWordWrap(True);v.addWidget(self.message)
        self.rebuilding=False;self.reorder_lamps();self.refresh_presets();self.goto(self.current,False);self.compact();self.paint_status()
    def compact(self):
        small=self.width()<990;self.side.setFixedWidth(66 if small else 203)
        self.brand_text.setVisible(not small);self.side_status.setVisible(not small)
        for i,b in self.nav.items():b.setText("" if small else NAV[i])
    def resizeEvent(self,e):
        super().resizeEvent(e)
        if hasattr(self,"nav"):self.compact()
    def goto(self,i,animate=True):
        self.clear_held();self.current=i;self.stack.setCurrentIndex(i);self.title.setText(NAV[i]);self.brand_text.setToolTip("Filippo Grosso")
        for k,b in self.nav.items():b.setChecked(k==i)
        if i==2 and not self.pc_inputs:self.scan_pc()
    def note(self,msg,ms=3800):
        self.note_until=time.monotonic()+ms/1000;self.message.setText(str(msg))
    def warn(self,msg):self.note(msg,6500)
    def ask(self,msg):
        return QMessageBox.question(self,"NEXUS",msg,QMessageBox.Yes|QMessageBox.No,QMessageBox.No)==QMessageBox.Yes
    def save(self):self.save_timer.start()
    def flush(self):
        try:write_json(PROFILE,self.p)
        except OSError as e:self.warn(f"Profilo non salvato. {e}")
    def setopt(self,k,value):
        if self.rebuilding or value is None or self.p.get(k)==value:return
        self.p[k]=value;self.save()
        if k in ("group_fx","extra_fx","mobile_extra_fx","strobe_step","strobe_off"):
            from .widgets import Switch
            for child in self.findChildren(Switch):
                if child.property("nexus_option")==k and child.isChecked()!=value:
                    child.blockSignals(True);child.setChecked(value);child.value=float(value);child.update();child.blockSignals(False)
            for child in self.findChildren(QSpinBox):
                if child.property("nexus_timing")==k and child.value()!=value:
                    child.setValue(value)
    def change_theme(self,name):
        if self.rebuilding:return
        self.setopt("theme",name);self.colors=PALETTES[name];self.setStyleSheet(stylesheet(self.colors))
        from .widgets import Switch
        for w in self.findChildren(Switch):w.color=self.colors[4];w.update()
        for w in self.findChildren(Mark):w.color=self.colors[4];w.update()
        for w in (self.stage,self.scope,self.detail_scope,getattr(self,"fog_preview",None)):
            if w is not None:w.colors=self.colors;w.update()
        for i,b in self.nav.items():b.setIcon(vector_icon(NAV[i],self.colors[4]))
    def switch_demo(self,on):
        if self.rebuilding or on==self.d.demo:return
        if self.device_page.busy or self.device_page.waiting or self.device_page.uploading:
            sw=self.device_page.mode;sw.blockSignals(True);sw.setChecked(self.d.demo);sw.blockSignals(False)
            sw.value=float(self.d.demo);sw.update();self.warn("Operazione sulla scheda in corso.");return
        self.d.switch(on);self.device_page.loaded=None;self.device_page.waiting=None
        self.device_page.ssids.clear();self.device_page.password.clear()
        if not on and not self.d.keys:self.note("Importa abbinamento.json per contattare le schede.",7000)
    def watch(self,future,callback):self.tasks.append((future,callback))
    def background(self,fn,callback):self.watch(self.pool.submit(fn),callback)
    def load_sources(self):
        options=[("Audio digitale del PC (Pulse Music / WASAPI)","pc:pulse"),("Microfono predefinito del PC","pc:default"),("Microfono ESP-MOBILE","esp:audio"),("Microfono ESP-CUCINA (opzionale)","esp:relay"),
                 ("ESP-MOBILE con riserva ESP-CUCINA","esp:auto")]
        options.extend((d[0],"pc:"+d[0]) for d in self.pc_inputs)
        if self.p["source"] not in [v for _,v in options]:
            options.append((self.p["source"][3:]+" · salvato",self.p["source"]))
        self.source_box.blockSignals(True);self.source_box.clear()
        for n,val in options:self.source_box.addItem(n,val)
        self.source_box.setCurrentIndex(self.source_box.findData(self.p["source"]));self.source_box.blockSignals(False)
    def scan_pc(self):
        if getattr(self,"scanning",False):return
        self.scanning=True
        def done(val,err):
            self.scanning=False
            if err:self.note(f"Ingressi PC indisponibili. {err}")
            else:self.pc_inputs=val;self.load_sources()
        self.background(devices,done)
    def device_text(self,r,detail=False):
        s=self.d.link.states[r]
        if not s.online:return "Offline · in attesa di heartbeat"
        name="Simulato" if self.d.demo else "Online"
        text=f"{name}   ·   {s.latency:.1f} ms   ·   {s.rssi} dBm"
        if detail:text+=f"   ·   {s.ip}   ·   "+("uscite abilitate" if s.armed else "disarmato")
        return text
    def paint_status(self):
        states=self.d.link.states;a=states["relay"];b=states["audio"];now=time.monotonic()
        # Effects/keyboard can blink faster than the ESP state heartbeat.
        # Visualize their latest requested state at 60 Hz. In the manual
        # mode prefer confirmed status; fog remains confirmed in every mode.
        show=self.d.show
        fast_visual=(show.mode in ("Musica","Automatico","Effetto","Timeline") or
                     show.flash_active or show.strobe or bool(show.held))
        preview=bool(fast_visual and now-self.d.display_at<.12)
        relay_display=self.d.display_relay_mask if preview and a.online and a.armed else a.mask
        mobile_display=self.d.display_mobile_mask if preview and b.online and b.armed else b.mask
        self.stage.mask=logical(relay_display,self.p["patch"]);self.stage.online=a.online
        self.stage.order=self.p["order"];self.stage.names=self.p["names"];self.stage.groups=self.p["groups"]
        self.stage.mobile_on=bool(mobile_display&1);self.stage.mobile_online=b.online
        self.stage.mobile_extra_on=bool(mobile_display&2);self.stage.fog_on=bool(a.mask&64);self.stage.fog_online=a.online
        self.stage.command_preview=preview
        self.stage_sync.setText("Luci: comandi in tempo reale" if preview else "Luci: conferma ESP32")
        self.stage.view=self.p["view"];self.stage.map_side=self.p["map_side"]
        if self.current==0:self.stage.update()
        mode=self.d.show.mode
        if mode=="Effetto":mode=self.p["effect"]
        elif mode=="Automatico":mode="Auto · "+(self.d.show.auto_section or "In ascolto")
        self.stage_mode.setText(mode);self.mode_badge.setText("DEMO" if self.d.demo else "LIVE")
        pending=any(s.online and not s.armed for s in states.values())
        self.arm_btn.setText("Abilita uscite" if pending or not any(s.online for s in states.values()) else "Uscite abilitate")
        self.arm_btn.setEnabled(pending and not any(s.ota for s in states.values()))
        self.side_status.setText("Simulazione locale" if self.d.demo else "Rete locale")
        for r,l in self.device_labels.items():
            l.setText(self.device_text(r));self.pilots[r].online=states[r].online
            self.pilots[r].color=self.colors[4];self.pilots[r].update()
        f=self.d.audio.frame;fresh=now-f.at<.3
        self.scope.frame=f;self.detail_scope.frame=f
        if self.current==0:self.scope.update()
        elif self.current==2:self.detail_scope.update()
        bpm=f"{f.bpm:.0f} BPM" if fresh and f.bpm else "BPM —"
        self.beat_text.setText(("●  " if now-f.last_beat<.12 else "")+bpm)
        self.classic_meter.setText("   ".join(f"{n} {round(v*100) if fresh else 0}%" for n,v in zip(("SUB","KICK","MID","VOC","UPR","AIR"),f.six)))
        self.voice_stats.setText(f"Voce / melodia: {round(f.vocal*100) if fresh else 0}% · accenti {f.accents if fresh else 0}" + ("  ●" if fresh and now-f.last_accent<.18 else ""))
        self.auto_cue.setText((f"AUTO rileva: {f.music_style} · drop {f.drops} · punti forti {f.highlights}" +
                               ("  ● DROP" if now-f.last_drop<.9 else "")) if fresh else "AUTO · in attesa dell'audio")
        self.audio_stats.setText(self.d.audio.error or (f"{self.d.audio.source_name}  ·  {bpm}  ·  "
            f"{f.beats} battiti  ·  B / M / A  {' / '.join(str(round(x*100)) for x in f.bands)}%  ·  "
            f"blocchi persi PC {self.d.audio.dropped} / ESP {a.lost+b.lost}" if fresh else "In attesa di audio"))
        for i,button in self.lamp_buttons.items():
            button.setChecked(bool(self.stage.mask&(1<<i)));button.setText(f"{self.p['names'][i]}   [{i+4}]");button.setEnabled(a.armed)
        self.extra_button.setChecked(bool(relay_display&128));self.extra_button.setEnabled(a.armed)
        self.mobile_extra_button.setChecked(bool(mobile_display&2));self.mobile_extra_button.setEnabled(b.armed)
        self.mobile_extra_status.setChecked(bool(mobile_display&2));self.mobile_extra_status.setEnabled(b.armed)
        self.mobile_extra_status.setText(self.p["names"][8]+(" · ON" if mobile_display&2 else " · OFF"))
        self.mobile_extra_button.setText(self.p["names"][8])
        self.fog_status.setText(self.p["names"][6]+(" · ATTIVO" if a.mask&64 else " · FERMO"))
        if hasattr(self,"fog_music_status"):
            self.fog_music_status.setText("Fumo AUTO musica · "+self.d.music_fog_state)
        if hasattr(self,"fog_preview"):
            self.fog_preview.label=self.p["names"][6]
            self.fog_preview.active=bool(a.mask&64)
            self.fog_preview.online=bool(a.online)
            self.fog_preview.mode=("Erogazione in corso" if a.mask&64 else
                                   f"Pausa · {a.remaining/1000:.1f} s" if a.remaining and self.d.rules else
                                   "Pronta" if a.armed else "Uscite disabilitate" if a.online else "Scheda offline")
            if self.current==5:self.fog_preview.update()
        self.mobile_lamps.setText("Mobile    "+("●   "*4 if mobile_display&1 else "○   "*4)+("   ·   Offline" if not b.online else ""));self.mobile_lamps.setEnabled(b.armed and b.group)
        self.group_button.setEnabled(b.armed and b.group);self.group_button.setChecked(bool(mobile_display&1))
        self.extra_button.setText(self.p["names"][7]);self.fog_title.setText(self.p["names"][6])
        self.fog_state.setText("Offline" if not a.online else "Attiva le uscite" if not a.armed else
                "FUMO ATTIVO" if a.mask&64 else
                f"Pausa · {a.remaining/1000:.1f} s" if a.remaining and self.d.rules else
                "Fermo" if not (self.d.rules or self.d.continuous or self.d.awaiting_fog_config) else "Pronto")
        self.fog_limits.setText(f"ESP-CUCINA: {a.fogmax/1000:g} s erogazione · {a.pause/1000:g} s pausa impostati sulla scheda.")
        self.fog_effective.setText((f"Automatico: {self.p['fog_ms']/1000:g} s di fumo, poi {self.p['interval']} s di pausa" +
            (" · applicazione tempi su ESP-CUCINA…" if self.d.awaiting_fog_config else "")) if self.p["fog_rule"]!="Manuale" else
            ("Manuale diretto: ON fino a SPEGNI (uscita CH7)." if self.d.continuous else "Manuale: premi ACCENDI per avviare."))
        on=max(100,self.p["strobe_step"])
        off=max(100,self.p["strobe_off"],round(20+max(a.gap,b.gap if b.online and b.group and self.p["group_fx"] else 0)),334-on)
        self.strobe_effective.setText(f"Richiesti: {self.p['strobe_step']} ms ON / {self.p['strobe_off']} ms OFF  ·  "
                                      f"limiti attuali scheda: ≥{a.gap} ms per riaccensione. La dashboard mostra i comandi rapidi, non una conferma fisica di ogni lampo.")
        if a.mask&64:
            self.fog_progress.setRange(0,0);self.fog_progress.setFormat("Erogazione")
        elif self.d.rules or self.d.continuous:
            left=max(0.,a.remaining/1000,self.d.next_fog-now if self.d.rules and self.p["fog_rule"]=="Intervallo" else 0.)
            total=max(1.,a.pause/1000,self.p["interval"] if self.d.rules and self.p["fog_rule"]=="Intervallo" else 0.)
            self.fog_progress.setRange(0,1000);self.fog_progress.setValue(round(1000*max(0.,1-left/total)));self.fog_progress.setFormat(f"Pausa · {left:.1f} s" if left else "Pronta")
        else:
            self.fog_progress.setRange(0,1000);self.fog_progress.setValue(0);self.fog_progress.setFormat("Fermo")
        self.fog_request.setText("MANUALE ATTIVO" if self.d.continuous else "AUTOMATICO ATTIVO" if self.d.rules else "FERMO")
        self.fog_manual_on.setEnabled(a.armed and not self.d.continuous)
        self.fog_auto_on.setEnabled(a.armed and not self.d.rules)
        if now>=self.note_until:self.message.setText(self.d.status)
    def tick(self):
        self.d.tick()
        self.device_page.refresh()
        for future,callback in self.tasks[:]:
            if future.done():
                self.tasks.remove((future,callback))
                try:val=future.result();err=None
                except BaseException as e:val=None;err=e
                callback(val,err)
        now=time.monotonic()
        # 60 Hz indicator refresh; the stage uses confirmed ESP snapshots.
        if now-self.render_time>=1/60:self.paint_status();self.render_time=now
    def arming(self):self.clear_held();self.d.arm()
    def off(self):
        self.d.off();self.note("TUTTO OFF · disarmo richiesto a entrambe le schede.")
    def ready(self):
        if self.d.control():return True
        self.note("Abilita le uscite di ESP-CUCINA per comandare le sei luci.");return False
    def stop_show(self):
        self.clear_held()
        self.d.show.select("Manuale",time.monotonic());self.d.show.group=False;self.d.tick()
    def play_mode(self,mode):
        if not (self.d.control() or (mode in ("Musica","Automatico") and self.d.link.states["audio"].armed and self.d.link.states["audio"].group)):
            self.note("Abilita le uscite prima di avviare lo show.");return
        self.clear_held();self.d.show.select(mode,time.monotonic());self.d.tick()
    def manual(self,mask):
        if not self.ready():return
        if self.d.show.mode!="Manuale":self.stop_show()
        self.d.show.base=mask;self.d.tick()
    def toggle_lamp(self,i):
        if not self.ready():return
        current=self.d.show.base if self.d.show.mode=="Manuale" else self.d.capture()["mask"]
        self.manual(current^(1<<i))
    def group_on(self,g,on):
        m=sum(1<<i for i,n in enumerate(self.p["groups"]) if n==g)
        curr=self.d.show.base if self.d.show.mode=="Manuale" else self.d.capture()["mask"]
        self.manual((curr|m) if on else (curr&~m))
    def manual_all(self,on):
        """Selective ALL on/off for lights; the separate emergency OFF always cuts everything."""
        if on and not self.ready():return
        if self.d.show.mode!="Manuale":self.stop_show()
        self.d.show.base=63 if on else 0
        audio_armed=self.d.link.states["audio"].armed
        if self.p.get("all_extra",True):self.d.show.extra=bool(on)
        if self.p.get("all_group",True):self.d.show.group=bool(on and audio_armed)
        if self.p.get("all_mobile_extra",False):self.d.show.mobile_extra=bool(on and audio_armed)
        self.d.tick()
    def rename_extra(self,name):
        name=str(name).strip()[:40] or "Uscita extra"
        self.p["names"][7]=name
        for attr in ("extra_button","extra_name_setting"):
            if hasattr(self,attr):
                field=getattr(self,attr)
                if isinstance(field,QLineEdit):
                    if field.text()!=name:field.setText(name)
                else:field.setText(name)
        if hasattr(self,"extra_name") and self.extra_name.text()!=name:self.extra_name.setText(name)
        if hasattr(self,"quick_bits") and len(self.quick_bits)>=8:self.quick_bits[7].setText(name)
        from .widgets import Switch
        for control in self.findChildren(Switch):
            if control.property("nexus_extra_dynamic"):
                current=control.text()
                if current.startswith("Includi "):
                    control.setText(("Includi " + name + (" negli effetti" if current.endswith(" negli effetti") else "")))
                    control.update()
        if hasattr(self,"timeline"):
            self.timeline.setHorizontalHeaderLabels(["Durata (ms)"]+self.p["names"][:6]+["Mobile 4L",name,self.p["names"][8]])
        self.save()
    def rename_mobile_extra(self,name):
        name=str(name).strip()[:40] or "Uscita mobile"
        self.p["names"][8]=name
        for attr in ("mobile_extra_button","mobile_extra_status","mobile_extra_name_setting","mobile_extra_name"):
            if hasattr(self,attr):
                field=getattr(self,attr)
                if isinstance(field,QLineEdit):
                    if field.text()!=name:field.setText(name)
                else:field.setText(name)
        if hasattr(self,"quick_bits") and len(self.quick_bits)>=9:self.quick_bits[8].setText(name)
        from .widgets import Switch
        for control in self.findChildren(Switch):
            if control.property("nexus_mobile_extra_dynamic"):
                current=control.text()
                if current.startswith("Includi "):
                    control.setText("Includi "+name+(" negli effetti" if current.endswith(" negli effetti") else ""))
        if hasattr(self,"timeline"):
            self.timeline.setHorizontalHeaderLabels(["Durata (ms)"]+self.p["names"][:6]+["Mobile 4L",self.p["names"][7],name])
        self.save()
    def toggle_mobile_extra(self):
        if self.d.link.states["audio"].armed:
            self.d.show.mobile_extra=not self.d.show.mobile_extra;self.d.tick()
    def toggle_extra(self):
        if self.ready():
            self.d.show.extra=not self.d.show.extra;self.d.tick()
    def toggle_group(self):
        s=self.d.link.states["audio"]
        if s.armed and s.group:self.d.show.group=not self.d.show.group;self.d.tick()
    def strobe(self,on):
        if on and not self.ready():return
        if on:self.d.show.strobe_at=time.monotonic()
        self.d.show.strobe=on;self.d.tick()
    def effect(self,name):
        self.setopt("effect",name);self.play_mode("Effetto")
    def stop_fog(self):
        self.d.continuous=False;self.d.enable_rules(False);self.d.link.request("relay",Op.FOGSTOP);self.d.tick()
    def start_auto_fog(self):
        if not self.ready():return
        self.d.continuous=False
        self.d.start_auto_fog();self.d.tick()
        self.note("Ciclo automatico: tempi richiesti applicati alla scheda prima di partire.")
    def start_continuous(self):
        if not self.ready():return
        if not self.p.get("fog_remote_confirmed",False):
            answer=self.ask("Il relè CH7 aziona SOLO il comando remoto del fumo (NON la presa di alimentazione)? "
                            "Confermi il collegamento prima dell'accensione manuale continua?")
            if not answer:return
            self.setopt("fog_remote_confirmed",True)
        self.d.enable_rules(False);self.d.continuous=True
        self.d.link.request("relay",Op.FOGHOLD,b"\x01");self.d.tick()
    def fire_fog(self):
        self.d.continuous=False
        if not self.ready():return
        s=self.d.link.states["relay"];ms=self.p["fog_ms"]
        if ms>s.fogmax:self.note("L’impulso supera il massimo configurato sulla scheda.");return
        if s.remaining or s.mask&64:self.note("Attendi la fine dell’impulso e della pausa obbligatoria.");return
        if ms>1000 and not self.ask(f"Confermi un impulso di fumo di {ms/1000:g} secondi?"):return
        self.d.fog(ms,ms>1000)
    def sync_keys(self):
        # Send fast momentary mask first, ahead of rendering/effects.
        held=0
        for key in self.d.show.held:held|=self.d.show.key_mask(key,self.p)
        if self.d.show.mode=="Manuale":
            from .effects import physical
            full=11 in self.d.show.held
            self.d.link.publish_keys(physical(held,self.p["patch"])|
                (128 if full and self.p.get("all_extra",True) else 0))
            self.d.link.publish_mobile_keys(int(10 in self.d.show.held or
                (full and self.p.get("all_group",True))) |
                (2 if full and self.p.get("all_mobile_extra",False) else 0))
        self.d.tick()
    def clear_held(self):
        for key in tuple(self.d.show.held):self.d.show.release_key(key,self.p)
        self.d.show.strobe=False
        self.d.link.publish_keys(0);self.d.link.publish_mobile_keys(0)
        self.d.tick()
    def eventFilter(self,obj,e):
        kind=e.type()
        if kind in (QEvent.ApplicationDeactivate,QEvent.WindowDeactivate) and (obj is self or obj is QApplication.instance()):
            self.clear_held()
        if kind not in (QEvent.KeyPress,QEvent.KeyRelease):return False
        key=e.key();on=kind==QEvent.KeyPress
        if key==Qt.Key_F11 and on and not e.isAutoRepeat():
            self.showNormal() if self.isFullScreen() else self.showFullScreen();return True
        if key==Qt.Key_Escape and on and not e.isAutoRepeat():
            self.off();return QApplication.activeModalWidget() is None
        if key==Qt.Key_Space:num=0
        elif key in (Qt.Key_0,Qt.Key_M):num=10
        elif key==Qt.Key_A:num=11
        elif Qt.Key_1<=key<=Qt.Key_9:num=int(key)-int(Qt.Key_0)
        else:return False
        if not on and not e.isAutoRepeat():
            if num in self.d.show.held:self.d.show.release_key(num,self.p);self.sync_keys();return True
            if num==0 and self.d.show.strobe:self.strobe(False);return True
        if not self.isActiveWindow() or QApplication.activeModalWidget() or not self.p["keyboard"]:return False
        focus=QApplication.focusWidget()
        if isinstance(focus,(QLineEdit,QComboBox,QAbstractSpinBox,QTableWidget)) or (e.modifiers() & ~Qt.KeypadModifier)!=Qt.NoModifier:return False
        if e.isAutoRepeat():return True
        if on:
            if num==10:
                s=self.d.link.states["audio"]
                if not (s.armed and s.group):return True
            elif not self.ready():return True
            if num==0:self.strobe(True)
            else:
                if self.d.show.mode!="Manuale":self.stop_show()
                self.d.show.press_key(num,self.p);self.sync_keys()
        return True
    def patch_row(self,r):
        return (int(self.patch.item(r,0).text())-1,self.patch.item(r,1).text(),
                self.patch.cellWidget(r,2).value(),self.patch.cellWidget(r,3).value())
    def move_patch(self,direction):
        r=self.patch.currentRow();to=r+direction
        if r<0 or not 0<=to<6:return
        for rr,(i,n,p,g) in zip((r,to),(self.patch_row(to),self.patch_row(r))):
            self.patch.item(rr,0).setText(str(i+1));self.patch.item(rr,1).setText(n)
            self.patch.cellWidget(rr,2).setValue(p);self.patch.cellWidget(rr,3).setValue(g)
        self.patch.selectRow(to)
    def apply_patch(self):
        rows=[self.patch_row(r) for r in range(6)]
        if len({r[2] for r in rows})!=6:self.warn("Assegna ogni relè a una sola luce.");return
        self.d.off();self.p["order"]=[r[0] for r in rows]
        for i,n,p,g in rows:
            self.p["names"][i]=n.strip()[:40] or f"Luce {i+1}";self.p["patch"][i]=p-1;self.p["groups"][i]=g
        self.p["names"][6:]=[self.fog_name.text().strip()[:40] or "Macchina del fumo",
                             self.extra_name.text().strip()[:40] or "Uscita extra",
                             self.mobile_extra_name.text().strip()[:40] or "Uscita mobile"]
        self.rename_extra(self.p["names"][7]);self.rename_mobile_extra(self.p["names"][8]);self.reorder_lamps();self.save()
        for g,widgets in self.group_rows.items():
            for item in widgets:item.setVisible(g in self.p["groups"])
        self.note("Mappatura applicata. Uscite disarmate.")
    def reorder_lamps(self):
        grid=self.lamp_grid
        for b in self.lamp_buttons.values():grid.removeWidget(b)
        for pos,i in enumerate(self.p["order"]):grid.addWidget(self.lamp_buttons[i],pos%2+1,pos//2)
        for col,heading in self.lamp_headers.items():
            ids=self.p["order"][2*col:2*col+2];groups={self.p["groups"][i] for i in ids}
            heading.setText("Cassone "+str(next(iter(groups))) if len(groups)==1 else f"Luci {2*col+1}–{2*col+2}")
    def refresh_presets(self):
        self.scene_list.clear();self.scene_list.addItems(self.p["scenes"])
        self.show_list.clear();self.show_list.addItems(self.p["shows"])
        while self.quick.count():
            q=self.quick.takeAt(0)
            if q.widget():q.widget().deleteLater()
        names=list(self.p["scenes"])
        for n in names[:4]:self.quick.addWidget(btn(n,lambda n=n:self.recall(n)))
        self.quick.addWidget(btn("+ Salva scena",self.save_scene));self.quick.addStretch()
    def save_scene(self):
        # Un click cattura la maschera confermata. Nome progressivo univoco.
        names=self.p["scenes"];i=1
        while f"Scena {i}" in names:i+=1
        name=f"Scena {i}";names[name]=self.d.capture();self.refresh_presets();self.scene_list.setCurrentText(name)
        self.save();self.note(name+" salvata.")
    def delete_scene(self):
        name=self.scene_list.currentText()
        if name in self.p["scenes"] and self.ask(f"Eliminare {name}?"):
            del self.p["scenes"][name];self.refresh_presets();self.save()
    def recall(self,name):
        if name in self.p["scenes"] and self.ready():self.clear_held();self.d.scene(name)
    def add_step(self,ms=320,mask=0):
        r=self.timeline.rowCount()
        if r>=512:self.warn("Limite di 512 passi.");return
        self.timeline.insertRow(r);self.timeline.setCellWidget(r,0,pages.number(60,60000,ms))
        for i in range(9):
            item=QTableWidgetItem();item.setFlags(Qt.ItemIsSelectable|Qt.ItemIsEnabled|Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked if mask&(1<<i) else Qt.Unchecked);self.timeline.setItem(r,i+1,item)
    def remove_step(self):
        r=self.timeline.currentRow()
        if r>=0:self.timeline.removeRow(r)
    def steps(self):
        return [[self.timeline.cellWidget(r,0).value(),sum(1<<i for i in range(9)
                 if self.timeline.item(r,i+1).checkState()==Qt.Checked)] for r in range(self.timeline.rowCount())]
    def fill_steps(self,steps):
        self.timeline.setRowCount(0)
        for ms,m in steps:self.add_step(ms,m)
    def move_step(self,d):
        steps=self.steps();r=self.timeline.currentRow();to=r+d
        if r<0 or not 0<=to<len(steps):return
        steps[r],steps[to]=steps[to],steps[r];self.fill_steps(steps);self.timeline.selectRow(to)
    def save_show(self):
        steps=self.steps()
        if not steps:self.warn("Aggiungi almeno un passo.");return
        n,ok=QInputDialog.getText(self,"Salva timeline","Nome dello show",text=self.show_list.currentText())
        n=n.strip()[:48]
        if not ok or not n:return
        if n in self.p["shows"] and not self.ask("Sostituire la timeline esistente?"):return
        self.p["shows"][n]=steps;self.refresh_presets();self.show_list.setCurrentText(n);self.save()
    def load_show(self):
        n=self.show_list.currentText()
        if n in self.p["shows"]:self.fill_steps(self.p["shows"][n])
    def play_timeline(self):
        if self.ready() and self.steps():self.d.show.steps=self.steps();self.play_mode("Timeline")
    def export_profile(self):
        path,_=QFileDialog.getSaveFileName(self,"Esporta profilo","NEXUS-profilo.json","JSON (*.json)")
        if path:
            try:write_json(path,self.p);self.note("Profilo esportato.")
            except OSError as e:self.warn(str(e))
    def import_profile(self):
        path,_=QFileDialog.getOpenFileName(self,"Carica profilo","","JSON (*.json)")
        if not path:return
        try:obj=validate(json.loads(Path(path).read_text(encoding="utf-8")))
        except Exception as e:self.warn(str(e));return
        if self.tasks:self.warn("Attendi il completamento dell’operazione in corso.");return
        self.d.off();self.p.clear();self.p.update(obj);self.d.audio.params=dict(self.p["audio"])
        self.d.switch(self.d.demo);self.build();self.save();self.note("Profilo caricato.")
    def closeEvent(self,e):
        self.closing=True;self.timer.stop();self.d.close();self.flush();self.device_page.close_service()
        self.pool.shutdown(wait=False,cancel_futures=True);QApplication.instance().removeEventFilter(self)
        super().closeEvent(e)
