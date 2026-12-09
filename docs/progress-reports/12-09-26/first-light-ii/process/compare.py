import json,sys,collections as C
A,B,OUT=sys.argv[1],sys.argv[2],sys.argv[3]
a=json.load(open(A));b=json.load(open(B))
def capkind(cid): return cid.split(':')[1] if cid.count(':')>=2 else cid
def capstats(x):
    caps=x['capabilities']
    return {'total':len(caps),'by_kind':dict(C.Counter(capkind(k) for k in caps)),
            'production_implementation':sum(1 for c in caps.values() if c['prod']),
            'with_suspected_overlap':sum(1 for c in caps.values() if c['overlaps']),
            'integration_gaps':dict(C.Counter(g for c in caps.values() for g in c['gaps']))}
def depstats(x):
    d=x['dependencies']
    return {'total':len(d),'by_status':dict(C.Counter(r['status'] for r in d)),
            'by_direction_basis':dict(C.Counter(r['direction_basis'] for r in d)),
            'by_revision_status':dict(C.Counter(r['revision_status'] for r in d)),
            'with_consumer_pins':sum(1 for r in d if r.get('consumer_pins'))}
def unc(x):
    t=C.Counter()
    for k,v in x['uncertainty_counts'].items(): t[k.split(':',1)[1]]+=v
    return dict(t)
def risk(x): return dict(x['risk_counts'])
def delta(p,q):
    ks=sorted(set(p)|set(q)); return {k:{'before':p.get(k,0),'after':q.get(k,0),'change':q.get(k,0)-p.get(k,0)} for k in ks}
def flat(d,pre=''):
    o={}
    for k,v in d.items():
        if isinstance(v,dict): o.update(flat(v,pre+k+'.'))
        else: o[pre+k]=v
    return o
res={'schema':'first-light.comparison/v1','before':A,'after':B,
 'partitions':{p:{'before':a['partitions'].get(p),'after':b['partitions'].get(p)} for p in sorted(set(a['partitions'])|set(b['partitions']))},
 'capabilities':delta(flat(capstats(a)),flat(capstats(b))),
 'dependencies':delta(flat(depstats(a)),flat(depstats(b))),
 'risks':delta(risk(a),risk(b)),
 'uncertainty':delta(unc(a),unc(b))}
# dependency relations that changed status, keyed by consumer/producer/coupled
key=lambda r:(r['consumer'],r['producer'],tuple(r['coupled']),r['partition'])
da={key(r):r for r in a['dependencies']}; db={key(r):r for r in b['dependencies']}
res['dependency_relations_new']=[db[k] for k in db if k not in da]
res['dependency_relations_gone']=[da[k] for k in da if k not in db]
res['dependency_relations_changed']=[{'before':da[k],'after':db[k]} for k in da if k in db and {x:da[k].get(x) for x in ('status','direction_basis','revision_status','consumer_pins')}!={x:db[k].get(x) for x in ('status','direction_basis','revision_status','consumer_pins')}]
ra={(s,c) for s,v in a['risks_by_repo'].items() for c in v}; rb={(s,c) for s,v in b['risks_by_repo'].items() for c in v}
res['risks_retired']=sorted(f'{s} {c}' for s,c in ra-rb); res['risks_new']=sorted(f'{s} {c}' for s,c in rb-ra)
json.dump(res,open(OUT,'w'),indent=1,default=list)
for sec in ('capabilities','dependencies','risks','uncertainty'):
    print('##',sec)
    for k,v in res[sec].items():
        if v['change']: print(f"  {k}: {v['before']} -> {v['after']} ({v['change']:+d})")
print('relations new',len(res['dependency_relations_new']),'gone',len(res['dependency_relations_gone']),'changed',len(res['dependency_relations_changed']))
print('risks retired',len(res['risks_retired']),'new',len(res['risks_new']))
