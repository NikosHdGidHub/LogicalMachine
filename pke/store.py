"""Append-only transactions and atomic compare-and-swap for POSIX."""
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timezone
import fcntl
import hashlib
import json
import os
from pathlib import Path
import tempfile
from .data import validate, require

def digest(value):
    data = json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False)
    return hashlib.sha256(data.encode()).hexdigest()

def read(path):
    def unique(pairs):
        result = dict(pairs)
        require(len(result)==len(pairs),"Duplicate JSON key")
        return result
    def invalid(value):
        raise ValueError(f"Invalid JSON number {value}")
    return json.loads(Path(path).read_text(encoding="utf-8"),object_pairs_hook=unique,parse_constant=invalid)

def stamp():
    return datetime.now(timezone.utc).isoformat()

def seal(old,new,actor,session):
    """Record inverse changes by row position; unchanged rows cost no journal space."""
    require(old["history"]==new["history"],"History was changed")
    undo = {}
    for key,rows in old.items():
        if key in ("metadata","history") or rows==new[key]: continue
        if isinstance(rows,list):
            undo[key] = {"length":len(rows),"rows":{str(i):row for i,row in enumerate(rows) if row!=new[key][i]}}
        else: undo[key] = {"previous":rows}
    entry = dict(version=old["metadata"]["version"]+1,actor=actor,session=session,time=stamp(),
                 base=digest(old),undo=undo,metadata=deepcopy(old["metadata"]))
    new["metadata"]["version"] = entry["version"]
    entry["state"] = digest({k:v for k,v in new.items() if k!="history"})
    new["history"].append(entry)
    validate(new)

def restore(db, version):
    require(0<=version<=db["metadata"]["version"],"Unknown version")
    db = deepcopy(db)
    while db["metadata"]["version"]>version:
        entry = db["history"].pop()
        require(entry["state"]==digest({k:v for k,v in db.items() if k!="history"}),"State hash mismatch")
        for key,delta in entry["undo"].items():
            if "previous" in delta:
                db[key] = delta["previous"]
                continue
            del db[key][delta["length"]:]
            for i,row in delta["rows"].items(): db[key][int(i)] = row
        db["metadata"] = entry["metadata"]
        require(digest(db)==entry["base"],"History hash mismatch")
    return db

def atomic(path,data):
    path = Path(path)
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        try:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
            f.close()
            os.replace(f.name,path)
        finally:
            Path(f.name).unlink(missing_ok=True)

def encode(data):
    return (json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+"\n").encode()

def save(path,old,new):
    path = Path(path)
    validate(new)
    with open(str(path)+".lock","a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        require(digest(read(path))==digest(old),"Database changed; regenerate packet")
        atomic(str(path)+".bak",encode(old))
        atomic(path,encode(new))
        fd = os.open(path.parent,os.O_RDONLY)
        try: os.fsync(fd)
        finally: os.close(fd)
