import json,os,collections as C
FL=os.environ['FL_ROOT']+'/fl2'
P=['P1-platform','P2-governance','P3-applications-a','P4-applications-b']
L=lambda *p:json.load(open(os.path.join(FL,*p)))
out={'partitions':{}}
repo_of={}
maturity={};risks=C.defaultdict(list);deps={};caps={};unc=C.Counter();blocking=[]
for p in P:
    if not os.path.exists(f'{FL}/reports/{p}/uncertainty-json/uncertainty.json'): continue
    arts=L('packets',p,'payload','artifact-records.json')
    for a in arts: repo_of[a['artifact_id']]=a['repository_id']
    pass
    pk=L('packets',p,'packet.json')
    out['partitions'][p]={'packet_id':pk.get('packet_id'),'semantic_hash':pk.get('semantic_hash'),'artifacts':len(arts),
        'validation':L('receipts',f'validate-{p}.json')['status'],'determinism':(L('receipts',f'determinism-{p}.json')['status'] if os.path.getsize(f'{FL}/receipts/determinism-{p}.json') else 'PENDING') if os.path.exists(f'{FL}/receipts/determinism-{p}.json') else 'NOT_RUN'}
    import csv
    for row in csv.DictReader(open(f'{FL}/reports/{p}/maturity-csv/maturity-scorecard.csv')): maturity[row['subject_id']]=row
    for r in L('packets',p,'payload','risks.json'): risks[(r.get('subject_id'),r.get('category'),r.get('severity'))].append(p)
    for r in L('reports',p,'dependency-resolution-json','dependency-resolution.json')['relations']:
        k=(r.get('consumer_repository_id'),r.get('producer_repository_id'),tuple(r.get('coupled_repository_ids',[])))
        deps[k]={**{x:r.get(x) for x in ('status','direction_basis','revision_status','observed_producer_revision','consumer_pins','reason')},'partition':p}
    for c in L('reports',p,'capability-discovery-json','capability-discovery.json')['capabilities']:
        ids=[(i['repository_id'] if isinstance(i,dict) else repo_of.get(i,i)) for i in c['interfaces']+c['implementations']]
        repos=sorted(set(ids))
        impl_scopes=sorted({i.get('evidence_scope') for i in c['implementations'] if isinstance(i,dict)})
        caps[c['capability_id']]={'name':c['name'],'repos':repos,'notes':c['notes'],'prod':c['production_implementation'],'impl_scopes':impl_scopes,'overlaps':len(c['suspected_overlaps']),'gaps':[g['gap_type'] for g in c['integration_gaps'] if not g.get('withheld')]}
    u=L('reports',p,'uncertainty-json','uncertainty.json')
    unc.update({f'{p}:{k}':v for k,v in u['counts_by_category'].items()})
    for d,v in u['by_decision'].items(): blocking.append({'partition':p,'decision':d,'detail':v if len(json.dumps(v))<600 else str(v)[:600]})
out['maturity']=sorted(({'repo':k,'score':int(v['score']),'band':v['band'],**{x:int(v[x]) for x in v if x not in('subject_id','score','maximum_score','band')}} for k,v in maturity.items()),key=lambda x:-x['score'])
out['risk_counts']=C.Counter(f'{c}/{s}' for (_,c,s) in risks)
out['risks_by_repo']={}
for (sub,c,s) in risks: out['risks_by_repo'].setdefault(sub,[]).append(f'{s}:{c}')
out['dependencies']=[{'consumer':k[0],'producer':k[1],'coupled':list(k[2]),**v} for k,v in deps.items()]
out['capabilities']=caps
out['capability_by_repo']=C.Counter(r for c in caps.values() for r in c['repos'])
out['uncertainty_counts']=unc
out['decision_blocking']=blocking
json.dump(out,open(f'{FL}/ana/analysis.json','w'),indent=1,default=list)
print(json.dumps({k:out[k] for k in ('partitions','risk_counts','uncertainty_counts','capability_by_repo')},indent=1,default=list))
