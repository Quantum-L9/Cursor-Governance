import json,subprocess,os,datetime
S=os.environ['FL_ROOT']+''
old={r['full_name']:r for r in json.load(open(f'{S}/fl/out/revision-inventory.json'))['repositories']}
names=json.load(open(f'{S}/fl3/repos.json'))
repos=[];now=datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
for n in names:
    short=n.split('/')[1]
    p=subprocess.run(['git','ls-remote',f'https://github.com/{n}','HEAD'],capture_output=True,text=True,timeout=120)
    head=p.stdout.split()[0] if p.returncode==0 and p.stdout.strip() else None
    o=old.get(n,{})
    if head is None:
        repos.append({'full_name':n,'frozen_revision':None,'freeze_status':'EMPTY_OR_UNREADABLE','ls_remote_exit':p.returncode,'checkout':None});continue
    if head==o.get('frozen_revision'):
        src=f'{S}/fl/src/{short}';st='UNCHANGED_SINCE_FIRST_LIGHT'
    else:
        src=f'{S}/fl3/src/{short}'
        if not os.path.isdir(src+'/.git'):
            subprocess.run(['git','init','-q',src],check=True)
            f=subprocess.run(['git','-C',src,'fetch','-q','--depth','1','--no-tags',f'https://github.com/{n}',head],capture_output=True,text=True,timeout=1800,env={**os.environ,'GIT_LFS_SKIP_SMUDGE':'1'})
            if f.returncode!=0: repos.append({'full_name':n,'frozen_revision':head,'freeze_status':'FETCH_FAILED','error':f.stderr[-300:],'checkout':None});continue
            subprocess.run(['git','-C',src,'-c','advice.detachedHead=false','checkout','-q',head],check=True)
        st='CHANGED_SINCE_FIRST_LIGHT'
    got=subprocess.run(['git','-C',src,'rev-parse','HEAD'],capture_output=True,text=True).stdout.strip()
    repos.append({'full_name':n,'frozen_revision':head,'first_light_revision':o.get('frozen_revision'),'freeze_status':st if got==head else 'CHECKOUT_MISMATCH','checkout':src})
    print(n,repos[-1]['freeze_status'],flush=True)
json.dump({'schema':'first-light.revision-inventory/v1','organization':'Quantum-L9','enumerated_via':'claude-code-remote list_repos (61, has_more=false)','head_verification':'git ls-remote HEAD; checkout rev-parse equals it','frozen_at_utc':now,'repository_count':len(repos),'repositories':repos},open(f'{S}/fl3/out/revision-inventory.json','w'),indent=1)
print('DONE')
