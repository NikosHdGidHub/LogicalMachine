"""Generate a deep synthetic DAG; measure schema checks and full recalculation."""
import argparse
from copy import deepcopy
from time import perf_counter
from pathlib import Path
from pke.data import ROOT,validate
from pke.store import read,encode,seal
from pke.engine import recalculate

def generate(count):
    base=read(ROOT/"knowledge.json")
    db=deepcopy(base)
    template=next(n for n in db["nodes"] if n["id"]=="TX")
    parent=template
    for i in range(count):
        n=dict(template,id=f"bench-{i}",name=f"T.{i}",parents=[parent["id"]],generation=parent["generation"]+1,statement=f"Копия события {parent['id']}")
        db["nodes"].append(n)
        db["relations"].append(dict(id=f"copy-{i}",inputs=[parent["id"]],target=n["id"],op="copy",kind="equivalent_to",assumption="Синтетическое тождество",model=n["model"],space=n["space"],evidence_ids=n["evidence_ids"],version=1))
        parent=n
    seal(base,db,"user","S2")
    return db

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--count",type=int,default=1000)
    p.add_argument("--output",type=Path)
    args=p.parse_args()
    db=generate(args.count)
    if args.output:args.output.write_bytes(encode(db))
    start=perf_counter()
    validate(db)
    middle=perf_counter()
    recalculate(db)
    print(f"{len(db['nodes'])} nodes, {len(db['relations'])} relations; validation {middle-start:.3f}s; full calculation including validation {perf_counter()-middle:.3f}s")
