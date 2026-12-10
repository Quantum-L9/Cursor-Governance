import json,subprocess,os,time
def _fl_root():
    # FIND-SEMGREP #2636: FL_ROOT reaches the node argv below, so it is validated once
    # (an absolute path to an existing directory; it cannot start with '-') before use.
    root=os.environ['FL_ROOT']
    if not os.path.isabs(root) or not os.path.isdir(root):
        raise SystemExit(f'FL_ROOT must be an absolute path to an existing directory: {root!r}')
    return os.path.normpath(root)
FL_ROOT=_fl_root()
FL=FL_ROOT+'/fl3'
CLI=FL_ROOT+'/fl2/install/meta/node_modules/l9-meta-injector/scripts/repository-model-cli.js'
inv=json.load(open(f'{FL}/out/revision-inventory.json'))
os.makedirs(f'{FL}/rmp',exist_ok=True)
res=[]
for r in inv['repositories']:
    name=r['full_name']; short=name.split('/')[1]; out=f'{FL}/rmp/{short}'
    if not r['frozen_revision']:
        res.append({"repository":name,"status":"NOT_OBSERVED","reason":"empty repository: no default-branch revision exists"}); continue
    if os.path.exists(f'{out}/manifest.json') or (os.path.isdir(out) and os.listdir(out)):
        res.append({"repository":name,"status":"SKIPPED_EXISTING"}); continue
    base=['node',CLI,r['checkout'],'--name',name,'--revision',f"git:{r['frozen_revision']}",'--out',out]
    attempts=[]
    for mode,extra in (("semantics_bound",['--semantics-root',FL_ROOT+'/fl3/src/.github']),("unbound",[])):
        t=time.time()
        try: p=subprocess.run(base+extra,capture_output=True,text=True,timeout=1200); rc=p.returncode; err=(p.stderr or p.stdout)[-600:]
        except subprocess.TimeoutExpired: rc='timeout'; err='timeout after 1200s'
        attempts.append({"mode":mode,"exit":rc,"seconds":round(time.time()-t,1),"tail":err.strip()})
        if rc==0: break
        subprocess.run(['rm','-rf','--',out])
    ok=attempts[-1]['exit']==0
    res.append({"repository":name,"revision":r['frozen_revision'],"status":"EMITTED" if ok else "OBSERVATION_FAILED","mode":attempts[-1]['mode'] if ok else None,"attempts":attempts})
    print(name,res[-1]['status'],res[-1].get('mode'),flush=True)
json.dump({"schema":"first-light.rmp-emission/v1","producer":"l9-meta-injector 4.6.0 (released tag v4.6.0 d2aa9e6; npm pack sha256 8e757dbe5b94d7f5436057f012b180437509e7c7f1a7661c7966c9578c9b2f31)","results":res},open(f'{FL}/out/rmp-emission-receipt.json','w'),indent=2)
print("DONE")
