"""Derive the operational observation scope from the ADMITTED canonical
repository registry: lifecycle `current` only.

The admitted revision is the registry whose sha256 the highest admitted
Semantic Foundation release record lists (README status ADMITTED, HASHES.sha256).
A candidate registry change is not admitted authority and is never read here.
Raw organization enumeration is used only to report completeness gaps.

Operator decisions that the admitted registry does not yet carry are applied
only when passed explicitly (--operator-decision NAME=REASON) and are reported
apart from the registry, never as registry authority.

usage: scope.py <dot-github checkout> <inventory.json> <out.json> [--operator-decision NAME=REASON ...]
"""
import hashlib,json,os,re,subprocess,sys,yaml
dot,inv_path,out_path=sys.argv[1:4]
ops=dict(a.split('=',1) for a in sys.argv[5::2]) if '--operator-decision' in sys.argv else {}
def git(*a): return subprocess.run(['git','-C',dot,*a],capture_output=True,text=True,check=True).stdout
ref='origin/main'
rels=sorted((d for d in git('ls-tree','--name-only',ref,'docs/semantic-foundation/').split() if re.search(r'/v\d+\.\d+\.\d+$',d)),
            key=lambda d:tuple(int(x) for x in d.rsplit('/v',1)[1].split('.')))
admitted=None
for d in reversed(rels):
    if 'Status: **ADMITTED' in git('show',f'{ref}:{d}/README.md'): admitted=d;break
if admitted is None: sys.exit('no admitted Semantic Foundation release on main: scope UNRESOLVED')
want=[l.split()[0] for l in git('show',f'{ref}:{admitted}/HASHES.sha256').splitlines() if l.endswith('./semantics/repository_registry.yaml')][0]
# the newest main commit whose registry bytes equal the admitted digest
for c in git('log','--format=%H',ref,'--','semantics/repository_registry.yaml').split()+[git('rev-parse',ref).strip()]:
    raw=subprocess.run(['git','-C',dot,'show',f'{c}:semantics/repository_registry.yaml'],capture_output=True,check=True).stdout
    if hashlib.sha256(raw).hexdigest()==want: commit=c;break
else: sys.exit(f'admitted registry digest {want} not found on {ref}: scope UNRESOLVED')
reg=yaml.safe_load(raw); inv=json.load(open(inv_path))
entries={e['coordinate']['repository']:e for e in reg['repositories']}
hosted={r['full_name'].split('/')[1]:r for r in inv['repositories']}
scope=[];by_lifecycle=[];by_operator=[];unregistered=[]
for name,r in sorted(hosted.items()):
    e=entries.get(name)
    if e is None: unregistered.append(name);continue
    row={'repository':name,'registry_id':e['id'],'admitted_lifecycle':e['lifecycle'],'freeze_status':r['freeze_status']}
    if e['lifecycle']!='current': by_lifecycle.append(row)
    elif name in ops: by_operator.append({**row,'operator_decision':ops[name]})
    else: scope.append(row)
json.dump({'schema':'first-light.observation-scope/v2','scope_rule':'admitted repository_registry lifecycle == current, minus explicit operator decisions',
 'registry':{'artifact_id':reg['artifact_id'],'admitted_release':admitted,'commit':commit,'sha256':want,'read_from':ref},
 'in_scope':scope,'out_of_scope_by_admitted_lifecycle':by_lifecycle,'out_of_scope_by_operator_decision':by_operator,
 'hosted_but_unregistered':unregistered,'registered_but_not_hosted':sorted(set(entries)-set(hosted))},open(out_path,'w'),indent=1)
print(f'{len(scope)} in scope; admitted {admitted} @ {commit[:9]}; lifecycle-excluded',[r['repository'] for r in by_lifecycle],'operator-excluded',[r['repository'] for r in by_operator],'unregistered',unregistered)
