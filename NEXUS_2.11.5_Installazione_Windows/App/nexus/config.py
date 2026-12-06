from __future__ import annotations
import copy
import json
import os
from pathlib import Path
import tempfile

ROOT = Path(__file__).resolve().parents[1]
HOME = Path(os.environ.get("NEXUS_HOME") or Path(os.environ.get("APPDATA", Path.home()/".config"))/"NexusLight")
PROFILE = HOME/"profilo.json"
KEYFILE = HOME/"abbinamento.json"
PARAMS = {
    "sensitivity": ("Sensibilità", 10, 300, 100, "%"),
    "threshold": ("Soglia onset", 50, 400, 150, "%"),
    "low": ("Soglia bassi", 1, 100, 34, "%"),
    "mid": ("Soglia medi", 1, 100, 38, "%"),
    "high": ("Soglia alti", 1, 100, 38, "%"),
    "release": ("Rilascio", 60, 1200, 220, "ms"),
    "cooldown": ("Distanza fra battiti", 80, 600, 220, "ms"),
    "smooth": ("Smoothing", 0, 95, 55, "%"),
}
THEMES = ("Aurora", "Ultravioletto", "Ambra")
NAMES = ["Viola", "Rosso", "Verde", "Viola", "Rosso", "Blu", "Macchina del fumo", "Uscita extra", "Uscita mobile"]
DEFAULT = {
    "version": 2, "revision":31, "view":"Palco", "drop_flash":True, "drop_duration":1200, "strobe_step":250, "strobe_off":250, "map_side":"Destra", "theme": "Aurora", "names": NAMES, "patch": [0,1,2,3,4,5],
    "order": [0,1,2,3,4,5], "groups": [1,1,2,2,3,3],
    "audio": {k:v[3] for k,v in PARAMS.items()}, "source": "pc:default",
    "speed": 320, "effect": "Chase", "reaction": "Chase sul beat",
    "ip": {"relay":"", "audio":""}, "keyboard": True, "group_music": True,"group_fx":True,"extra_fx":True, "mobile_extra_fx":False, "all_extra":True, "all_group":True, "all_mobile_extra":False, "fog_music":False, "highlight_flash":False, "mobile_pulse_ms":135, "drop_pulse_ms":180,
    "fog_ms": 700, "interval": 60, "fog_rule": "Manuale", "fog_remote_confirmed":False, "fog_music_length":"Corta",
    "scenes": {}, "shows": {}, "loop": True
}


def validate(obj):
    if not isinstance(obj, dict) or obj.get("version")!=2:
        raise ValueError("Formato del profilo non riconosciuto.")
    out = copy.deepcopy(DEFAULT)
    for k in ("order","patch"):
        seq=obj.get(k,out[k])
        if not isinstance(seq,list) or sorted(seq)!=list(range(6)):
            raise ValueError(f"{k} richiede sei canali distinti.")
        out[k]=[int(i) for i in seq]
    names=obj.get("names",out["names"])
    if not isinstance(names,list) or len(names) not in (8,9): raise ValueError("Servono otto o nove nomi.")
    # Existing 2.8.0 profiles have eight outputs. CH2 of ESP-MOBILE is new.
    if len(names)==8:names=list(names)+[NAMES[8]]
    out["names"]=[str(x).strip()[:40] or NAMES[i] for i,x in enumerate(names)]
    if obj.get("revision",0)<23 and list(names[:6])==["Rosso","Ambra","Verde","Ciano","Blu","Viola"]:
        out["names"][:6]=NAMES[:6]
    for k,options in (("view",("Palco","Pianta")),("map_side",("Destra","Sinistra","Di fronte"))):
        if obj.get(k) in options:out[k]=obj[k]
    out["drop_flash"]=bool(obj.get("drop_flash",True))
    for k,lo,hi in (("drop_duration",400,2400),("strobe_step",50,60000),("strobe_off",50,60000)):
        out[k]=max(lo,min(hi,int(obj.get(k,out[k]))))
    groups=obj.get("groups",out["groups"])
    if len(groups)!=6 or any(i not in range(1,7) for i in groups): raise ValueError("Cassone non valido.")
    out["groups"]=list(groups)
    for k,(label,lo,hi,_,unit) in PARAMS.items():
        out["audio"][k]=min(hi,max(lo,int(obj.get("audio",{}).get(k,out["audio"][k]))))
    for k,lo,hi in (("mobile_pulse_ms",70,800),("drop_pulse_ms",100,1000),("speed",60,2147483647),("fog_ms",200,5000),("interval",5,180)):
        out[k]=min(hi,max(lo,int(obj.get(k,out[k]))))
    for k in ("loop","keyboard","group_music","group_fx","extra_fx","mobile_extra_fx","fog_remote_confirmed","all_extra","all_group","all_mobile_extra","fog_music","highlight_flash"): out[k]=bool(obj.get(k,out[k]))
    for k in ("effect","reaction","source"): out[k]=str(obj.get(k,out[k]))[:260]
    out["fog_music_length"]=(obj.get("fog_music_length") if obj.get("fog_music_length") in ("Corta","Lunga") else out["fog_music_length"])
    if obj.get("revision",0)<21:out["source"]="pc:default"
    out["theme"]=obj.get("theme") if obj.get("theme") in THEMES else THEMES[0]
    rule=obj.get("fog_rule")
    out["fog_rule"]=rule if rule in ("Manuale","Intervallo","Drop") else "Manuale"
    for role in ("audio","relay"): out["ip"][role]=str(obj.get("ip",{}).get(role,""))[:45]
    for name,scene in obj.get("scenes",{}).items():
        mask=int(scene["mask"])
        if not 0<=mask<=63: raise ValueError("Maschera scena non valida.")
        parsed={"mask":mask,"extra":bool(scene.get("extra")),"group":bool(scene.get("group"))}
        if "mobile_extra" in scene:parsed["mobile_extra"]=bool(scene.get("mobile_extra"))
        out["scenes"][str(name)[:48]]=parsed
    for name,steps in obj.get("shows",{}).items():
        if not 1<=len(steps)<=512: raise ValueError("Una timeline contiene da 1 a 512 passi.")
        parsed=[]
        for duration,mask in steps:
            if not (60<=int(duration)<=60000 and 0<=int(mask)<=511):
                raise ValueError("Passo della timeline non valido.")
            parsed.append([int(duration),int(mask)])
        out["shows"][str(name)[:48]]=parsed
    return out


def write_json(path, obj):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(dir=path.parent,prefix=path.name+".",suffix=".tmp")
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f:
            json.dump(obj,f,ensure_ascii=False,indent=2); f.flush(); os.fsync(f.fileno())
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)


def load_profile():
    if not PROFILE.exists(): return copy.deepcopy(DEFAULT), ""
    try: return validate(json.loads(PROFILE.read_text(encoding="utf-8"))),""
    except (ValueError,TypeError,KeyError,OSError) as exc:
        # Conserva i dati malformati prima di ripristinare i valori iniziali.
        from datetime import datetime
        backup=PROFILE.with_name("profilo-"+datetime.now().strftime("%Y%m%d-%H%M%S%f")+".bak")
        PROFILE.replace(backup)
        return copy.deepcopy(DEFAULT), f"Profilo ripristinato. Copia in {backup.name}. {exc}"


def read_keys(path=None):
    if path is None:
        path=KEYFILE if KEYFILE.exists() else ROOT/"privato"/"abbinamento.json"
        if not path.exists(): return {}
    d=json.loads(Path(path).read_text(encoding="utf-8"))
    for role in ("relay","audio"):
        if (len(bytes.fromhex(d[role]["key"]))!=32 or len(d[role]["ap"])<8
                or len(d[role]["ota"])<12): raise ValueError("Abbinamento non valido.")
    return {role:{k:d[role][k] for k in ("key","ap","ota")} for role in ("relay","audio")}
