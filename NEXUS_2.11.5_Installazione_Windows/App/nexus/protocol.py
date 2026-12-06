from dataclasses import dataclass
from enum import IntEnum
import hashlib
import hmac
import struct

PORT=42170
ROLES={"relay":1,"audio":2}
# Stable storage/protocol IDs, distinct from public names.
PUBLIC_ROLES={"relay":"cucina","audio":"mobile"}
DISCOVERY_ROLES={**{v:k for k,v in PUBLIC_ROLES.items()}, **{r:r for r in ROLES}}

def firmware_markers(role):
    return tuple(f"NEXUS/FW/{name}/{version}".encode() for version in (("v6","v5","v4","v3") if role=="audio" else ("v5","v4","v3")) for name in (PUBLIC_ROLES[role], role))
HEADER=struct.Struct("<4sBBBBQQI")
LIMITS=struct.Struct("<BBHHIH")
STATUS=struct.Struct("<IBBbBHHIHIIH")
TAG=16


class Op(IntEnum):
    DISC=1
    HELLO=2
    OPEN=3
    PING=4
    STATE=5
    SET=6
    ARM=7
    OFF=8
    FOG=9
    FOGSTOP=10
    CONFIG=11
    STREAM=12
    AUDIO=13
    ACK=14
    RESET=15
    OTA=16
    CALIBRATE=17
    KEYS=18
    FOGHOLD=19


def derive(root_hex,label):
    return hmac.digest(bytes.fromhex(root_hex),label.encode(),"sha256")


def encode(key,role,op,epoch,session,seq,payload=b""):
    data=HEADER.pack(b"NXL2",2,ROLES[role],int(op),0,epoch,session,seq)+payload
    return data+hmac.digest(key,data,"sha256")[:TAG]


def decode(key,data,role):
    if len(data)<HEADER.size+TAG: return None
    body=data[:-TAG]
    if not hmac.compare_digest(data[-TAG:],hmac.digest(key,body,"sha256")[:TAG]): return None
    magic,version,r,op,reserved,epoch,session,seq=HEADER.unpack_from(body)
    if (magic,version,r,reserved)!=(b"NXL2",2,ROLES[role],0): return None
    return op,epoch,session,seq,body[HEADER.size:]


@dataclass(frozen=True)
class Snapshot:
    online: bool=False
    armed: bool=False
    mask: int=0
    low: bool=True
    group: bool=False
    stream: bool=False
    ota: bool=False
    rssi: int=0
    mic: int=0
    gap: int=1000
    fogmax: int=2000
    pause: int=30000
    lease: int=1500
    remaining: int=0
    lost: int=0
    latency: float=0
    ip: str=""
    calibrating: bool=False
    noise: int=0


ERRORS={0:"OK",1:"Uscite disarmate",2:"Disarma le uscite prima di procedere",
        3:"Parametro o modalità non ammessi",4:"Fumo attivo o in pausa obbligatoria",
        5:"Errore hardware o memoria persistente"}
