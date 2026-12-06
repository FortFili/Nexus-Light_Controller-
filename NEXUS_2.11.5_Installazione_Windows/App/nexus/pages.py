from __future__ import annotations
import time
from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QHBoxLayout,QGridLayout,QComboBox,QSpinBox,
 QDoubleSpinBox,QLineEdit,QTableWidget,QTableWidgetItem,QHeaderView,QInputDialog,QMessageBox,
 QFileDialog,QTabWidget,QSlider,QAbstractItemView,QStackedWidget,QButtonGroup,QSizePolicy,QProgressBar)
from .widgets import label,panel,row,btn,Stage,Scope,Switch,StatusLight,LAMPS,FogMachineWidget
from .config import PARAMS,THEMES
from .effects import EFFECTS,REACTIONS,logical
from .protocol import Op


def body():
    w=QWidget();w.setObjectName("page");v=QVBoxLayout(w);v.setContentsMargins(2,2,4,8);v.setSpacing(12);return w,v


def combo(items,current=None):
    c=QComboBox();c.addItems(list(items))
    if current is not None:c.setCurrentText(str(current))
    return c


def number(lo,hi,value,suffix=""):
    w=QSpinBox();w.setRange(lo,hi);w.setValue(int(value));w.setSuffix(suffix);return w


REACTION_LABELS={"Sei bande classico":"Spettro musicale","Tutte sul beat":"Tutte a ritmo","Chase sul beat":"Luci in movimento","Bassi e alti":"Bassi e acuti","Casuale sul beat":"Ritmo casuale","Pattern per bande":"Gruppi a ritmo","Build-up / drop":"Crescita e drop","Voci e melodia":"Voce e ritmo"}
EFFECT_LABELS={"Chase":"Giro di luci","Strobo controllato":"Strobo","Respiro a gradini":"Respiro","Radar":"Radar","Doppio giro":"Doppio giro"}

def timing(c,title,spin,lo,hi):
    slider=QSlider(Qt.Horizontal);slider.setRange(lo,hi);slider.setValue(max(lo,min(hi,spin.value())))
    slider.valueChanged.connect(spin.setValue)
    def sync(n):
        slider.blockSignals(True);slider.setValue(max(lo,min(hi,n)));slider.blockSignals(False)
    spin.valueChanged.connect(sync);c.addLayout(row(label(title),None,spin));c.addWidget(slider);return slider

def participation(w,c):
    for key,title in (("group_fx","Includi le 4 luci del mobile"),
                      ("extra_fx",f"Includi {w.p['names'][7]}"),
                      ("mobile_extra_fx",f"Includi {w.p['names'][8]}")):
        sw=Switch(title,w.p[key],w.colors[4]);sw.toggled.connect(lambda n,k=key:w.setopt(k,n))
        if key=="all_extra":sw.setProperty("nexus_extra_dynamic",True)
        if key=="all_mobile_extra":sw.setProperty("nexus_mobile_extra_dynamic",True)
        c.addWidget(sw)
        # Synchronize controls across pages using the saved preference.
        sw.setProperty("nexus_option",key)
        if key=="extra_fx":sw.setProperty("nexus_extra_dynamic",True)
        if key=="mobile_extra_fx":sw.setProperty("nexus_mobile_extra_dynamic",True)

def table(rows,columns,labels):
    t=QTableWidget(rows,columns);t.setHorizontalHeaderLabels(labels);t.verticalHeader().hide()
    t.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch);t.setAlternatingRowColors(True)
    t.verticalHeader().setDefaultSectionSize(38);t.setSelectionBehavior(QAbstractItemView.SelectRows)
    return t


def dashboard(w):
    page,v=body();card,c=panel()
    w.stage=Stage(w.colors);w.stage.clicked.connect(w.toggle_lamp);w.stage.mobile_clicked.connect(w.toggle_group)
    w.stage.fog_clicked.connect(lambda:w.goto(5))
    w.stage_mode=label("Manuale","badge")
    w.stage_sync=label("Luci: conferma ESP32","muted")
    w.stage_sync.setToolTip("Gli effetti veloci visualizzano lo stato richiesto dal programma; il fumo e i dati dispositivi mostrano lo stato comunicato dagli ESP32.")
    views=QButtonGroup(page);views.setExclusive(True)
    for name in ("Palco","Pianta"):
        b=btn(name,lambda name=name:w.setopt("view",name),"segment");b.setCheckable(True);b.setChecked(w.p["view"]==name);views.addButton(b)
    c.addLayout(row(label("Luci appartamento","h"),None,*views.buttons(),w.stage_mode))
    c.addWidget(w.stage_sync)
    c.addWidget(label("Clicca una luce per accenderla o spegnerla. Tastiera: tieni premuto, rilascia per spegnere.","muted"));c.addWidget(w.stage)
    w.mobile_lamps=btn("Mobile · 4 luci",w.toggle_group)
    w.mobile_extra_status=btn(w.p['names'][8],w.toggle_mobile_extra)
    w.mobile_extra_status.setCheckable(True)
    w.fog_status=btn("Fumo · FERMO",lambda:w.goto(5));w.fog_status.setToolTip("Apri i controlli del fumo")
    c.addLayout(row(w.mobile_lamps,w.mobile_extra_status,w.fog_status))
    c.addLayout(row(btn("Manuale",w.stop_show),btn("AUTO musica",lambda:w.play_mode("Automatico"),"accent"),btn("Effetti",lambda:w.goto(3)),btn("Fumo",lambda:w.goto(5))))
    hint=label("Tieni premuto: 1–3 Cassoni · 4–9 Luci · 0/M Mobile · A Tutte · Spazio Strobo · Esc Spegni tutto","muted");hint.setWordWrap(True);c.addWidget(hint)
    v.addWidget(card,3)
    box,c=panel();w.beat_text=label("BPM —","badge");w.scope=Scope(w.colors)
    c.addLayout(row(label("Segnale audio","h"),None,w.beat_text));c.addWidget(w.scope)
    v.addWidget(box,2)
    h=QHBoxLayout();w.device_labels={};w.pilots={}
    for role in ("relay","audio"):
        box,c=panel();lamp=StatusLight(w.colors[4]);w.pilots[role]=lamp
        c.addLayout(row(label({"relay":"ESP-CUCINA","audio":"ESP-MOBILE"}[role],"h"),None,lamp));state=label("","muted");c.addWidget(state)
        w.device_labels[role]=state;h.addWidget(box)
    v.addLayout(h)
    box,c=panel();c.addWidget(label("Scene rapide","h"));w.quick=QHBoxLayout();c.addLayout(w.quick);v.addWidget(box)
    return page


def lights(w):
    page,v=body();tabs=QTabWidget();v.addWidget(tabs)
    manual,m=body();box,c=panel()
    c.addLayout(row(label("Luci cucina","h"),None,btn("Accendi tutte",lambda:w.manual_all(True)),btn("Spegni tutte",lambda:w.manual_all(False))))
    guide=label("Clicca per accendere o spegnere. I numeri sui pulsanti indicano i tasti momentanei.","muted");guide.setWordWrap(True);c.addWidget(guide)
    grid=QGridLayout();w.lamp_grid=grid;w.lamp_buttons={};w.lamp_headers={}
    for col in range(3):
        heading=label(f"Cassone {col+1}","h");heading.setAlignment(Qt.AlignCenter);grid.addWidget(heading,0,col);w.lamp_headers[col]=heading
    for pos,i in enumerate(w.p["order"]):
        b=btn(f"{w.p['names'][i]}   [{i+4}]",lambda i=i:w.toggle_lamp(i));b.setCheckable(True);b.setMinimumHeight(52)
        grid.addWidget(b,pos%2+1,pos//2);w.lamp_buttons[i]=b
    c.addLayout(grid);m.addWidget(box)
    from PySide6.QtWidgets import QCheckBox
    import random
    quick,q=panel();q.addWidget(label("Pattern rapido","h"))
    bits=[QCheckBox(n) for n in w.p["names"][:6]+["Mobile 4L",w.p["names"][7],w.p["names"][8]]]
    w.quick_bits=bits
    # 9 controls fit more reliably in two rows on common laptop screens.
    q.addLayout(row(*bits[:5]));q.addLayout(row(*bits[5:]))
    def apply():
        w.manual(sum(1<<i for i,b in enumerate(bits[:6]) if b.isChecked()))
        w.d.show.extra=bits[7].isChecked() and w.ready()
        w.d.show.group=bits[6].isChecked() and w.d.link.states["audio"].armed
        w.d.show.mobile_extra=bits[8].isChecked() and w.d.link.states["audio"].armed
        w.d.tick()
    def fill(rand):
        for b in bits:b.setChecked(bool(rand and random.getrandbits(1)))
        apply()
    q.addLayout(row(btn("Applica",apply),btn("Random",lambda:fill(True)),btn("Reset",lambda:fill(False)),None));m.addWidget(quick)
    box,c=panel();c.addWidget(label("Cassoni","h"))
    w.group_rows={}
    for g in range(1,7):
        widgets=(label("Cassone "+str(g)),btn("Accendi",lambda g=g:w.group_on(g,True)),btn("Spegni",lambda g=g:w.group_on(g,False)))
        c.addLayout(row(widgets[0],None,*widgets[1:]));w.group_rows[g]=widgets
        for item in widgets:item.setVisible(g in w.p["groups"])
    m.addWidget(box)
    box,c=panel();c.addWidget(label("Mobile e uscite indipendenti","h"))
    w.extra_button=btn(w.p["names"][7],w.toggle_extra);w.extra_button.setCheckable(True)
    w.mobile_extra_button=btn(w.p["names"][8],w.toggle_mobile_extra);w.mobile_extra_button.setCheckable(True)
    w.group_button=btn("Mobile · 4 luci insieme [0 / M]",w.toggle_group);w.group_button.setCheckable(True)
    for b in (w.group_button,w.extra_button,w.mobile_extra_button):b.setMinimumHeight(46)
    c.addLayout(row(w.group_button,w.extra_button,w.mobile_extra_button));m.addWidget(box)
    box,c=panel();c.addWidget(label("Partecipazione agli effetti","h"))
    for opt,title in (("group_fx","Includi il mobile negli effetti"),
                      ("extra_fx",f"Includi {w.p['names'][7]} negli effetti"),
                      ("mobile_extra_fx",f"Includi {w.p['names'][8]} negli effetti")):
        sw=Switch(title,w.p[opt],w.colors[4]);sw.toggled.connect(lambda on,k=opt:w.setopt(k,on));sw.setProperty("nexus_option",opt)
        if opt=="extra_fx":sw.setProperty("nexus_extra_dynamic",True)
        if opt=="mobile_extra_fx":sw.setProperty("nexus_mobile_extra_dynamic",True)
        c.addWidget(sw)
    m.addWidget(box);m.addStretch();tabs.addTab(manual,"Controllo luci")
    patch,p=body();box,c=panel();c.addWidget(label("Mappatura canali","h"))
    c.addWidget(label("Ordina le righe con le frecce. Ogni luce deve avere un relè distinto.","muted"))
    w.patch=table(6,4,["Luce","Nome","Relè fisico","Cassone"]);w.patch.setMinimumHeight(273)
    for rr,i in enumerate(w.p["order"]):
        ident=QTableWidgetItem(str(i+1));ident.setFlags(Qt.ItemIsSelectable|Qt.ItemIsEnabled)
        w.patch.setItem(rr,0,ident);w.patch.setItem(rr,1,QTableWidgetItem(w.p["names"][i]))
        w.patch.setCellWidget(rr,2,number(1,6,w.p["patch"][i]+1))
        w.patch.setCellWidget(rr,3,number(1,6,w.p["groups"][i]))
    c.addWidget(w.patch);w.fog_name=QLineEdit(w.p["names"][6]);w.extra_name=QLineEdit(w.p["names"][7])
    c.addWidget(label("Nomi delle uscite","h"))
    c.addLayout(row(label("CH7 · Macchina del fumo"),w.fog_name))
    c.addLayout(row(label("ESP-CUCINA · CH8 extra"),w.extra_name))
    w.mobile_extra_name=QLineEdit(w.p["names"][8])
    c.addLayout(row(label("ESP-MOBILE · CH2 extra"),w.mobile_extra_name))
    c.addLayout(row(btn("↑ Sposta",lambda:w.move_patch(-1)),btn("↓ Sposta",lambda:w.move_patch(1)),None,
                    btn("Applica mappatura",w.apply_patch,"accent")))
    p.addWidget(box);p.addStretch();tabs.addTab(patch,"Mappatura e ordine")
    return page


def audio_page(w):
    page,v=body();box,c=panel();c.addWidget(label("Sorgente audio","h"))
    w.source_box=QComboBox();w.load_sources()
    w.source_box.currentIndexChanged.connect(lambda _:w.setopt("source",w.source_box.currentData()))
    c.addWidget(w.source_box)
    c.addLayout(row(btn("Audio digitale / Pulse Music",lambda:w.source_box.setCurrentIndex(w.source_box.findData("pc:pulse")),"accent"),btn("Microfono PC",lambda:w.source_box.setCurrentIndex(w.source_box.findData("pc:default"))),btn("Aggiorna ingressi",w.scan_pc)))
    hint=label("Pulse Music: ascolta direttamente l’uscita audio predefinita di Windows (anche altre app); avvia la musica in Pulse e seleziona Segui il ritmo. In alternativa usa un microfono PC o ESP.","muted");hint.setWordWrap(True);c.addWidget(hint)
    w.classic_meter=label("","muted");c.addWidget(w.classic_meter)
    w.voice_stats=label("Voce / melodia —","muted");c.addWidget(w.voice_stats)
    w.auto_cue=label("AUTO · in attesa dell'audio","badge");c.addWidget(w.auto_cue)
    w.detail_scope=Scope(w.colors,True);c.addWidget(w.detail_scope)
    c.addWidget(label("Spettro  ·  Onda  ·  Flux e soglia (ambra)  ·  VU dBFS","muted"))
    w.audio_stats=label("In attesa","muted");c.addWidget(w.audio_stats);v.addWidget(box)
    box,c=panel();c.addWidget(label("Rilevamento e risposta","h"))
    choices=QComboBox()
    for name in REACTIONS:choices.addItem(REACTION_LABELS.get(name,name),name)
    choices.setCurrentIndex(max(0,choices.findData(w.p["reaction"])));choices.currentIndexChanged.connect(lambda _:w.setopt("reaction",choices.currentData()))
    c.addLayout(row(btn("AUTO · voce, ritmo e drop",lambda:w.play_mode("Automatico"),"accent"),btn("FERMA",w.stop_show,"off")))
    c.addWidget(label("AUTO sceglie da solo: voce, batteria, calma, pausa, attesa del drop e lampi a ritmo sul drop. Le parole esatte non sono riconosciute.","muted"));
    c.addWidget(label("Oppure scegli una reazione musicale specifica","muted"));c.addLayout(row(choices,btn("Avvia ritmo",lambda:w.play_mode("Musica"))))
    participation(w,c)
    advanced=QWidget();advanced.setVisible(False);grid=QGridLayout(advanced);grid.setContentsMargins(0,0,0,0)
    toggle=btn("Mostra regolazioni avanzate");toggle.setCheckable(True)
    def expand(on):
        advanced.setVisible(on);toggle.setText("Nascondi regolazioni avanzate" if on else "Mostra regolazioni avanzate")
    toggle.toggled.connect(expand);c.addWidget(toggle)
    for i,(key,(title,lo,hi,_,unit)) in enumerate(PARAMS.items()):
        s=QSlider(Qt.Horizontal);s.setRange(lo,hi);s.setValue(w.p["audio"][key])
        val=label(f"{s.value()} {unit}","muted")
        def changed(n,k=key,out=val,u=unit):
            out.setText(f"{n} {u}");w.p["audio"][k]=n;w.d.audio.params=dict(w.p["audio"]);w.save()
        s.valueChanged.connect(changed)
        r=(i//2)*2;col=(i%2)*2
        grid.addWidget(label(title),r,col);grid.addWidget(val,r,col+1,Qt.AlignRight);grid.addWidget(s,r+1,col,1,2)
    c.addWidget(advanced);v.addWidget(box);v.addStretch();return page


def effects(w):
    page,v=body()
    box,c=panel()
    c.addLayout(row(label("Effetti luce", "h"), None, btn("AUTO A RITMO",lambda:w.play_mode("Automatico"),"accent"),btn("FERMA",w.stop_show,"off")))
    helptext=label("Scegli un effetto: parte subito. Usa la barra Velocità per scegliere quanto dura ciascun passo.","muted")
    helptext.setWordWrap(True);c.addWidget(helptext)
    favorites=("Chase","Rimbalzo","Onda","Casuale","Strobo controllato","Riempimento","Specchio","Doppio giro","Battito doppio")
    grid=QGridLayout();grid.setSpacing(9)
    for i,name in enumerate(favorites):
        b=btn(EFFECT_LABELS.get(name,name),lambda name=name:w.effect(name));b.setMinimumHeight(51)
        grid.addWidget(b,i//3,i%3)
    c.addLayout(grid)
    more=QWidget();mg=QGridLayout(more);mg.setContentsMargins(0,0,0,0)
    extras=[name for name in EFFECTS if name not in favorites]
    for i,name in enumerate(extras):
        b=btn(EFFECT_LABELS.get(name,name),lambda name=name:w.effect(name));b.setMinimumHeight(43)
        mg.addWidget(b,i//3,i%3)
    more.setVisible(False)
    expand=btn("Mostra altri effetti");expand.setCheckable(True)
    expand.toggled.connect(lambda on:(more.setVisible(on),expand.setText("Nascondi altri effetti" if on else "Mostra altri effetti")))
    c.addWidget(expand);c.addWidget(more);v.addWidget(box)

    box,c=panel();c.addWidget(label("Velocità effetti", "h"))
    speed=number(60,60000,w.p["speed"]," ms")
    speed.valueChanged.connect(lambda n:w.setopt("speed",n))
    timing(c,"Durata di ogni passo",speed,60,3000)
    c.addWidget(label("Meno millisecondi = sequenze più rapide. Questa impostazione vale per gli effetti a passi.","muted"))
    v.addWidget(box)

    box,c=panel();c.addLayout(row(label("Strobo", "h"),None,btn("AVVIA STROBO",lambda:w.effect("Strobo controllato"),"accent"),btn("STOP",w.stop_show,"off")))
    info=label("Imposta separatamente il tempo in cui la luce rimane ACCESA e quello in cui rimane SPENTA.","muted")
    info.setWordWrap(True);c.addWidget(info)
    strobe=number(50,60000,w.p["strobe_step"]," ms")
    strobe.valueChanged.connect(lambda n:w.setopt("strobe_step",n));strobe.setProperty("nexus_timing","strobe_step")
    timing(c,"Tempo acceso (ON)",strobe,50,3000)
    off=number(50,60000,w.p["strobe_off"]," ms")
    off.valueChanged.connect(lambda n:w.setopt("strobe_off",n));off.setProperty("nexus_timing","strobe_off")
    timing(c,"Tempo spento (OFF)",off,50,3000)
    w.strobe_effective=label("", "muted");w.strobe_effective.setWordWrap(True);c.addWidget(w.strobe_effective)
    w.strobe_button=btn("TIENI PREMUTO · STROBO MOMENTANEO")
    w.strobe_button.pressed.connect(lambda:w.strobe(True));w.strobe_button.released.connect(lambda:w.strobe(False))
    c.addWidget(w.strobe_button)
    caution=label("La durata desiderata è salvata; il relè può non riuscire a seguire ogni lampo. La dashboard mostra lo stato confermato dagli ESP32.","muted")
    caution.setWordWrap(True);c.addWidget(caution)
    v.addWidget(box)
    box,c=panel();c.addWidget(label("Quali luci partecipano?", "h"));participation(w,c)
    c.addWidget(btn("Crea un effetto personale",lambda:(w.goto(4),w.scene_tabs.setCurrentIndex(1))))
    v.addWidget(box);v.addStretch();return page

def scenes(w):
    page,v=body();tabs=QTabWidget();v.addWidget(tabs)
    w.scene_tabs=tabs;sc,s=body();box,c=panel();w.scene_list=QComboBox();c.addWidget(label("Scene salvate","h"))
    helptext=label("Una SCENA è una fotografia delle luci accese: prepari le luci, premi Salva scena e poi Richiama per tornare alla stessa combinazione. Non è un effetto in movimento; per quello usa l’Editor timeline.","muted")
    helptext.setWordWrap(True);c.addWidget(helptext)
    c.addLayout(row(w.scene_list,btn("Richiama",lambda:w.recall(w.scene_list.currentText())),
                    btn("Elimina",w.delete_scene)))
    c.addLayout(row(btn("Salva scena attuale",w.save_scene,"accent"),None));s.addWidget(box);s.addStretch()
    tabs.addTab(sc,"Scene")
    tl,t=body();box,c=panel();c.addWidget(label("Effetto personale · nove tracce","h"))
    w.show_list=QComboBox();c.addLayout(row(w.show_list,btn("Carica",w.load_show),btn("Salva con nome",w.save_show)))
    w.timeline=table(0,10,["Durata (ms)"]+w.p["names"][:6]+["Mobile 4L",w.p["names"][7],w.p["names"][8]]);w.timeline.setMinimumHeight(226)
    c.addWidget(w.timeline);c.addWidget(btn("Azzera griglia",lambda:w.fill_steps([[320,0]])))
    for i in range(4):w.add_step(350,1<<i)
    c.addLayout(row(btn("+ Passo",lambda:w.add_step()),btn("− Passo",w.remove_step),btn("↑",lambda:w.move_step(-1)),btn("↓",lambda:w.move_step(1)),None))
    loop=Switch("Ripeti",w.p["loop"],w.colors[4]);loop.toggled.connect(lambda n:w.setopt("loop",n))
    c.addLayout(row(loop,None,btn("Riproduci",w.play_timeline,"accent"),btn("Ferma",w.stop_show)))
    t.addWidget(box);t.addStretch();tabs.addTab(tl,"Editor timeline");return page


def fog_page(w):
    page,v=body();box,c=panel()
    w.fog_title=label(w.p["names"][6],"h");c.addLayout(row(w.fog_title,None,label("CH7  ·  ESP-CUCINA","muted")))
    w.fog_preview=FogMachineWidget(w.colors);c.addWidget(w.fog_preview)
    w.fog_request=label("FERMO","badge");w.fog_state=label("Fermo","title")
    c.addLayout(row(w.fog_state,None,w.fog_request))
    c.addWidget(label("MANUALE: il comando rimane acceso fino a SPEGNI. AUTOMATICO: scegli durata del fumo e pausa. In AUTO musica puoi anche attivare il fumo sui drop dalle Impostazioni.","muted"))
    mode_row=QButtonGroup(page);mode_row.setExclusive(True)
    manual=btn("MANUALE",kind="segment");automatic=btn("AUTOMATICO",kind="segment")
    for i,b in enumerate((manual,automatic)):
        b.setCheckable(True);b.setMinimumHeight(48);mode_row.addButton(b,i)
    c.addLayout(row(manual,automatic))

    stack=QStackedWidget()
    # Prevent old stretch from creating a huge empty dark panel.
    stack.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Fixed)
    c.addWidget(stack)
    manual_page,m=body();m.setSpacing(12)
    m.addWidget(label("Comando diretto", "h"))
    manual_help=label("ACCENDI mantiene attiva l’uscita CH7 fino a SPEGNI. Da usare solo se CH7 è collegato al comando remoto della macchina, non alla presa di alimentazione.","muted")
    manual_help.setWordWrap(True);m.addWidget(manual_help)
    w.fog_manual_on=btn("ACCENDI FUMO",w.start_continuous,"accent")
    manual_off=btn("SPEGNI FUMO",w.stop_fog,"off")
    for b in (w.fog_manual_on,manual_off):b.setMinimumHeight(62);b.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Fixed)
    m.addLayout(row(w.fog_manual_on,manual_off))
    manual_notice=label("L’arresto di emergenza e lo spegnimento per perdita della connessione rimangono prioritari.","muted")
    manual_notice.setWordWrap(True);m.addWidget(manual_notice)
    stack.addWidget(manual_page)

    auto_page,a=body();a.setSpacing(12)
    a.addWidget(label("Ciclo automatico", "h"))
    a.addWidget(label("Scegli i due tempi. Il ciclo ripete: FUMO → PAUSA → FUMO.","muted"))
    w.fog_duration=QDoubleSpinBox();w.fog_duration.setRange(.2,5)
    w.fog_duration.setDecimals(1);w.fog_duration.setSingleStep(.1);w.fog_duration.setSuffix(" s")
    w.fog_duration.setValue(w.p["fog_ms"]/1000)
    dur_slider=QSlider(Qt.Horizontal);dur_slider.setRange(2,50);dur_slider.setValue(int(round(w.fog_duration.value()*10)))
    dur_slider.valueChanged.connect(lambda n:w.fog_duration.setValue(n/10))
    def duration_changed(value):
        dur_slider.blockSignals(True);dur_slider.setValue(round(value*10));dur_slider.blockSignals(False)
        w.setopt("fog_ms",round(value*1000));update_cycle()
    w.fog_duration.valueChanged.connect(duration_changed)
    a.addLayout(row(label("Tempo di erogazione"),None,w.fog_duration));a.addWidget(dur_slider)

    interval=number(5,180,w.p["interval"]," s");w.fog_interval=interval
    pause_slider=QSlider(Qt.Horizontal);pause_slider.setRange(5,180);pause_slider.setValue(min(180,interval.value()))
    pause_slider.valueChanged.connect(interval.setValue)
    def pause_changed(value):
        pause_slider.blockSignals(True);pause_slider.setValue(min(180,value));pause_slider.blockSignals(False)
        w.setopt("interval",value);update_cycle()
    interval.valueChanged.connect(pause_changed)
    a.addLayout(row(label("Tempo di pausa"),None,interval));a.addWidget(pause_slider)
    cycle=label("", "badge");a.addWidget(cycle)
    def update_cycle():cycle.setText(f"{w.fog_duration.value():g} s FUMO    →    {interval.value()} s PAUSA    →    RIPETI")
    update_cycle()
    w.fog_auto_on=btn("AVVIA AUTOMATICO",w.start_auto_fog,"accent")
    auto_off=btn("FERMA AUTOMATICO",w.stop_fog,"off")
    for b in (w.fog_auto_on,auto_off):b.setMinimumHeight(55);b.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Fixed)
    a.addLayout(row(w.fog_auto_on,auto_off))
    a.addWidget(label("I due tempi vengono inviati a ESP-CUCINA all’avvio del ciclo.","muted"))
    stack.addWidget(auto_page)
    def select_mode(i):
        w.stop_fog()
        stack.setCurrentIndex(i)
        w.setopt("fog_rule","Manuale" if i==0 else "Intervallo")
        stack.setFixedHeight(240 if i==0 else 400)
    initial=int(w.p["fog_rule"]!="Manuale")
    mode_row.button(initial).setChecked(True);stack.setCurrentIndex(initial)
    stack.setFixedHeight(240 if initial==0 else 400)
    mode_row.idClicked.connect(select_mode)
    v.addWidget(box)

    box,c=panel();c.addWidget(label("Stato della macchina", "h"))
    w.fog_progress=QProgressBar();w.fog_progress.setRange(0,1000);w.fog_progress.setFormat("Fermo")
    w.fog_progress.setMinimumHeight(23);c.addWidget(w.fog_progress)
    w.fog_effective=label("", "badge");w.fog_effective.setWordWrap(True);c.addWidget(w.fog_effective)
    w.fog_limits=label("", "muted");w.fog_limits.setWordWrap(True);c.addWidget(w.fog_limits)
    c.addWidget(btn("Configurazione avanzata ESP-CUCINA",lambda:(w.goto(6),w.device_page.tabs.setCurrentIndex(2),w.device_page.role.setCurrentText("relay"),w.device_page.read_limits())))
    v.addWidget(box);v.addStretch();return page

def settings(w):
    page,v=body()
    tabs=QTabWidget();v.addWidget(tabs)
    main,m=body();box,c=panel();c.addWidget(label("Aspetto", "h"))
    themes=combo(THEMES,w.p["theme"]);themes.currentTextChanged.connect(w.change_theme)
    c.addLayout(row(label("Tema grafico"),None,themes))
    side=combo(("Destra","Sinistra","Di fronte"),w.p["map_side"])
    side.currentTextChanged.connect(lambda s:w.setopt("map_side",s))
    c.addLayout(row(label("Posizione del mobile nella piantina"),None,side))
    c.addWidget(label("Le impostazioni vengono salvate automaticamente.","muted"));m.addWidget(box)
    box,c=panel();c.addWidget(label("Tastiera", "h"))
    key=Switch("Abilita i comandi da tastiera",w.p["keyboard"],w.colors[4])
    def keyboard(x):w.setopt("keyboard",x);w.clear_held()
    key.toggled.connect(keyboard);c.addWidget(key)
    tip=label("1–3: cassoni · 4–9: luci · 0/M: mobile · A: tutte · Spazio: strobo · Esc: TUTTO OFF.","muted")
    tip.setWordWrap(True);c.addWidget(tip)
    c.addWidget(label("Premi = ACCESO · Rilascia = SPENTO. Il tasto A non mantiene attive le luci quando lo rilasci.","muted"))
    m.addWidget(box)
    box,c=panel();c.addWidget(label("Tasto A e Accendi tutte", "h"))
    for key,text in (("all_group","Includi le quattro luci del mobile"),
                     ("all_extra",f"Includi {w.p['names'][7]}"),
                     ("all_mobile_extra",f"Includi {w.p['names'][8]}")):
        sw=Switch(text,w.p[key],w.colors[4]);sw.toggled.connect(lambda n,k=key:w.setopt(k,n))
        if key=="all_extra":sw.setProperty("nexus_extra_dynamic",True)
        if key=="all_mobile_extra":sw.setProperty("nexus_mobile_extra_dynamic",True)
        c.addWidget(sw)
    c.addWidget(label("Valgono per A e per Accendi tutte / Spegni tutte luci. TUTTO OFF disattiva comunque TUTTE le uscite, fumo compreso.","muted"))
    m.addWidget(box)
    box,c=panel();c.addWidget(label("Nome uscita extra", "h"))
    w.extra_name_setting=QLineEdit(w.p["names"][7]);w.extra_name_setting.setMaxLength(40)
    w.extra_name_setting.setPlaceholderText("Esempio: Luce ingresso")
    w.extra_name_setting.editingFinished.connect(lambda:w.rename_extra(w.extra_name_setting.text()))
    c.addWidget(w.extra_name_setting)
    c.addWidget(label("Il nome compare ovunque: Luci, Effetti, Scene e controlli rapidi.","muted"))
    w.mobile_extra_name_setting=QLineEdit(w.p["names"][8]);w.mobile_extra_name_setting.setMaxLength(40)
    w.mobile_extra_name_setting.setPlaceholderText("Esempio: Luce tavolo")
    w.mobile_extra_name_setting.editingFinished.connect(lambda:w.rename_mobile_extra(w.mobile_extra_name_setting.text()))
    c.addLayout(row(label("ESP-MOBILE · uscita CH2"),w.mobile_extra_name_setting))
    m.addWidget(box);m.addStretch();tabs.addTab(main,"Generali")

    fx,f=body();box,c=panel();c.addWidget(label("Automatico musicale", "h"))
    flash=Switch("Lampi intensi durante i drop (AUTO)",w.p["drop_flash"],w.colors[4]);flash.toggled.connect(lambda n:w.setopt("drop_flash",n));c.addWidget(flash)
    highlight=Switch("Lampi anche nei momenti musicali più forti",w.p.get("highlight_flash",False),w.colors[4])
    highlight.toggled.connect(lambda n:w.setopt("highlight_flash",n));c.addWidget(highlight)
    duration=number(400,2400,w.p["drop_duration"]," ms");duration.valueChanged.connect(lambda n:w.setopt("drop_duration",n))
    timing(c,"Durata della sezione drop",duration,400,2400)
    drop_ms=number(100,1000,w.p["drop_pulse_ms"]," ms")
    drop_ms.valueChanged.connect(lambda n:w.setopt("drop_pulse_ms",n))
    timing(c,"Suddivisione lampi sul drop",drop_ms,100,1000)
    c.addWidget(label("In AUTO non devi scegliere gli effetti: il programma decide in base al segnale audio.","muted"));f.addWidget(box)
    box,c=panel();c.addWidget(label("Uscite coinvolte", "h"))
    group=Switch("Fai seguire il ritmo anche alle 4 luci del mobile",w.p["group_music"],w.colors[4]);group.toggled.connect(lambda n:w.setopt("group_music",n));c.addWidget(group)
    duration_group=number(70,800,w.p["mobile_pulse_ms"]," ms")
    duration_group.valueChanged.connect(lambda n:w.setopt("mobile_pulse_ms",n))
    timing(c,"Durata del lampo del mobile",duration_group,70,600)
    participation(w,c)
    f.addWidget(box)
    box,c=panel();c.addWidget(label("Strobo manuale", "h"))
    step=number(50,60000,w.p["strobe_step"]," ms");step.valueChanged.connect(lambda n:w.setopt("strobe_step",n));step.setProperty("nexus_timing","strobe_step")
    off=number(50,60000,w.p["strobe_off"]," ms");off.valueChanged.connect(lambda n:w.setopt("strobe_off",n));off.setProperty("nexus_timing","strobe_off")
    timing(c,"Acceso (ON)",step,50,3000);timing(c,"Spento (OFF)",off,50,3000)
    c.addWidget(label("Sono tempi richiesti. La velocità effettiva dipende dalla configurazione delle schede.","muted"));f.addWidget(box)
    f.addStretch();tabs.addTab(fx,"Musica ed effetti")

    profile,p=body();box,c=panel();c.addWidget(label("Profili", "h"))
    c.addWidget(label("Salva o recupera il nome delle luci, le scene, gli effetti e la configurazione.","muted"))
    c.addLayout(row(btn("Esporta profilo",w.export_profile),btn("Importa profilo",w.import_profile),None))
    p.addWidget(box)
    box,c=panel();c.addWidget(label("Macchina del fumo", "h"))
    c.addWidget(label("Il comando manuale diretto è disponibile solo per il contatto remoto della macchina del fumo.","muted"))
    certified=Switch("CH7 collegato al contatto remoto (NON all’alimentazione)",w.p.get("fog_remote_confirmed",False),w.colors[4])
    certified.toggled.connect(lambda n:w.setopt("fog_remote_confirmed",n));c.addWidget(certified)
    fogmusic=Switch("Fumo nei drop e nei momenti salienti (AUTO)",w.p.get("fog_music",False),w.colors[4])
    fogmusic.toggled.connect(lambda n:w.setopt("fog_music",n));c.addWidget(fogmusic)
    w.fog_music_status=label("Stato fumo musicale: in attesa", "badge")
    w.fog_music_status.setWordWrap(True)
    c.addWidget(w.fog_music_status)
    foglen=combo(("Corta","Lunga"),w.p.get("fog_music_length","Corta"))
    foglen.currentTextChanged.connect(lambda s:w.setopt("fog_music_length",s))
    c.addLayout(row(label("Durata erogazione AUTO musica"),None,foglen))
    info=label("In AUTO musica NEXUS usa impulsi indipendenti dal timer classico: sui drop e sui punti forti può erogare in modo corto o lungo, secondo questa scelta.","muted")
    info.setWordWrap(True);c.addWidget(info)
    p.addWidget(box);p.addStretch();tabs.addTab(profile,"Profili e fumo")
    return page
