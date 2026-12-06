from __future__ import annotations
from collections import deque
from dataclasses import dataclass, field
import ipaddress
import queue
import secrets
import select
import socket
import threading
import time
try:
    from zeroconf import Zeroconf, ServiceBrowser, IPVersion
except ImportError:  # Manual IP still works on minimal installations.
    from types import SimpleNamespace
    Zeroconf = ServiceBrowser = None
    IPVersion = SimpleNamespace(V4Only="V4Only")

from .protocol import PORT, Op, STATUS, Snapshot, derive, encode, decode, ERRORS, ROLES, DISCOVERY_ROLES, firmware_markers


class Discovery:
    def __init__(self):
        self.addresses={}
        self.zc=Zeroconf(ip_version=IPVersion.V4Only)
        self.browser=ServiceBrowser(self.zc,"_nexus._udp.local.",self)

    def update_service(self,zc,kind,name):
        info=zc.get_service_info(kind,name,timeout=900)
        if info:
            role=(info.properties.get(b"role") or b"").decode("ascii","ignore")
            addresses=info.parsed_addresses(IPVersion.V4Only)
            if role in DISCOVERY_ROLES and addresses: self.addresses[DISCOVERY_ROLES[role]]=addresses[0]
    add_service=update_service

    def remove_service(self,zc,kind,name):
        # L'ultimo indirizzo rimane candidato; soltanto heartbeat autenticati attestano online.
        pass

    def close(self):
        self.browser.cancel(); self.zc.close()


@dataclass
class Peer:
    role: str
    key: bytes
    session: int=field(default_factory=lambda:secrets.randbits(63)+1)
    ip: str=""
    epoch: int=0
    seq: int=0
    last_state: int=0
    last_pcm: int=-1
    seen: float=0
    ping: float=0
    probe: float=0
    next_set: float=0
    last_mask: int=-1
    last_keys: int=-1
    last_keys_seq: int=0
    next_keys: float=0
    key_zero_repeats: int=0
    latency: float=0
    pending: object=None
    waiting: deque=field(default_factory=deque)
    times: dict=field(default_factory=dict)


class Link:
    """Un solo proprietario del socket. Il thread UI deposita soltanto intenzioni."""
    def __init__(self,keys,ips,pcm_sink):
        self.keys=keys; self.ips=dict(ips); self.pcm_sink=pcm_sink
        self.peers={r:Peer(r,derive(keys[r]["key"],"udp")) for r in keys}
        self.states={r:Snapshot() for r in ROLES}
        self.masks={r:0 for r in ROLES}
        self.key_mask=0; self.mobile_key_mask=0
        self.events=queue.SimpleQueue(); self.commands=queue.SimpleQueue()
        self.want_stream=set(); self.last_touch=time.monotonic()
        self.closing=threading.Event()
        self.thread=threading.Thread(target=self._run,name="NEXUS UDP",daemon=True)

    def start(self): self.thread.start()
    def touch(self): self.last_touch=time.monotonic()
    def _wake(self):
        try:self.wake_write.send(b"!")
        except (AttributeError,OSError):pass
    def publish(self,masks):
        if any(self.masks[r]!=m for r,m in masks.items()):
            self.masks.update(masks);self._wake()
    def publish_keys(self, mask):
        """Independent, latest-state-only channel: no ACK queue or render delay."""
        mask=int(mask)&0xbf
        if self.key_mask != mask:
            self.key_mask=mask
            self._wake()
    def publish_mobile_keys(self, mask):
        """Independent fast momentary output on ESP-MOBILE."""
        mask=int(mask)&3
        if self.mobile_key_mask != mask:
            self.mobile_key_mask=mask
            self._wake()
    def request(self,role,op,payload=b""):
        self.commands.put((role,op,bytes(payload),time.monotonic()));self._wake()
    def stop(self):
        self.closing.set();self._wake()
        if self.thread.is_alive(): self.thread.join(1.0)

    def _send(self,p,op,data=b"",seq=None):
        if seq is None: p.seq+=1; seq=p.seq
        try:
            self.sock.sendto(encode(p.key,p.role,op,p.epoch,p.session,seq,data),(p.ip,PORT))
        except OSError: pass
        return seq

    def _discard(self,p,reason):
        if p.pending:
            self.events.put((p.role,p.pending[0],-1,reason))
        for op,_ in p.waiting: self.events.put((p.role,op,-1,reason))
        p.waiting.clear(); p.pending=None

    def _reset(self,p):
        self._discard(p,"Connessione interrotta")
        self.states[p.role]=Snapshot()
        self.masks[p.role]=0; p.session=secrets.randbits(63)+1
        p.last_keys=-1; p.last_keys_seq=0; p.key_zero_repeats=0; p.next_keys=0
        p.epoch=p.last_state=p.seen=p.probe=0; p.last_pcm=-1; p.last_mask=-1; p.times.clear()

    def _receive(self,data,ip,port,now):
        if port!=PORT or len(data)<44: return
        role="relay" if data[5]==1 else "audio"
        p=self.peers.get(role)
        if p is None or ip!=p.ip: return
        msg=decode(p.key,data,role)
        if not msg: return
        op,epoch,sid,seq,d=msg
        if sid!=p.session: return
        if op==Op.HELLO:
            if not p.seen and d in firmware_markers(role):
                p.epoch=epoch; self._send(p,Op.OPEN)
            return
        if epoch!=p.epoch or not epoch: return
        if op==Op.STATE and seq>p.last_state and len(d)==STATUS.size:
            echo,mask,f,rssi,mic,gap,fmax,pause,lease,hold,lost,noise=STATUS.unpack(d)
            sent=p.times.pop(echo,None)
            if sent is not None: p.latency=(now-sent)*1000
            p.last_state=seq; p.seen=now
            self.states[role]=Snapshot(True,bool(f&1),mask,bool(f&2),bool(f&4),bool(f&8),
                                       bool(f&16),rssi,mic,gap,fmax,pause,lease,hold,lost,p.latency,ip,bool(f&32),noise)
        elif op==Op.ACK and p.pending and len(d)==2:
            cmd,_,num,_,_=p.pending
            if seq==num and d[0]==cmd:
                self.events.put((role,cmd,d[1],ERRORS.get(d[1],"Errore scheda"))); p.pending=None
        elif op==Op.AUDIO and len(d)==256 and seq>p.last_pcm and role in self.want_stream:
            gap=p.last_pcm>=0 and seq!=p.last_pcm+1
            p.last_pcm=seq; self.pcm_sink(role,d,gap)

    def _enqueue(self,p,op,d):
        if op in (Op.OFF,Op.FOGSTOP):
            # Un arresto precede anche un impulso in attesa di conferma.
            if op==Op.OFF:
                self.masks[p.role]=0
                self._discard(p,"Comando annullato da TUTTO OFF")
            elif not any(a==Op.OFF for a,_ in p.waiting) and not (p.pending and p.pending[0]==Op.OFF):
                if p.pending:
                    self.events.put((p.role,p.pending[0],-1,"Comando annullato da STOP fumo"))
                    p.pending=None
                p.waiting=deque((a,b) for a,b in p.waiting if a not in (Op.FOG,Op.FOGHOLD))
            if op==Op.OFF: p.waiting.appendleft((op,d))
            else: p.waiting.appendleft((op,d))
        else:
            if op in (Op.FOG,Op.FOGHOLD,Op.ARM) and (any(a==op for a,_ in p.waiting) or
                                          (p.pending and p.pending[0]==op)): return
            p.waiting.append((op,d))

    def _service(self,p,now,live,addresses):
        ip=self.ips.get(p.role) or addresses.get(p.role)
        if not ip: return
        if p.ip!=ip:
            self._reset(p); p.ip=ip
        state=self.states[p.role]
        if p.seen and now-p.seen>max(.7,state.lease/1000):
            self._reset(p); state=self.states[p.role]
        if not p.seen:
            if live and now-p.probe>.35:
                p.probe=now; self._send(p,Op.DISC)
            return
        if live and now-p.ping>.20:
            p.ping=now; seq=self._send(p,Op.PING); p.times[seq]=now
            p.times={k:v for k,v in p.times.items() if now-v<5}
        if not p.pending and p.waiting:
            op,d=p.waiting.popleft(); seq=self._send(p,op,d)
            p.pending=(op,d,seq,now,now)
        elif p.pending:
            op,d,seq,start,last=p.pending
            if now-start>.75:
                p.pending=None; self.events.put((p.role,op,-1,"Conferma scaduta"))
                if op in (Op.ARM,Op.FOG,Op.OFF,Op.KEYS): self._reset(p)
                return
            if now-last>.065:
                self._send(p,op,d,seq); p.pending=(op,d,seq,start,now)
        if not live: return
        if state.armed:
            held=self.key_mask if p.role=="relay" else self.mobile_key_mask
            if held!=p.last_keys:
                p.last_keys=held
                p.last_keys_seq=self._send(p,Op.KEYS,bytes([held]))
                # Retransmit release with same sequence; the newest state wins.
                p.key_zero_repeats=4 if not held else 0
                p.next_keys=now+.013
            elif now>=p.next_keys and (held or p.key_zero_repeats):
                self._send(p,Op.KEYS,bytes([held]),p.last_keys_seq)
                if not held:p.key_zero_repeats-=1
                p.next_keys=now+(.028 if held else .013)
            mask=self.masks[p.role]
            if mask!=p.last_mask or now>=p.next_set:
                previous=p.last_mask
                seq=self._send(p,Op.SET,bytes([mask]))
                # Repeat falling edges with the SAME sequence, so a reordered packet cannot re-enable a light.
                if previous>=0 and previous & ~mask:self._send(p,Op.SET,bytes([mask]),seq)
                p.last_mask=mask; p.next_set=now+.035
        want=p.role in self.want_stream and bool(state.mic) and not state.ota
        if want!=state.stream and not state.calibrating and not p.pending and not p.waiting and now-p.probe>.55:
            p.probe=now; self._enqueue(p,Op.STREAM,bytes([int(want)]))

    def _run(self):
        discover=None; stalled=False
        try:
            self.sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM); self.sock.bind(("",0))
            self.sock.setblocking(False)
            self.wake_read,self.wake_write=socket.socketpair()
            self.wake_read.setblocking(False);self.wake_write.setblocking(False)
            try: discover=Discovery()
            except Exception as exc: self.events.put(("",None,-1,f"mDNS indisponibile. IP manuale attivo. {exc}"))
            while not self.closing.is_set():
                now=time.monotonic(); live=now-self.last_touch<.70
                if not live and not stalled:
                    for p in self.peers.values():
                        if p.seen: self._enqueue(p,Op.OFF,b"")
                stalled=not live
                while not self.commands.empty():
                    role,op,d,at=self.commands.get(); p=self.peers.get(role)
                    if p and p.seen and (live or op==Op.OFF) and now-at<1:
                        self._enqueue(p,op,d)
                    else: self.events.put((role,op,-1,"Dispositivo offline"))
                for p in self.peers.values(): self._service(p,now,live,discover.addresses if discover else {})
                readable=select.select([self.sock,self.wake_read],[],[],.004)[0]
                if self.wake_read in readable:
                    try:self.wake_read.recv(4096)
                    except BlockingIOError:pass
                if self.sock in readable:
                    for _ in range(16):
                        try: packet,(ip,port)=self.sock.recvfrom(1024)
                        except (BlockingIOError,ConnectionResetError): break
                        self._receive(packet,ip,port,time.monotonic())
        except Exception as exc: self.events.put(("",None,-1,f"Rete: {exc}"))
        finally:
            for p in self.peers.values():
                if p.seen:
                    for _ in range(3): self._send(p,Op.OFF)
                self.states[p.role]=Snapshot()
            if hasattr(self,"sock"): self.sock.close()
            for name in ("wake_read","wake_write"):
                if hasattr(self,name):getattr(self,name).close()
            if discover: discover.close()


def manual_ip(value):
    value=value.strip()
    return str(ipaddress.IPv4Address(value)) if value else ""
