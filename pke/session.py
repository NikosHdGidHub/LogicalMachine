from copy import deepcopy
from .data import validate,require
from .store import digest,seal
from .math import ARITY,CHECKS

def apply(db,patch,actor="ai"):
    require(set(patch)<=set("base session nodes updates relations contradictions sources evidence models event_spaces".split()),"Unknown packet field")
    require(patch["base"]==digest(db),"Stale session base")
    require(actor=="user" or not patch.get("sources"),"Only user can authorize sources")
    result = deepcopy(db)
    nodes = validate(result)
    session = patch["session"]
    result["sessions"].append(session)
    for n in patch.get("nodes",[]):
        require(n["session_id"]==session["id"] and n["revision"]==1,"Invalid initial revision/session")
        require(actor=="user" or n["type"]!="source","Only user can add sources")
    for key in ("models","event_spaces","sources","nodes","relations","contradictions","evidence"):
        result[key].extend(deepcopy(patch.get(key,[])))
    seen = set()
    for change in patch.get("updates",[]):
        k = change["id"]
        require(set(change)<={"id","ai_probability","status","arguments_for","arguments_against","assumptions"} and k not in seen,"Invalid revision")
        seen.add(k)
        n = nodes[k]
        n.update({key:v for key,v in change.items() if key!="id"})
        if "ai_probability" in change:
            require(n["type"] not in ("source","axiom"),"Immutable axiom")
            n.update(probability=n["ai_probability"],probability_method="expert")
        n["revision"]+=1
    for r in patch.get("relations",[]):
        require(r["op"] in {*ARITY,*CHECKS,"note"},"Unknown operation")
        if r["op"] in ARITY:
            require(len(r["inputs"])==ARITY[r["op"]],"Wrong operation arity")
    seal(db,result,actor,session["id"])
    return result
