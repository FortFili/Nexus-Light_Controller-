"""Due peer sostitutivi su loopback. Non usa Bluetooth, multicast o dispositivi LAN."""
import queue
import secrets
import socket
import struct
import threading
import time
import unittest
from unittest.mock import patch
from nexus.network import Link
from nexus.protocol import PORT,Op,STATUS,derive,encode,decode,firmware_markers


class NoDiscovery:
    addresses={}
    def close(self):pass


class Board(threading.Thread):
    def __init__(self,role,key,port=PORT):
        super().__init__(daemon=True);self.role=role;self.key=key
        self.sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
        self.ip="127.0.0.1" if role=="relay" else "127.0.0.2"
        self.sock.bind((self.ip,port));self.sock.settimeout(.03)
        self.sid=0;self.epoch=42;self.seq=0;self.armed=False;self.mask=0;self.echo=0
        self.alive=True;self.unplug=False;self.fog=[];self.stream=False;self.last=0;self.pcm=0
    def send(self,op,n,d=b""):
        self.sock.sendto(encode(self.key,self.role,op,self.epoch,self.sid,n,d),self.pc)
    def state(self):
        self.seq+=1
        self.send(Op.STATE,self.seq,STATUS.pack(self.echo,self.mask,2+int(self.armed)+8*self.stream,-49,
                  1,1000,2000,30000,800,0,0,0))
    def run(self):
        while self.alive:
            if self.sid and time.monotonic()-self.last>.8:
                self.sid=0;self.epoch+=1;self.armed=False;self.mask=0;self.stream=False
            try:raw,addr=self.sock.recvfrom(1024)
            except socket.timeout:continue
            if self.unplug:continue
            m=decode(self.key,raw,self.role)
            if not m:continue
            op,epoch,sid,n,d=m;self.pc=addr
            if op==Op.DISC:
                self.sock.sendto(encode(self.key,self.role,Op.HELLO,self.epoch,sid,n,
                         firmware_markers(self.role)[0]),addr);continue
            if epoch!=self.epoch:continue
            if op==Op.OPEN and not self.sid:self.sid=sid;self.last=time.monotonic()
            if self.sid!=sid:continue
            if op==Op.PING:self.last=time.monotonic();self.echo=n
            if op==Op.SET and self.armed:self.mask=d[0]&191
            if op==Op.FOG:
                self.fog.append(n)
                if len(self.fog)==1:continue  # perde soltanto il primo ACK
            if op==Op.ARM:self.armed=True
            if op==Op.OFF:self.armed=False;self.mask=0
            if op==Op.STREAM:self.stream=bool(d[0])
            if op not in (Op.SET,Op.PING,Op.OPEN):self.send(Op.ACK,n,bytes([op,0]))
            if self.stream:
                self.pcm+=1;self.send(Op.AUDIO,self.pcm,bytes(256))
            self.state()
    def close(self):self.alive=False;self.join(1);self.sock.close()


class LocalNetwork(unittest.TestCase):
    def test_two_peers_retry_pcm_loss_recovery_and_stalled_ui(self):
        keys={r:{"key":secrets.token_hex(32)} for r in ("audio","relay")}
        boards=[Board(r,derive(keys[r]["key"],"udp")) for r in ("relay","audio")];a,b=boards
        for board in boards:board.start()
        pcm=queue.SimpleQueue()
        link=Link(keys,{x.role:x.ip for x in boards},lambda r,d,g:pcm.put(r))
        def until(fn,timeout=3,touch=True):
            end=time.monotonic()+timeout
            while time.monotonic()<end:
                if touch:link.touch()
                if fn():return
                time.sleep(.007)
            self.fail("Evento UDP atteso oltre la scadenza")
        with patch("nexus.network.Discovery",NoDiscovery):
            link.start()
            try:
                until(lambda:all(s.online for s in link.states.values()))
                for r in keys:link.request(r,Op.ARM)
                until(lambda:all(s.armed for s in link.states.values()))
                link.masks["relay"]=5;link.want_stream={"audio"}
                until(lambda:link.states["relay"].mask==5 and not pcm.empty())
                link.publish({"relay":0,"audio":1});until(lambda:a.mask==0 and b.mask==1,timeout=.25)
                link.publish({"relay":3,"audio":0});until(lambda:a.mask==3 and b.mask==0,timeout=.25)
                link.request("relay",Op.FOG,struct.pack("<HB",350,0))
                until(lambda:len(a.fog)>=2);self.assertEqual(a.fog[0],a.fog[1])
                a.unplug=True;until(lambda:not link.states["relay"].online)
                self.assertTrue(link.states["audio"].online)
                a.unplug=False;until(lambda:link.states["relay"].online)
                self.assertFalse(link.states["relay"].armed);self.assertEqual(link.masks["relay"],0)
                until(lambda:not b.armed,touch=False)
            finally:
                link.stop()
                for board in boards:board.close()
