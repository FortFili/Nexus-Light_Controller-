from __future__ import annotations
import time
import os
import sys
import webbrowser
from pathlib import Path
from PySide6.QtWidgets import (QWidget,QVBoxLayout,QTabWidget,QComboBox,QLineEdit,QDoubleSpinBox,
                               QFileDialog,QMessageBox)
from .widgets import label,panel,row,btn,Switch
from .pages import body,number,combo
from .config import read_keys,write_json,KEYFILE
from .network import manual_ip
from .protocol import Op,LIMITS
from .provision import WifiSetup,ota_upload


class RoleBox(QComboBox):
    def __init__(self):
        super().__init__();self.addItem("ESP-CUCINA","relay");self.addItem("ESP-MOBILE","audio")
    def currentText(self):return self.currentData()
    def setCurrentText(self,text):
        i=self.findData(text)
        if i>=0:self.setCurrentIndex(i)
        else:super().setCurrentText(text)


class Devices(QWidget):
    def __init__(self,w):
        super().__init__();self.w=w;self.busy=False;self.waiting=None;self.uploading=False;self.loaded=None
        v=QVBoxLayout(self);v.setContentsMargins(0,0,0,0);tabs=QTabWidget();self.tabs=tabs;v.addWidget(tabs)
        pg,l=body();card,c=panel();self.mode=Switch("Modalità simulazione",w.d.demo,w.colors[4])
        self.mode.toggled.connect(w.switch_demo);c.addWidget(self.mode)
        self.key_label=label(self.key_status(),"muted")
        c.addLayout(row(btn("Importa abbinamento.json",self.import_keys),self.key_label,None))
        self.ips={};self.live_labels={}
        for r in ("relay","audio"):
            c.addWidget(label({"relay":"ESP-CUCINA","audio":"ESP-MOBILE"}[r],"h"));state=label("","muted");self.live_labels[r]=state;c.addWidget(state)
            ip=QLineEdit(w.p["ip"][r]);ip.setPlaceholderText(("Automatico · esp-cucina.local" if r=="relay" else "Automatico · esp-mobile.local"))
            self.ips[r]=ip;c.addLayout(row(label("IP manuale"),ip,
                btn("Abilita",lambda r=r:w.d.link.request(r,Op.ARM)),
                btn("Disarma",lambda r=r:w.d.link.request(r,Op.OFF))))
        c.addLayout(row(btn("Applica indirizzi",self.set_ips),btn("Rileva automaticamente",self.rediscover),None));l.addWidget(card);l.addStretch();tabs.addTab(pg,"Rete")
        pg,l=body();card,c=panel();c.addWidget(label("Configurazione Wi-Fi · senza Bluetooth","h"))
        self.prole=RoleBox();self.ssids=QComboBox();self.ssids.setEditable(True)
        self.ssids.setInsertPolicy(QComboBox.NoInsert);self.ssids.lineEdit().setPlaceholderText("Nome della rete Wi-Fi (SSID)")
        self.password=QLineEdit();self.password.setEchoMode(QLineEdit.Password);self.password.setPlaceholderText("Password della rete Wi-Fi")
        c.addWidget(label("1 · Scegli e collega la scheda","h"));c.addLayout(row(self.prole,btn("Attiva rete di configurazione",self.force_setup),None))
        self.ap_label=label("","muted");self.ap_label.setWordWrap(True);c.addWidget(self.ap_label)
        c.addLayout(row(btn("Mostra password AP",self.ap_password),btn("Apri Wi-Fi Windows",self.open_wifi),None))
        c.addWidget(label("2 · Seleziona la rete di destinazione","h"));c.addLayout(row(self.ssids,btn("Cerca reti",self.scan_networks)))
        c.addWidget(label("3 · Salva le credenziali","h"));c.addLayout(row(self.password,btn("Salva e connetti",self.join,"accent")))
        self.wifi_message=label("Configura una scheda alla volta. Il firmware ricorda fino a 10 reti, a partire dall’ultima configurata.","muted");self.wifi_message.setWordWrap(True);c.addWidget(self.wifi_message)
        c.addLayout(row(btn("Apri pagina della scheda",lambda:webbrowser.open("http://192.168.4.1/")),btn("Cancella password",self.password.clear),None))
        self.prole.currentTextChanged.connect(self.ap_text);self.ap_text()
        l.addWidget(card);l.addStretch();tabs.addTab(pg,"Configura Wi-Fi")
        pg,l=body();card,c=panel();self.role=RoleBox()
        c.addLayout(row(label("Scheda","h"),self.role,btn("Leggi configurazione",self.read_limits),None))
        self.low=Switch("Ingressi relè attivi a livello basso",True,w.colors[4]);c.addWidget(self.low)
        self.ext=Switch("Gruppo da 4 cablato a ESP-MOBILE",False,w.colors[4]);c.addWidget(self.ext)
        self.input=combo(("Disattivato","I²S · INMP441","Analogico · MAX9814"))
        c.addLayout(row(label("Microfono installato"),self.input,None))
        self.noise=label("","muted")
        c.addLayout(row(btn("Calibra rumore ambiente",lambda:w.d.link.request(self.role.currentText(),Op.CALIBRATE)),self.noise,None))
        self.hz=QDoubleSpinBox();self.hz.setDecimals(2);self.hz.setRange(.1,10);self.hz.setSingleStep(.1);self.hz.setSuffix(" commutazioni/s")
        self.lease=number(800,5000,1500," ms")
        c.addLayout(row(label("Limite per relè luce"),self.hz,label("Failsafe"),self.lease,None))
        self.fmax=number(200,5000,2000," ms");self.pause=number(5,180,30," s")
        c.addWidget(label("Limiti fisici della macchina del fumo","h"));c.addLayout(row(label("Massimo erogazione"),self.fmax,label("Pausa minima"),self.pause,None));c.addWidget(label("Impostare esclusivamente i tempi ammessi dal costruttore. Disarmare prima di scrivere.","muted"))
        c.addLayout(row(btn("Scrivi sulla scheda",self.apply,"accent"),None));l.addWidget(card)
        card,c=panel();c.addWidget(label("Manutenzione","h"));c.addLayout(row(btn("Aggiorna firmware OTA",self.ota),
                    btn("Forza configurazione Wi-Fi",self.reset),None))
        self.maint=label("","muted");self.maint.setWordWrap(True);c.addWidget(self.maint);l.addWidget(card);l.addStretch()
        tabs.addTab(pg,"Impostazioni schede")
        self.role.currentTextChanged.connect(self.read_limits);self.read_limits()
    def key_status(self):
        return "Chiavi delle due schede presenti" if self.w.d.keys else "Abbinamento da importare per l’impianto reale"
    def import_keys(self):
        path,_=QFileDialog.getOpenFileName(self,"Abbinamento","","JSON (*.json)")
        if not path:return
        try:
            d=read_keys(path);write_json(KEYFILE,d);self.w.d.keys=d;self.key_label.setText(self.key_status())
            if not self.w.d.demo:self.w.d.switch(False)
        except Exception as e:self.w.warn(str(e))
    def set_ips(self):
        try: ips={r:manual_ip(x.text()) for r,x in self.ips.items()}
        except ValueError as e:self.w.warn(str(e));return
        self.w.p["ip"]=ips;self.w.save()
        if not self.w.d.demo:self.w.d.switch(False)
    def rediscover(self):
        if self.busy or self.waiting or self.uploading:return
        for field in self.ips.values():field.clear()
        self.set_ips()
    def ap_text(self,*args):
        self.ap_label.setText(f"1. Collega il PC alla rete NEXUS-esp-{('cucina' if self.prole.currentText()=='relay' else 'mobile')} con la password AP (anche se Windows indica nessun Internet). 2. Inserisci il nome e la password della nuova rete. 3. Salva. Ripeti per l’altra scheda e ricollega il PC alla rete scelta. Se l’AP non compare, tieni BOOT premuto per 5 secondi a scheda già accesa, poi rilascia.")
    def ap_password(self):
        k=self.w.d.keys.get(self.prole.currentText())
        if not k:self.w.warn("Importa prima abbinamento.json.");return
        QMessageBox.information(self,"Password della rete SoftAP",k["ap"])
    def open_wifi(self):
        if sys.platform=="win32":
            try:os.startfile("ms-settings:network-wifi")
            except OSError:self.w.warn("Apri le impostazioni Wi-Fi di Windows.")
        else:self.w.warn("Apri le impostazioni Wi-Fi del sistema.")
    def force_setup(self):
        r=self.prole.currentText()
        if self.w.d.demo:self.wifi_message.setText("Configurazione simulata.");return
        if not self.w.d.link.states[r].online:
            self.wifi_message.setText("Scheda offline: tieni BOOT premuto per 5 secondi a scheda accesa, poi rilascia.");return
        if not self.w.ask(f"Disarmare e riavviare ESP-{'CUCINA' if r=='relay' else 'MOBILE'} in modalità configurazione Wi-Fi?"):return
        self.w.d.off();self.w.d.link.request(r,Op.RESET)
        self.wifi_message.setText(f"Richiesta inviata. Attendi la rete NEXUS-esp-{'cucina' if r=='relay' else 'mobile'} oppure usa BOOT se non compare.")
    def run_wifi(self,make,done):
        if self.busy:return
        self.busy=True
        def finish(result,error):
            self.busy=False
            if error:self.wifi_message.setText(str(error))
            else:done(result)
        self.w.background(make,finish)
    def setup_client(self):
        r=self.prole.currentText(); k=self.w.d.keys.get(r)
        if not k:self.w.warn("Importa prima abbinamento.json.");return None
        return WifiSetup(r,k["key"])
    def scan_networks(self):
        def done(names):
            previous=self.ssids.currentText();self.ssids.clear();self.ssids.addItems(names);self.ssids.setEditText(previous or (names[0] if names else ""));self.wifi_message.setText("Seleziona una rete o digita il nome manualmente.")
        if self.w.d.demo:done(["NEXUS Demo 2.4 GHz","Sala prove"]);return
        client=self.setup_client()
        if client:self.wifi_message.setText("Lettura reti Wi-Fi…");self.run_wifi(client.networks,done)
    def join(self):
        if self.busy:return
        ssid=self.ssids.currentText();pw=self.password.text()
        if not ssid:self.w.warn("Inserisci il nome della rete.");return
        if self.w.d.demo:self.wifi_message.setText("Configurazione simulata completata.");return
        client=self.setup_client()
        if client:
            self.w.d.off();self.wifi_message.setText("Connessione in corso… Non spegnere la scheda.")
            self.run_wifi(lambda:client.provision(ssid,pw),self.wifi_message.setText)
    def read_limits(self):
        r=self.role.currentText();s=self.w.d.link.states[r];self.loaded=r if s.online else None
        self.low.setChecked(s.low);self.ext.setChecked(s.group);self.ext.setEnabled(r=="audio")
        self.input.setCurrentIndex(s.mic);self.hz.setValue(1000/s.gap);self.fmax.setValue(s.fogmax)
        self.pause.setValue(s.pause//1000);self.lease.setValue(s.lease)
        self.fmax.setEnabled(r=="relay");self.pause.setEnabled(r=="relay")
    def apply(self):
        r=self.role.currentText();s=self.w.d.link.states[r]
        if not s.online or s.armed:self.w.warn("La scheda deve essere online e disarmata. Usa TUTTO OFF.");return
        if not self.w.d.demo and self.low.isChecked()!=s.low and not self.w.ask(
            "Invertire la polarità? Verifica il livello di riposo con i carichi scollegati."):return
        if r=="relay" and (self.pause.value()*1000<s.pause or self.fmax.value()>s.fogmax):
            if not self.w.ask("Confermi che i tempi richiesti sono ammessi dal manuale della macchina del fumo?"):return
        data=LIMITS.pack(int(self.low.isChecked())|(2 if r=="audio" and self.ext.isChecked() else 0),
                         self.input.currentIndex(),round(1000/self.hz.value()),self.fmax.value(),
                         self.pause.value()*1000,self.lease.value())
        self.w.d.link.request(r,Op.CONFIG,data)
    def reset(self):
        r=self.role.currentText()
        if not self.w.ask(f"Forzare la configurazione Wi-Fi su ESP-{'CUCINA' if r=='relay' else 'MOBILE'}?"):return
        if self.w.d.demo:self.maint.setText("Reset Wi-Fi simulato.");return
        self.w.d.off();self.w.d.link.request(r,Op.RESET)
    def ota(self):
        if self.waiting or self.uploading:return
        r=self.role.currentText();s=self.w.d.link.states[r]
        if not s.online:self.w.warn("Scheda offline.");return
        if self.w.d.demo:
            self.w.d.off();self.maint.setText("Aggiornamento simulato. Uscite disarmate.");return
        if r not in self.w.d.keys:self.w.warn("Importa l’abbinamento della scheda.");return
        path,_=QFileDialog.getOpenFileName(self,"Firmware per "+("ESP-CUCINA" if r=="relay" else "ESP-MOBILE"),"","Binario ESP32 (*.bin)")
        if not path or not self.w.ask(f"Disarmare le uscite e aggiornare ESP-{'CUCINA' if r=='relay' else 'MOBILE'}?"):return
        self.w.d.off();self.waiting=(r,s.ip,path,time.monotonic());self.w.d.link.request(r,Op.OTA)
        self.maint.setText("Apertura finestra OTA…")
    def refresh(self):
        now=time.monotonic()
        if now-getattr(self,"_last_refresh",0)>.10:
            self._last_refresh=now
            for r,x in self.live_labels.items():
                x.setText(self.w.device_text(r,True))
            role=self.role.currentText()
            s=self.w.d.link.states[role]
            self.noise.setText("Misura in corso…" if s.calibrating else f"Fondo misurato · {s.noise} / 32768")
            if self.w.d.link.states[role].online:
                if self.loaded!=role:self.read_limits()
            else:self.loaded=None
        for r,op,rc,msg in self.w.d.events:
            if op in (Op.CONFIG,Op.RESET,Op.OTA):self.maint.setText(msg)
            if self.waiting and r==self.waiting[0] and op==Op.OTA:
                _,ip,path,_=self.waiting;self.waiting=None
                if rc==0:
                    self.uploading=True;self.maint.setText("Trasferimento firmware…")
                    def done(value,error):
                        self.uploading=False;self.maint.setText(str(error or value))
                    self.w.background(lambda role=r,addr=ip,image=path:ota_upload(role,addr,self.w.d.keys[role],image),
                                      done)
        if self.waiting and time.monotonic()-self.waiting[3]>5:
            self.waiting=None;self.maint.setText("Conferma OTA scaduta.")
    def close_service(self):
        self.waiting=None

