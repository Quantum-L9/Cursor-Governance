import json,os,sys,tempfile
from pathlib import Path
SK="/tmp/claude-0/s/037284273918/scratchpad/e5dev/skills/l9-architecture-expression"; A="/root/.l9/authority/.github"
C="/home/user/quantum-l9/l9-semantic-compiler-engine"
os.environ.update(L9_SEMANTIC_COMPILER_SRC=C,L9_AUTHORITY_ROOT=A); sys.path[:0]=[SK+"/tests",SK+"/scripts"]
import specimens as S, subprocess
for kind in sys.argv[1:]:
    made=getattr(S,kind)(Path(tempfile.mkdtemp()),"d00784301547a2e3fd97ff2fbb36b22093d7deff",Path(A)).write()
    r=subprocess.run([sys.executable,"-B",SK+"/scripts/qualify_compiler_input.py","qualify",str(made.pack),"--reference-donor",str(made.donor)],capture_output=True,text=True)
    print("##",kind,json.loads(r.stdout)["outcome"] if r.stdout else r.stderr[-500:])
    rep=json.loads(r.stdout); print(json.dumps(rep["weakened_rules"])[:1500]); print(rep["for_review"].get("weaker_rules_no_call_notices")); continue
    print(list(d))
    for c in d["fixture_cases"][:2]: print(json.dumps(c)[:1600])
    print({k:d[k] for k in d if "surface" in k or "port" in k})
