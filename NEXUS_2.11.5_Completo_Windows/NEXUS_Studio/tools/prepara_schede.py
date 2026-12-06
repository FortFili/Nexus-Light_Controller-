"""Crea una sola identità privata per ciascuna delle due schede."""
import hashlib
import hmac
import json
import os
from pathlib import Path
import secrets

ROOT = Path(__file__).resolve().parents[1]
PAIR = ROOT / "privato" / "abbinamento.json"


def prepare():
    PAIR.parent.mkdir(mode=0o700, exist_ok=True)
    if not PAIR.exists():
        devices = {}
        for role in ("relay", "audio"):
            devices[role] = {"key": secrets.token_hex(32),
                             "ap": secrets.token_urlsafe(12),
                             "ota": secrets.token_urlsafe(20)}
        # Il link crea atomicamente il file anche con due compilazioni simultanee.
        tmp = PAIR.with_name(secrets.token_hex(8) + ".tmp")
        with os.fdopen(os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w") as f:
            json.dump(devices, f, indent=2)
        try:
            os.link(tmp, PAIR)
        except FileExistsError:
            pass
        finally:
            tmp.unlink()
    devices = json.loads(PAIR.read_text())
    for name in ("relay", "audio"):
        d = devices[name]
        key = bytes.fromhex(d["key"])
        lines = ["#pragma once"]
        for label in ("udp", "setup"):
            derived = hmac.new(key, label.encode(), hashlib.sha256).digest()
            values = ",".join(str(v) for v in derived)
            lines.append(f"static const uint8_t NX_{label.upper()}_KEY[32] = {{{values}}};")
        for label in ("ap", "ota"):
            lines.append(f"static const char NX_{label.upper()}_PASSWORD[] = {json.dumps(d[label])};")
        dest = ROOT / "firmware" / ({"relay":"esp_cucina","audio":"esp_mobile"}[name]) / "nexus_keys.h"
        data = "\n".join(lines) + "\n"
        if not dest.exists() or dest.read_text() != data:
            tmp = dest.with_name(secrets.token_hex(8) + ".tmp")
            tmp.write_text(data)
            os.replace(tmp, dest)
    return PAIR


if __name__ == "__main__":
    print("Abbinamento pronto in", prepare())
