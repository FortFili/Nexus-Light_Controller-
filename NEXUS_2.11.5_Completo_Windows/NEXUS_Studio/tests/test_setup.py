import hashlib
import secrets
import socket
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import parse_qs
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from nexus.protocol import derive,PUBLIC_ROLES
from nexus.provision import WifiSetup,ota_upload


class Setup(unittest.TestCase):
    def test_wifi_setup_http_encrypted_credentials(self):
        for role,number in (("relay",1),("audio",2)):
            with self.subTest(role=role):
                root=secrets.token_hex(32);challenge=secrets.token_bytes(12);received=[]
                class Board(BaseHTTPRequestHandler):
                    def log_message(self,*a):pass
                    def send(self,body,code=200):
                        self.send_response(code);self.end_headers();self.wfile.write(body.encode())
                    def do_GET(self):
                        if self.path=="/api/networks":self.send("esp-"+PUBLIC_ROLES[role]+"\n"+"Prove".encode().hex())
                        elif self.path=="/api/info":self.send("esp-"+PUBLIC_ROLES[role]+"\n"+challenge.hex())
                        elif self.path=="/api/status":self.send("esp-"+PUBLIC_ROLES[role]+"\n2\n192.168.1.55")
                        else:self.send("Not found",404)
                    def do_POST(self):
                        try:
                            data=parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode())["data"][0]
                            received.append(AESGCM(derive(root,"setup")).decrypt(challenge,bytes.fromhex(data),b"NXP1"+bytes([number])))
                        except Exception:self.send("Rejected",400);return
                        self.send("OK",202)
                with ThreadingHTTPServer(("127.0.0.1",0),Board) as server:
                    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
                    url=f"http://127.0.0.1:{server.server_port}"
                    try:
                        client=WifiSetup(role,root,url)
                        self.assertEqual(client.networks(),["Prove"])
                        with patch("nexus.provision.time.sleep"):
                            self.assertIn("192.168.1.55",client.provision("Prove","una password lunga"))
                        self.assertEqual(received,[bytes([5,18])+b"Proveuna password lunga"])
                        with self.assertRaises(RuntimeError):WifiSetup("audio" if role=="relay" else "relay",root,url).provision("Prove","")
                        with self.assertRaises(RuntimeError):WifiSetup(role,secrets.token_hex(32),url).provision("Prove","")
                        with self.assertRaises(ValueError):client.provision("x"*33,"")
                    finally:server.shutdown();thread.join()
    def test_authenticated_ota_transfer(self):
        identity={"key":secrets.token_hex(32),"ota":secrets.token_urlsafe(15)}
        data=b"\xe9NEXUS/FW/mobile/v3"+derive(identity["key"],"udp")+secrets.token_bytes(131072)
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as ctrl, tempfile.TemporaryDirectory() as tmp:
            ctrl.bind(("127.0.0.1",0));ctrl.settimeout(4);port=ctrl.getsockname()[1];received=[]
            def esp():
                offer,client=ctrl.recvfrom(1024);_,tcp,size,digest=offer.split()
                nonce=secrets.token_hex(16);ctrl.sendto(b"AUTH "+nonce.encode(),client)
                proof,_=ctrl.recvfrom(1024);_,cn,resp=proof.split()
                pwd=hashlib.md5(identity["ota"].encode()).hexdigest()
                expected=hashlib.md5(f"{pwd}:{nonce}:{cn.decode()}".encode()).hexdigest().encode()
                if resp!=expected:return
                ctrl.sendto(b"OK",client)
                with socket.create_connection((client[0],int(tcp)),timeout=3) as sock:
                    image=bytearray()
                    while len(image)<int(size):
                        block=sock.recv(1460)
                        if not block:return
                        image.extend(block);sock.sendall(str(len(block)).encode())
                    if hashlib.md5(image).hexdigest().encode()==digest:sock.sendall(b"OK");received.append(bytes(image))
            path=Path(tmp)/"firmware.bin";path.write_bytes(data)
            t=threading.Thread(target=esp,daemon=True);t.start()
            ota_upload("audio","127.0.0.1",identity,path,port);t.join(3);self.assertEqual(received,[data])
            with self.assertRaises(ValueError):ota_upload("relay","127.0.0.1",identity,path,port)
