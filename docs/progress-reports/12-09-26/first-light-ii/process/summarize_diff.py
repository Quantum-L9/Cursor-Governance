import json,sys,collections as C
d=json.load(open(sys.argv[1]));df=d['differential']
art_repo={}
for side in ('fl2','fl3'):
    pass
def repo_of(c):
    for l in c.get('source_locations',[]):
        pk=l.get('packet_id')
    s=c['subject_id']
    return s if s.startswith('repo:') else None
def fam(c): return c['predicate'].split('.')[0]
def sig(c): return (c.get('raw_value'),json.dumps(c.get('value'),sort_keys=True),c.get('interpretation'),c.get('conflict_status'),c.get('projection_status'),tuple(sorted(c.get('projected_entity_ids',[]))))
def paths(c): return {l.get('source_path') for l in c.get('source_locations',[])}
out={'added':C.Counter(),'removed':C.Counter(),'value_changed':C.Counter(),'reread_only':C.Counter()}
material=[]
KEY=('package.','workflow.','capability','http','contract','api.','export','dependency','governance.','ci.')
for c in df['added']:
    out['added'][c['predicate']]+=1
    if any(k in c['predicate'] for k in KEY): material.append(('added',c))
for c in df['removed']:
    out['removed'][c['predicate']]+=1
    if any(k in c['predicate'] for k in KEY): material.append(('removed',c))
for x in df['changed']:
    b,a=x['before'],x['after']
    if sig(b)!=sig(a) or paths(b)!=paths(a):
        out['value_changed'][a['predicate']]+=1
        if any(k in a['predicate'] for k in KEY): material.append(('changed',a))
    else: out['reread_only'][a['predicate']]+=1
res={'before':d['before'],'after':d['after'],'policy_changed':df['predicate_policy_changed'],
     'totals':{k:sum(v.values()) for k,v in out.items()},
     'by_predicate':{k:dict(v.most_common(15)) for k,v in out.items()},
     'material':[{'kind':k,'predicate':c['predicate'],'subject':c['subject_id'],'value':c.get('raw_value'),
                  'paths':sorted(p for p in paths(c) if p)[:3],
                  'revisions':sorted({l.get('source_revision') for l in c.get('source_locations',[])})[:2]} for k,c in material]}
json.dump(res,open(sys.argv[2],'w'),indent=1)
print(json.dumps(res['totals']));print('material',len(material),C.Counter((k,c['predicate']) for k,c in material).most_common(20))
