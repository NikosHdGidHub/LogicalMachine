import argparse
from copy import deepcopy
import json
from pathlib import Path
import sys
from .data import ROOT,validate,require
from .engine import recalculate
from .store import read,save,seal,encode,restore,digest
from .session import apply

def main():
    parser = argparse.ArgumentParser(description="Probabilistic Knowledge Engine")
    parser.add_argument("--db",type=Path,default=Path("knowledge.json"))
    sub = parser.add_subparsers(dest="cmd",required=True)
    for name in ("validate","list","history"): sub.add_parser(name)
    sub.add_parser("get").add_argument("id")
    sub.add_parser("export").add_argument("task")
    diff = sub.add_parser("diff")
    diff.add_argument("older",type=int)
    diff.add_argument("newer",type=int)
    p = sub.add_parser("apply")
    p.add_argument("patch"); p.add_argument("--user",action="store_true")
    sub.add_parser("recalc").add_argument("--dry-run",action="store_true")
    sub.add_parser("restore").add_argument("version",type=int)
    args = parser.parse_args()
    db = read(args.db)
    nodes = validate(db)
    if args.cmd=="validate":
        restore(db,0)
        recalculate(deepcopy(db))
        return {"valid":True,"version":db["metadata"]["version"]}
    if args.cmd=="list": return [{k:n[k] for k in ("id","statement","probability")} for n in nodes.values()]
    if args.cmd=="get": return nodes[args.id]
    if args.cmd=="export":
        return {"task":args.task,"base":digest(db),"skill":(ROOT/"SKILL.md").read_text(),"knowledge":db}
    if args.cmd=="history": return db["history"]
    if args.cmd=="restore": return restore(db,args.version)
    if args.cmd=="diff":
        old = validate(restore(db,args.older))
        new = validate(restore(db,args.newer))
        return [{"id":k,"before":old.get(k),"after":new.get(k)} for k in sorted(old.keys()|new.keys()) if old.get(k)!=new.get(k)]
    if args.cmd=="apply":
        new = apply(db,read(args.patch),"user" if args.user else "ai")
        save(args.db,db,new)
        return new["metadata"]
    new = deepcopy(db)
    report = recalculate(new)
    if not args.dry_run:
        new["recalculation_history"].append(report)
        seal(db,new,"engine",report["session_id"])
        save(args.db,db,new)
    return report

if __name__=="__main__":
    try: print(encode(main()).decode(),end="")
    except (ValueError,KeyError,OSError,TypeError,IndexError) as error:
        sys.exit(f"PKE: {error}")
