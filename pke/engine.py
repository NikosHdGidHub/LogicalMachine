"""Plan one global recalculation in memory; the caller owns the transaction."""
from .data import validate, require
from .graph import components
from .math import ARITY, CHECKS, exact_value, check, number, output, serialize

def solve_ring(group, definitions, values):
    """Compose x = a*y+b around a single ring and solve x = A*x+B."""
    inside = set(group)
    terms = {}
    for k in group:
        r = definitions[k]
        args,op = r["inputs"],r["op"]
        if op in ("not","copy"):
            terms[k] = (args[0], -1 if op=="not" else 1, int(op=="not"))
        elif op=="mix" and sum(v in inside for v in args)==1:
            inner,outer = sorted(args,key=lambda v:v not in inside)
            w = number(r["weight"])
            if args[1]==inner: w = 1-w
            if values[outer] is None or isinstance(values[outer],dict): break
            terms[k] = (inner,w,(1-w)*number(values[outer]))
        else:
            break
    if len(terms)!=len(group):
        return {}, "unresolved", "Цикл вне класса аффинных колец с известными входами"
    k = start = group[0]
    a,b = number(1),number(0)
    while True:
        k,m,c = terms[k]
        a,b = a*m,b+a*c
        if k==start: break
    if a==1:
        require(b==0,"Inconsistent affine cycle")
        return {}, "ambiguous", "Система уравнений допускает несколько решений"
    value = b/(1-a)
    results = {start:output(value,value)}
    # Propagate forward from the known value (works with zero coefficients).
    successors = {v[0]:t for t,v in terms.items()}
    for _ in range(len(group)-1):
        k = successors[k]
        _,m,c = terms[k]
        value = m*value+c
        results[k] = output(value,value)
    return results, "oscillatory" if a==-1 else "solved", "Единственное решение; итерации колебались бы" if a==-1 else "Единственное решение аффинной системы"

def recalculate(db):
    nodes = validate(db)
    edges = {k:[] for k in nodes}
    all_edges = {k:[] for k in nodes}
    defs = {}
    issues,cycles = [],[]
    def report(bucket,status,ids,message):
        bucket.append(dict(status=status,nodes=sorted(ids),message=message))
    for r in db["relations"]:
        op,t = r["op"],r["target"]
        for k in r["inputs"]: all_edges[k].append(t)
        if op=="note":
            report(issues,"review",[t],r["assumption"])
        elif op not in CHECKS:
            require(op in ARITY and len(r["inputs"])==ARITY[op],f"Unknown operation or arity: {op}")
            require(op!="mix" or "weight" in r,"Missing mixture weight")
            defs[t] = r
            for k in r["inputs"]: edges[k].append(t)
    values = {k:n["probability"] for k,n in nodes.items()}
    citations = {e["id"]:(e["source"],e["quote"]) for e in db["evidence"]}
    grounds = {k:{citations[e] for e in n["evidence_ids"]} for k,n in nodes.items()}
    for group in components(edges):
        k = group[0]
        if len(group)>1 or k in edges[k]:
            solved,status,message = solve_ring(group,defs,values)
            report(cycles,status,group,message)
            pooled = set().union(*(grounds[i] for t in group for i in [t,*defs[t]["inputs"]]))
            for t in group:
                grounds[t] = pooled.copy()
                values[t] = solved.get(t)
        elif k in defs:
            r = defs[k]
            inputs = r["inputs"]
            if r["op"] in ("and_ind","or_ind"):
                require(r["kind"]=="independent" and r["evidence_ids"] and
                        grounds[inputs[0]].isdisjoint(grounds[inputs[1]]), f"Unsupported independence / repeated evidence: {k}")
            values[k] = exact_value(r,[values[t] for t in inputs])
            if values[k] is None: report(issues,"undefined",[k],"Недостаточно данных или условие имеет нулевую вероятность")
            grounds[k].update(*(grounds[t] for t in inputs))
        if k in defs:
            for t in group: grounds[t].update(citations[e] for e in defs[t]["evidence_ids"])
    for r in db["relations"]:
        if r["op"] in CHECKS and not check(r,[values[t] for t in r["inputs"]],values[r["target"]]):
            report(issues,"unchecked",[r["target"]],"Неизвестны значения для проверки ограничения")
    for group in components(all_edges):
        if len(group)>1 or group[0] in all_edges[group[0]]:
            if not any(set(c["nodes"])==set(group) for c in cycles):
                report(cycles,"review",group,"Цикл включает качественные связи; требуется анализ")
    changed = []
    for k,r in defs.items():
        n = nodes[k]
        values[k] = serialize(values[k])
        method = "unknown" if values[k] is None else "computed"
        if n["probability"]!=values[k] or n["probability_method"]!=method:
            n.update(probability=values[k],probability_method=method,revision=n["revision"]+1)
            changed.append(k)
    return dict(session_id=db["sessions"][-1]["id"],issues=issues,cycles=cycles,changed=changed)
