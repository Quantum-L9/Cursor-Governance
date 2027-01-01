import json,sys,os,tempfile,copy,subprocess
from pathlib import Path
D="/tmp/claude-0/s/037284273918/scratchpad/e5dev/skills/l9-architecture-expression"
sys.path[:0]=[D+"/tests",D+"/scripts"]
A="/root/.l9/authority/.github"; C="/home/user/quantum-l9/l9-semantic-compiler-engine"
os.environ.update(L9_SEMANTIC_COMPILER_SRC=C,L9_AUTHORITY_ROOT=A)
import specimens as S, evidence_groups as G, expression_fidelity as F
R="d00784301547a2e3fd97ff2fbb36b22093d7deff"
for n in (0,400):
    made=S.dependency(Path(tempfile.mkdtemp()),R,Path(A)); cs=made.files["conformance/fixture-cases.yaml"]["fixture_cases"]
    for i in range(n):
        c=copy.deepcopy(cs[0]); c["id"]=f"tally.more_{i}"; c["when"]["steps"][0]["request"]={"entries":[i,i+1,5]}; c["expect"]["assertions"][0]["operand"]=2*i+6
        if i==200: c["when"]["steps"][0]["request"]["priority"]=7
        cs.append(c)
    made.write(); pack=F.open_pack(made.pack); rev=F.Review(); F.check_decisions(pack,None,None,rev)
    rows=rev.items["values_absent_from_their_evidence"]
    ops={str(o.get("id")) for o in F.public_operations(pack.topology)}
    g,l=G.grouped(rows,G.TestData(pack.visible,ops)); print(n,len(rows),len(l),len(g),len(json.dumps(g)))
    for x in g:
        if "fixture" in x["artifact"]: print(json.dumps(x)[:400])
