import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from nexus.protocol import PUBLIC_ROLES, firmware_markers, ROLES
from nexus.network import Discovery
from nexus.provision import WifiSetup
from nexus.config import read_keys
from tools.prepara_schede import prepare

ROOT=Path(__file__).resolve().parents[1]
class Names(unittest.TestCase):
    def test_discovery_accepts_public_and_legacy_names(self):
        d=Discovery.__new__(Discovery);d.addresses={}
        for role,name in PUBLIC_ROLES.items():
            for announced in (name,role):
                z=Mock();z.get_service_info.return_value=SimpleNamespace(properties={b'role':announced.encode()},parsed_addresses=lambda _:['192.168.1.55'])
                d.update_service(z,'_nexus._udp.local.','esp-'+name)
                self.assertEqual(d.addresses[role],'192.168.1.55')
            self.assertIn(f'NEXUS/FW/{name}/v3'.encode(),firmware_markers(role))
            self.assertIn(f'NEXUS/FW/{role}/v3'.encode(),firmware_markers(role))
    def test_setup_accepts_new_and_legacy_but_rejects_other_board(self):
        for role,name in PUBLIC_ROLES.items():
            c=WifiSetup(role,'00'*32)
            for identity in (name,role):
                with patch.object(c,'request',return_value=['esp-'+identity,'x']):
                    self.assertEqual(c.checked('/api/info'),['x'])
            other=next(v for k,v in PUBLIC_ROLES.items() if k!=role)
            with patch.object(c,'request',return_value=['esp-'+other,'x']):
                with self.assertRaises(RuntimeError):c.checked('/api/info')
    def test_sketch_names_and_pairing_preserved(self):
        pair=ROOT/'privato'/'abbinamento.json';before=pair.read_bytes()
        for role,name in PUBLIC_ROLES.items():
            path=ROOT/'firmware'/('esp_'+name);text=(path/('esp_'+name+'.ino')).read_text()
            self.assertIn(f'#define NX_NAME "esp-{name}"',text)
            self.assertIn(f'#define NX_ROLE_NAME "{name}"',text)
            self.assertIn(f'#define NX_ROLE {ROLES[role]}',text)
            self.assertIn(f'#define NX_MARK "NEXUS/FW/{name}/{"v6" if role=="audio" else "v5"}"',text)
        self.assertEqual(prepare(),pair)
        self.assertEqual(pair.read_bytes(),before)
        self.assertEqual(set(read_keys(pair)),set(ROLES))
