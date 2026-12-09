"""Derive the operational observation scope from the canonical repository
registry: lifecycle `current` only. Raw organization enumeration is recorded
for completeness, never used as scope."""
import json,sys,yaml,hashlib
reg_path,reg_source,inv_path,out_path=sys.argv[1:5]
raw=open(reg_path,'rb').read()
reg=yaml.safe_load(raw)
inv=json.load(open(inv_path))
entries={e['coordinate']['repository']:e for e in reg['repositories']}
hosted={r['full_name'].split('/')[1]:r for r in inv['repositories']}
scope=[];out=[];unregistered=[]
for name,r in sorted(hosted.items()):
    e=entries.get(name)
    if e is None: unregistered.append(name); continue
    (scope if e['lifecycle']=='current' else out).append({'repository':name,'registry_id':e['id'],'lifecycle':e['lifecycle'],'freeze_status':r['freeze_status']})
json.dump({'schema':'first-light.observation-scope/v1','scope_rule':'repository_registry lifecycle == current',
 'registry':{'artifact_id':reg['artifact_id'],'source':reg_source,'sha256':hashlib.sha256(raw).hexdigest()},
 'in_scope':scope,'out_of_scope_by_lifecycle':out,'hosted_but_unregistered':unregistered,
 'registered_but_not_hosted':sorted(set(entries)-set(hosted))},open(out_path,'w'),indent=1)
print(len(scope),'in scope;',[(o['repository'],o['lifecycle']) for o in out],'out; unregistered',unregistered)
