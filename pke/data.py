"""Portable schema and referential integrity checks."""
import json
from pathlib import Path
from collections import defaultdict
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = Draft202012Validator(json.loads((ROOT / "schemas/knowledge-v1.json").read_text()))

def require(ok, message):
    if not ok:
        raise ValueError(message)

def index(records):
    result = {v["id"]: v for v in records}
    require(len(result) == len(records), "Duplicate ID")
    return result

def validate(db):
    error = next(SCHEMA.iter_errors(db), None)
    if error:
        raise ValueError(f"{error.json_path}: {error.message}")
    nodes, sources, evidence, sessions = (index(db[k]) for k in ("nodes","sources","evidence","sessions"))
    index(db["relations"])
    index(db["contradictions"])
    for e in evidence.values():
        require(e["source"] in sources and e["quote"] in sources[e["source"]]["text"], f"Missing quotation {e['id']}")
    require(set(sources) == {k for k,n in nodes.items() if n["type"]=="source"}, "Source registry mismatch")
    definitions = set()
    for k,n in nodes.items():
        parents = n["parents"]
        require(set(parents) <= nodes.keys(), f"Unknown parent of {k}")
        expected = 1 + max((nodes[a]["generation"] for a in parents), default=-1)
        require(n["generation"] == expected and bool(parents) == (k not in sources), f"Invalid ancestry/generation {k}")
        require(n["source_refs"] and set(n["source_refs"]) <= sources.keys(), f"Invalid sources {k}")
        inherited = {k} if k in sources else {s for a in parents for s in nodes[a]["source_refs"]}
        require(set(n["source_refs"]) == inherited, f"Source trace mismatch {k}")
        require(n["evidence_ids"] and all(e in evidence and evidence[e]["source"] in inherited for e in n["evidence_ids"]), f"Invalid evidence {k}")
        require(n["session_id"] in sessions and n["space"] in db["event_spaces"] and n["model"] in db["models"], f"Unknown context {k}")
        for value in (n["probability"], n["ai_probability"]):
            require(not isinstance(value,dict) or value["low"]<=value["high"], f"Inverted bounds {k}")
        if n["type"] in ("source","axiom"):
            require(n["probability"] == n["ai_probability"] == 1 and n["probability_method"]=="axiom", f"Immutable axiom {k}")
    for r in db["relations"]:
        involved = [*r["inputs"],r["target"]]
        require(set(involved)<=nodes.keys() and set(r["evidence_ids"])<=evidence.keys(), f"Invalid references {r['id']}")
        if r["op"]!="note":
            require(all((nodes[k]["space"],nodes[k]["model"])==(r["space"],r["model"]) for k in involved), f"Mixed contexts {r['id']}")
        if r["op"] not in ("note","subset","partition","equal_check","not_check"):
            target = r["target"]
            require(target not in definitions and nodes[target]["type"] not in ("source","axiom"), f"Conflicting definition {target}")
            definitions.add(target)
    for c in db["contradictions"]:
        require(len(c["nodes"])>=2 and set(c["nodes"])<=nodes.keys(),"Invalid contradiction")
    return nodes

def adjacency(nodes):
    children = defaultdict(list)
    for n in nodes.values():
        for p in n["parents"]:
            children[p].append(n["id"])
    return children
