"""CHRONOS v0.2 — journal événementiel persistant et reconstruction temporelle."""
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
import json, sqlite3, threading
from pathlib import Path
from types import MappingProxyType
from typing import Any, Mapping

VERSION = "0.2"
NATURES = {"observed", "reported", "inferred", "predicted"}
EVENT_TYPES = {"rule", "commitment", "done", "fact", "artifact", "verified", "stop", "start"}
URGENCE = timedelta(hours=24)

def ts(value):
    if isinstance(value, datetime): d = value
    elif isinstance(value, str): d = datetime.fromisoformat(value.replace("Z", "+00:00"))
    else: raise TypeError("date attendue : ISO 8601 ou datetime")
    if d.tzinfo is None or d.utcoffset() is None: raise ValueError(f"fuseau horaire obligatoire : {value}")
    return d.astimezone(timezone.utc)

def _freeze(x):
    if isinstance(x, Mapping): return MappingProxyType({str(k): _freeze(v) for k,v in x.items()})
    if isinstance(x, (list, tuple)): return tuple(_freeze(v) for v in x)
    if x is None or isinstance(x, (str,int,float,bool)): return x
    raise TypeError(f"type non sérialisable : {type(x).__name__}")

def _thaw(x):
    if isinstance(x, Mapping): return {k:_thaw(v) for k,v in x.items()}
    if isinstance(x, tuple): return [_thaw(v) for v in x]
    return x

def _validate_data(kind, d):
    required = {"rule":("text",), "commitment":("key","due"), "done":("key",), "fact":("key",), "artifact":("key","uses"), "verified":("key",), "stop":(), "start":()}[kind]
    missing = [k for k in required if k not in d]
    if missing: raise ValueError(f"données manquantes pour {kind}: {', '.join(missing)}")
    if "key" in d and (not isinstance(d["key"], str) or not d["key"]): raise ValueError("key doit être une chaîne non vide")
    if kind == "rule" and not isinstance(d["text"], str): raise ValueError("rule.text doit être une chaîne")
    if kind == "commitment": ts(d["due"])
    if kind == "fact" and d.get("valid_to") is not None: ts(d["valid_to"])
    if kind == "artifact" and (not isinstance(d["uses"], (list,tuple)) or not all(isinstance(v,str) for v in d["uses"])): raise ValueError("artifact.uses doit être une liste de clés")

@dataclass(frozen=True)
class Event:
    id: str
    type: str
    occurred_at: str
    recorded_at: str
    source: str
    data: Mapping[str,Any] = field(default_factory=dict)
    nature: str = "observed"
    def __post_init__(self):
        if not isinstance(self.id,str) or not self.id: raise ValueError("id obligatoire")
        if self.type not in EVENT_TYPES: raise ValueError(f"type inconnu : {self.type}")
        if not isinstance(self.source,str) or not self.source: raise ValueError("source obligatoire")
        if self.nature not in NATURES: raise ValueError(f"nature inconnue : {self.nature}")
        occurred = ts(self.occurred_at)
        recorded = ts(self.recorded_at)
        if self.nature != "predicted" and occurred > recorded: raise ValueError("événement non prédictif enregistré avant sa survenue")
        # Normalisation UTC indispensable pour les comparaisons SQL et le rejeu déterministe.
        object.__setattr__(self, "occurred_at", occurred.isoformat())
        object.__setattr__(self, "recorded_at", recorded.isoformat())
        if not isinstance(self.data,Mapping): raise TypeError("data doit être un dictionnaire")
        object.__setattr__(self,"data",_freeze(self.data)); _validate_data(self.type,self.data)
    def to_dict(self):
        return {"id":self.id,"type":self.type,"occurred_at":self.occurred_at,"recorded_at":self.recorded_at,"source":self.source,"data":_thaw(self.data),"nature":self.nature}
    @classmethod
    def from_dict(cls, value): return cls(**value)

class Journal:
    """Journal mémoire append-only, conservé pour les tests et usages éphémères."""
    def __init__(self): self._events = {}; self._closed = False
    def _ensure_open(self):
        if self._closed: raise RuntimeError("Journal fermé")
    def append(self,e):
        self._ensure_open()
        if not isinstance(e,Event): raise TypeError("append attend un Event")
        old=self._events.get(e.id)
        if old is not None and old != e: raise ValueError(f"réécriture interdite : {e.id}")
        self._events[e.id]=e
    def known_at(self,now):
        self._ensure_open()
        instant=ts(now)
        return sorted((e for e in self._events.values() if ts(e.recorded_at)<=instant),key=lambda e:(ts(e.occurred_at),ts(e.recorded_at),e.id))
    def all_events(self):
        self._ensure_open()
        return sorted(self._events.values(),key=lambda e:(ts(e.recorded_at),e.id))
    def count(self):
        self._ensure_open(); return len(self._events)
    def close(self): self._closed = True
    def __enter__(self): self._ensure_open(); return self
    def __exit__(self,*args): self.close()

class SQLiteJournal:
    """Journal SQLite durable, append-only, transactionnel et idempotent."""
    def __init__(self,path):
        self.path=str(path); self._lock=threading.RLock(); self._closed=False
        self._db=sqlite3.connect(self.path,timeout=10,check_same_thread=False)
        self._db.execute("PRAGMA journal_mode=WAL"); self._db.execute("PRAGMA synchronous=NORMAL")
        self._db.execute("PRAGMA foreign_keys=ON"); self._db.execute("PRAGMA busy_timeout=10000")
        self._db.execute("CREATE TABLE IF NOT EXISTS events (id TEXT PRIMARY KEY, recorded_at TEXT NOT NULL, occurred_at TEXT NOT NULL, payload TEXT NOT NULL)")
        self._db.execute("CREATE INDEX IF NOT EXISTS idx_events_recorded ON events(recorded_at)"); self._db.commit()
    def _ensure_open(self):
        if self._closed: raise RuntimeError("SQLiteJournal fermé")
    def append(self,e):
        self._ensure_open()
        if not isinstance(e,Event): raise TypeError("append attend un Event")
        payload=json.dumps(e.to_dict(),ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)
        with self._lock:
            try:
                self._db.execute("BEGIN IMMEDIATE")
                old=self._db.execute("SELECT payload FROM events WHERE id=?",(e.id,)).fetchone()
                if old:
                    if old[0]!=payload: raise ValueError(f"réécriture interdite : {e.id}")
                    self._db.commit(); return
                self._db.execute("INSERT INTO events VALUES (?,?,?,?)",(e.id,e.recorded_at,e.occurred_at,payload)); self._db.commit()
            except Exception: self._db.rollback(); raise
    def known_at(self,now):
        self._ensure_open()
        instant=ts(now)
        with self._lock: rows=self._db.execute("SELECT payload FROM events WHERE recorded_at<=?",(instant.isoformat(),)).fetchall()
        events=[Event.from_dict(json.loads(r[0])) for r in rows]
        return sorted(events,key=lambda e:(ts(e.occurred_at),ts(e.recorded_at),e.id))
    def all_events(self):
        self._ensure_open()
        with self._lock: rows=self._db.execute("SELECT payload FROM events").fetchall()
        events=[Event.from_dict(json.loads(r[0])) for r in rows]
        return sorted(events,key=lambda e:(ts(e.recorded_at),e.id))
    def count(self):
        self._ensure_open()
        with self._lock:
            return int(self._db.execute("SELECT COUNT(*) FROM events").fetchone()[0])
    def close(self):
        """Fermeture idempotente ; checkpoint WAL (TRUNCATE) si base fichier."""
        with self._lock:
            if self._closed: return
            self._closed=True
            try:
                if self.path != ":memory:":
                    try:
                        self._db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                    except sqlite3.Error:
                        pass  # checkpoint best-effort
            finally:
                self._db.close()
    def __enter__(self): self._ensure_open(); return self
    def __exit__(self,*args): self.close()

def hours(delta): return f"{delta.total_seconds()/3600:g}"

def state(journal,now_s):
    now=ts(now_s); rules=[]; commitments={}; facts={}; arts={}; done=set(); verified=set(); stopped=None
    for e in journal.known_at(now):
        if e.nature=="predicted": continue
        d=e.data
        if e.type=="rule": rules.append(d["text"])
        elif e.type=="commitment": commitments[d["key"]]=d
        elif e.type=="done": done.add(d["key"])
        elif e.type=="fact": facts[d["key"]]={**_thaw(d),"event":e.id}
        elif e.type=="artifact":
            seen={}
            for dep in d["uses"]:
                if dep in facts: seen[dep]=facts[dep]["event"]
                elif dep in arts: seen[dep]=arts[dep]["event"]
            arts[d["key"]]={**_thaw(d),"event":e.id,"seen":seen}; verified.discard(d["key"])
        elif e.type=="verified": verified.add(d["key"])
        elif e.type=="stop": stopped=ts(e.occurred_at)
        elif e.type=="start": stopped=None
    out=[]; unknown=[]
    if stopped is not None: out.append(f"INTERRUPTION : {hours(now-stopped)} h depuis l'arrêt enregistré.")
    expired={k for k,f in facts.items() if f.get("valid_to") and ts(f["valid_to"])<=now}
    for k in sorted(expired):
        out.append(f"EXPIRÉ : {k} depuis {hours(now-ts(facts[k]['valid_to']))} h."); unknown.append(f"{k} a-t-il été renouvelé hors journal ?")
    for k,c in sorted(commitments.items()):
        if k in done: continue
        left=ts(c["due"])-now
        if left<=timedelta(0): out.append(f"ÉCHÉANCE PASSÉE : {k} depuis {hours(-left)} h, aucun accomplissement enregistré."); unknown.append(f"{k} a-t-il été accompli hors journal ?")
        else: out.append(f"{'URGENT' if left<=URGENCE else 'EN COURS'} : {k}, reste {hours(left)} h.")
    stale=set(expired); changed=True
    while changed:
        changed=False
        for k,a in sorted(arts.items()):
            if k in stale: continue
            bad=[]; missing=[]
            for dep in a["uses"]:
                if dep in stale: bad.append(dep)
                elif dep in facts and a["seen"].get(dep)!=facts[dep]["event"]: bad.append(dep)
                elif dep in arts and a["seen"].get(dep)!=arts[dep]["event"]: bad.append(dep)
                elif dep not in facts and dep not in arts: missing.append(dep)
            if bad or missing: out.append(f"À RÉVISER : {k} dépend de {', '.join(bad+missing)}."); stale.add(k); changed=True
    for k in sorted(arts):
        if k not in verified or k in stale: out.append(f"NON VÉRIFIÉ : {k}.")
    return {"now":now.isoformat(),"engine":VERSION,"rules":rules,"consequences":out,"unknown":unknown,"stale_artifacts":sorted(stale.intersection(arts))}

def context(journal,now_s,computed):
    lines=[f"Date actuelle : {now_s}","Journal :"]
    lines += [f"- {e.occurred_at} (enregistré {e.recorded_at}) [{e.nature}, {e.source}] {e.type} {_thaw(e.data)}" for e in journal.known_at(ts(now_s))]
    if computed:
        s=state(journal,now_s); lines += ["État calculé :"]+[f"- {x}" for x in s["consequences"]]+["Inconnues :"]+[f"- {x}" for x in s["unknown"]]
    return "\n".join(lines)
