from __future__ import annotations
import hashlib
import secrets
import socket
import time
from pathlib import Path
from urllib.request import build_opener, ProxyHandler, HTTPRedirectHandler, Request
from urllib.parse import urlencode
from urllib.error import HTTPError, URLError
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from .protocol import ROLES, derive, PUBLIC_ROLES, firmware_markers

AP_URL = "http://192.168.4.1"

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None

class WifiSetup:
    def __init__(self,role,root,base=AP_URL):
        if role not in ROLES: raise ValueError("Ruolo non valido.")
        self.role=role; self.root=root; self.base=base
        self.opener=build_opener(ProxyHandler({}),NoRedirect())
    def request(self,path,data=None):
        req=Request(self.base+path,data=None if data is None else urlencode(data).encode("ascii"))
        try:
            with self.opener.open(req,timeout=4) as res:
                return res.read(8192).decode("utf-8").splitlines()
        except HTTPError as e:
            raise RuntimeError(f"Scheda: HTTP {e.code}. Verifica abbinamento e modalità configurazione.") from e
        except (URLError,TimeoutError,OSError) as e:
            raise RuntimeError(f"Non raggiungo ESP-{'CUCINA' if self.role=='relay' else 'MOBILE'}. Collega il PC alla rete NEXUS-esp-{'cucina' if self.role=='relay' else 'mobile'} (anche senza Internet).") from e
    def checked(self,path):
        lines=self.request(path)
        if not lines or lines[0] not in ("esp-"+self.role, "esp-"+PUBLIC_ROLES[self.role]):
            raise RuntimeError("Scheda diversa da quella selezionata: verifica la rete Wi-Fi del PC.")
        return lines[1:]
    def networks(self):
        return [bytes.fromhex(x).decode("utf-8",errors="replace") for x in self.checked("/api/networks") if x]
    def provision(self,ssid,password):
        s=ssid.encode("utf-8"); p=password.encode("utf-8")
        if not 1<=len(s)<=32 or len(p)>64 or b"\0" in s+p:
            raise ValueError("SSID da 1 a 32 byte; password fino a 64 byte.")
        info=self.checked("/api/info")
        if len(info)!=1 or len(info[0])!=24: raise RuntimeError("Challenge della scheda non valido.")
        challenge=bytes.fromhex(info[0]); aad=b"NXP1"+bytes([ROLES[self.role]])
        data=AESGCM(derive(self.root,"setup")).encrypt(challenge,bytes([len(s),len(p)])+s+p,aad)
        if self.request("/api/wifi",{"data":data.hex()})!=["OK"]: raise RuntimeError("Configurazione non accettata.")
        deadline=time.monotonic()+35
        while time.monotonic()<deadline:
            time.sleep(1)
            try: status=self.checked("/api/status")
            except RuntimeError: continue # AP può cambiare canale e Windows può disconnettersi
            if status and status[0]=="2":
                ip=status[1] if len(status)>1 else ""
                return "Rete salvata su "+("ESP-CUCINA" if self.role=="relay" else "ESP-MOBILE")+(" · IP "+ip if ip else "")+". Dopo il riavvio, riconnetti il PC alla rete scelta."
            if status and status[0]=="3": raise RuntimeError("Connessione fallita. Controlla password e rete a 2,4 GHz; riprova.")
        return "Credenziali inviate, conferma non ricevuta. Ricollega il PC alla rete scelta e verifica la scheda nella pagina Rete. Se offline, riprova dal suo access point."


def ota_upload(role,ip,identity,image,port=3232):
    image=Path(image); binary=image.read_bytes()
    if not binary.startswith(b"\xe9") or not any(marker in binary for marker in firmware_markers(role)) or len(binary)>0x1e0000:
        raise ValueError("Seleziona firmware.bin del ruolo corretto, compilato per NEXUS.")
    if derive(identity["key"],"udp") not in binary:raise ValueError("Binario compilato per un altro abbinamento.")
    # Protocollo ArduinoOTA. Il digest MD5 è richiesto dal bootloader applicativo
    # ArduinoOTA; i comandi che aprono la finestra usano HMAC-SHA256.
    digest=hashlib.md5(binary).hexdigest()
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as ctrl, socket.socket() as listener:
        ctrl.connect((ip,port));ctrl.settimeout(4)
        listener.bind((ctrl.getsockname()[0],0));listener.listen(2);listener.settimeout(12)
        local=listener.getsockname()[1]
        ctrl.send(f"0 {local} {len(binary)} {digest}\n".encode())
        challenge=ctrl.recv(80).decode("ascii").split()
        if len(challenge)!=2 or challenge[0]!="AUTH" or len(challenge[1])!=32:
            raise RuntimeError("La scheda non ha avviato ArduinoOTA con autenticazione.")
        password_hash=hashlib.md5(identity["ota"].encode()).hexdigest()
        client_nonce=secrets.token_hex(16)
        proof=hashlib.md5(f"{password_hash}:{challenge[1]}:{client_nonce}".encode()).hexdigest()
        ctrl.send(f"200 {client_nonce} {proof}\n".encode())
        if ctrl.recv(64)!=b"OK":raise RuntimeError("Autenticazione OTA rifiutata.")
        conn,addr=listener.accept()
        with conn:
            if addr[0]!=ip:raise RuntimeError("Indirizzo OTA inatteso.")
            conn.settimeout(45);conn.sendall(binary)
            tail=b""
            while True:
                reply=conn.recv(512)
                if not reply:raise RuntimeError("La scheda ha chiuso prima di confermare l’immagine.")
                tail=(tail+reply)[-100:]
                if tail.endswith(b"OK"):break
    return "Upload confermato. Attendo il riavvio della scheda."
