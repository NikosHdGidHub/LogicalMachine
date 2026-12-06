import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from pke.data import validate,ROOT
from pke.engine import recalculate
from pke.graph import components
from pke.math import evaluate,check
from pke.session import apply
from pke.store import read,encode,save,restore,seal,digest

class Math(unittest.TestCase):
    def op(self,op,*args):return evaluate({"op":op},args)
    def test_examples(self):
        for op,args,expected in [
            ("and_ind",[.9,.9],.81),("or_ind",[.9,.9],.99),("not",[.9],.1),
            ("and_bounds",[.9,.9],{"low":.8,"high":.9}),("and_cond",[.6,.8],.48),
            ("conditional",[.48,.6],.8),("conditional",[0,0],None),("or_disjoint",[.2,.7],.9),
            ("xor",[.2,.4,.1],.4),("or",[.2,.4,.1],.5),("difference",[.4,.1],.3),
            ("not",[{"low":.2,"high":.7}],{"low":.3,"high":.8})]:
            with self.subTest(op=op):self.assertEqual(self.op(op,*args),expected)
    def test_impossible(self):
        for op,args in [("or",[.8,.8,.2]),("conditional",[.6,.5]),("or_disjoint",[.8,.8]),("eval",[])]:
            with self.assertRaises(ValueError):self.op(op,*args)
    def test_constraints(self):
        for op,args,target in [("partition",[.2,.1],1),("subset",[.9],.7),("equal_check",[.9],.8),("not_check",[.9],.2)]:
            with self.assertRaises(ValueError):check({"op":op},args,target)

class Ledger(unittest.TestCase):
    def setUp(self):
        self.db=read(ROOT/"knowledge.json")
        self.patch=read(ROOT/"examples/session.json")
    def test_schema(self):
        from pke.data import SCHEMA
        SCHEMA.check_schema(SCHEMA.schema)
        validate(self.db)
    def test_invalid_structure(self):
        for fields in [dict(id="A"),dict(parents=[]),dict(parents=["missing"]),dict(parents=["V"]),dict(generation=72),dict(source_refs=["C"]),dict(probability=90),dict(probability={"low":.9,"high":.1})]:
            db=deepcopy(self.db)
            next(n for n in db["nodes"] if n["id"]=="U").update(fields)
            with self.subTest(fields=fields),self.assertRaises(ValueError):validate(db)
    def test_cross_branch_cascade_history(self):
        new=apply(self.db,self.patch)
        before=deepcopy(new)
        r=recalculate(new)
        nodes=validate(new)
        self.assertEqual(nodes["FAIL"]["probability"],.28)
        self.assertEqual(nodes["FAIL"]["ai_probability"],.9)
        self.assertIn("BOTH",r["changed"])
        self.assertEqual(r["session_id"],"S3")
        new["recalculation_history"].append(r)
        seal(before,new,"engine","S3")
        self.assertEqual(restore(new,3),self.db)
        self.assertEqual([x["actor"] for x in new["history"][-2:]],["ai","engine"])
        self.assertEqual(recalculate(new)["changed"],[])
    def test_cycles(self):
        r=recalculate(self.db)
        self.assertEqual({c["status"] for c in r["cycles"]},{"solved","ambiguous"})
        nodes=validate(self.db)
        self.assertEqual(nodes["RETURN"]["probability"],.9)
        self.assertIsNone(nodes["U"]["probability"])
        next(r for r in self.db["relations"] if r["id"]=="v")["op"]="not"
        r=recalculate(self.db)
        self.assertIn("oscillatory",[c["status"] for c in r["cycles"]])
        self.assertEqual(nodes["U"]["probability"],.5)
    def test_invalid_formula_or_duplicate(self):
        r=self.db["relations"][0]
        for patch in [dict(target="A"),dict(target="NONE"),dict(space="unknown"),dict(op="__import__('os')"),dict(inputs=["TX","TX"]),dict(kind="guess")]:
            db=deepcopy(self.db);db["relations"][0].update(patch)
            with self.assertRaises(ValueError):recalculate(db)
    def test_shared_evidence(self):
        # Distinct IDs but the second operand copies the first, hence shares its evidence.
        db=self.db; target=next(n for n in db["nodes"] if n["id"]=="RX")
        db["relations"].append(dict(db["relations"][0],id="duplicate",inputs=["TX"],target=target["id"],op="copy"))
        with self.assertRaisesRegex(ValueError,"repeated evidence"):recalculate(db)
    def test_axiom_and_session_integrity(self):
        for change in [dict(id="A",ai_probability=.8),dict(id="TX",parents=["C"])]:
            self.patch["updates"]=[change]
            with self.assertRaises(ValueError):apply(self.db,self.patch)
        self.patch["base"]="stale"
        with self.assertRaises(ValueError):apply(self.db,self.patch)
    def test_add_and_restore(self):
        n=dict(self.db["nodes"][-1],id="Q2",session_id="S3",revision=1)
        self.patch["nodes"]=[n]
        new=apply(self.db,self.patch)
        self.assertIn("Q2",validate(new))
        self.assertEqual(restore(new,3),self.db)
        self.assertEqual(restore(new,0)["nodes"],[])
    def test_storage(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"db";path.write_bytes(encode(self.db))
            new=apply(self.db,self.patch);save(path,self.db,new)
            self.assertEqual(read(str(path)+".bak"),self.db)
            with self.assertRaises(ValueError):save(path,self.db,new)
            invalid=deepcopy(new);invalid["nodes"][0]["probability"]=0
            with self.assertRaises(ValueError):save(path,new,invalid)
            self.assertEqual(read(path),new)
            path.write_text("{bad")
            with self.assertRaises(ValueError):read(path)
    def test_deep(self):
        graph={str(i):[str(i+1)] for i in range(5000)};graph["5000"]=[]
        self.assertEqual(len(list(components(graph))),5001)
