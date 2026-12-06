"""Finite probability operations. All numeric input is interpreted as decimal."""
from fractions import Fraction
from .data import require

def number(x):
    return Fraction(str(x))

def bounds(x):
    if isinstance(x,dict):
        return number(x["low"]), number(x["high"])
    return number(x), number(x)

def serialize(value):
    if isinstance(value, Fraction):
        return float(value)
    if isinstance(value, dict):
        return {key:serialize(bound) for key,bound in value.items()}
    return value

def output(low, high):
    require(0 <= low <= high <= 1, "Inconsistent probability constraints")
    return low if low == high else {"low":low,"high":high}

ARITY = {"copy":1,"not":1,"mix":2,"and_ind":2,"or_ind":2,"and_cond":2,
         "and_bounds":2,"or_disjoint":2,"or":3,"xor":3,"conditional":2,"difference":2}
CHECKS = {"subset","partition","equal_check","not_check"}

def exact_value(r, values):
    op = r["op"]
    require(op in ARITY and len(values)==ARITY[op], f"Unknown operation or wrong arity: {op}")
    if any(v is None for v in values):
        return None
    a,b = bounds(values[0])
    if op=="copy": return output(a,b)
    if op=="not": return output(1-b,1-a)
    c,d = bounds(values[1])
    if op=="mix":
        w = number(r["weight"])
        return output(w*a+(1-w)*c,w*b+(1-w)*d)
    if op in ("and_ind","and_cond"): return output(a*c,b*d)
    if op=="or_ind": return output(1-(1-a)*(1-c),1-(1-b)*(1-d))
    if op=="and_bounds": return output(max(0,a+c-1),min(b,d))
    if op=="or_disjoint": return output(a+c,b+d)
    if any(isinstance(v,dict) for v in values):
        return None  # These quotients and joint constraints need point inputs in v1.
    if op=="conditional":
        require(a<=c,"Joint probability exceeds conditioning event")
        if c==0: return None
        return output(a/c,a/c)
    if op=="difference":
        require(c<=a,"Intersection exceeds first marginal")
        return output(a-c,a-c)
    joint = number(values[2])
    require(max(0,a+c-1)<=joint<=min(a,c),"Impossible joint probability")
    result = a+c-(2 if op=="xor" else 1)*joint
    return output(result,result)

def evaluate(r, values):
    return serialize(exact_value(r,values))

def check(r, values, target):
    op = r["op"]
    if op!="partition":
        require(len(values)==1,f"Invalid constraint {op}")
    if None in values or target is None: return False
    a,b = bounds(target)
    pairs = [bounds(v) for v in values]
    c,d = pairs[0]
    if op=="partition":
        c,d = (sum(x) for x in zip(*pairs))
        require(c<=1<=d,"Incomplete partition")
    elif op=="subset": require(c<=b,"Subset exceeds superset")
    elif op=="equal_check": require(max(a,c)<=min(b,d),"Inconsistent equivalence")
    elif op=="not_check": require(max(a,1-d)<=min(b,1-c),"Inconsistent complement")
    return True
