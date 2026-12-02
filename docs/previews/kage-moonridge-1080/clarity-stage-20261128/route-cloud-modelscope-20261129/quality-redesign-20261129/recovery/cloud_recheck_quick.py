# Paste inside: python - <<'PY' ... PY. Standard library only; no inference.
import datetime, json, pathlib, re, socket, subprocess, urllib.request, uuid
P = pathlib.Path
root = P('/mnt/workspace/kage-h3-cloud')
def read(p):
    try: return p.read_text()[:262144].strip()
    except (OSError, UnicodeError): return ''
def info(p):
    try: return {'exists': p.is_file(), 'bytes': p.stat().st_size}
    except OSError: return {'exists': False, 'bytes': None}
r = {'read_only_workload': True, 'root_exists': root.is_dir(), 'venv_python': info(root/'.venv/bin/python'),
     'comfy_main': info(root/'ComfyUI/main.py'), 'deploy_exists': P('/mnt/workspace/kage-h3-deploy').is_dir(),
     'fresh_sha_verified': False, 'models': [], 'ram': {}, 'gpu': [], 'queue': {'state': 'not_listening'}}
try:
    p=subprocess.run([str(root/'.venv/bin/python'),'-I','-S','-B','-c',"import sys; print('.'.join(map(str,sys.version_info[:3])))"],capture_output=True,text=True,timeout=4)
    r['venv_interpreter_runs']=p.returncode==0 and re.fullmatch(r'\d+\.\d+\.\d+',p.stdout.strip()) is not None
except (OSError,subprocess.TimeoutExpired): r['venv_interpreter_runs']=False
for name, size in [('unet/minimax_h3_fl2va_turbo_Q4_K_M.gguf',11388228544),
                  ('vae/minimax_h3_video_vae_int8_convrot.safetensors',2811065184),
                  ('vae/minimax_h3_audio_vae_fp32.safetensors',605254808)]:
    item=info(root/'ComfyUI/models'/name); item.update(name=name, size_matches=item['bytes']==size); r['models'].append(item)
host = re.search(r'^MemAvailable:\s+(\d+) kB', read(P('/proc/meminfo')), re.M)
available, levels, choices = ([int(host[1])*1024] if host else []), [], []
for line in read(P('/proc/self/cgroup')).splitlines():
    bits=line.split(':',2)
    if len(bits)!=3: continue
    for mountline in read(P('/proc/self/mountinfo')).splitlines():
        before, sep, after=mountline.partition(' - '); f,t=before.split(),after.split()
        if not sep or len(f)<5 or len(t)<3: continue
        v2=bits[1]=='' and t[0]=='cgroup2'; v1='memory' in bits[1].split(',') and t[0]=='cgroup' and 'memory' in t[2].split(',')
        if not(v1 or v2): continue
        mount=P(f[4].replace('\\040',' ')); rel=P(bits[2]); mroot=P(f[3].replace('\\040',' '))
        try: cur=mount/rel.relative_to(mroot)
        except ValueError: cur=mount/str(rel).lstrip('/')
        cur=cur.resolve(); mount=mount.resolve()
        if cur!=mount and mount not in cur.parents: cur=mount
        choices.append((cur,mount,v2))
if not choices:
    for p,v2 in [(P('/sys/fs/cgroup'),True),(P('/sys/fs/cgroup/memory'),False)]:
        if (p/('memory.max' if v2 else 'memory.limit_in_bytes')).is_file(): choices.append((p,p,v2))
seen=set()
for cur,mount,v2 in choices:
    for _ in range(64):
        cap=read(cur/('memory.max' if v2 else 'memory.limit_in_bytes')); used=read(cur/('memory.current' if v2 else 'memory.usage_in_bytes'))
        if cur not in seen and (cap or used):
            try:
                used=int(used); limit=None if cap=='max' or int(cap)>=2**60 else int(cap)
                if used<0 or (limit is not None and limit<0): raise ValueError()
                s=dict(x.split() for x in read(cur/'memory.stat').splitlines()); pre='' if v2 or not any(k.startswith('total_') for k in s) else 'total_'
                names=('inactive_file','file_dirty','file_writeback','shmem') if v2 else ('inactive_file','dirty','writeback','shmem')
                vals=[int(s[pre+k]) for k in names] if all(pre+k in s and s[pre+k].isdigit() for k in names) else [0,0,0,0]
                reclaim=min(used,max(0,vals[0]-sum(vals[1:])))
                if limit is not None:
                    raw=max(0,limit-used); est=min(limit,max(0,limit-used+reclaim)); levels.append({'raw':raw,'estimate':est}); available.append(est)
            except (ValueError,TypeError): levels.append({'raw':0,'estimate':0}); available.append(0)
            seen.add(cur)
        if cur==mount or mount not in cur.parents: break
        cur=cur.parent
gib=lambda v: round(v/1024**3,3) if v is not None else None
r['ram']={'raw_cgroup_gib':gib(min(x['raw'] for x in levels)) if levels else None,
          'available_estimate_gib':gib(min(available)) if available else None,'cgroup_cap_unverified':not bool(seen),'estimate_not_peak_guarantee':True}
try:
    p=subprocess.run(['nvidia-smi','--query-gpu=name,memory.total,memory.free','--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=6)
    for line in p.stdout[:16384].splitlines()[:16]:
        name,total,free=line.split(','); r['gpu'].append({'name':name.strip(),'total_gib':round(float(total)/1024,3),'free_gib':round(float(free)/1024,3)})
except (OSError,ValueError,subprocess.TimeoutExpired) as e: r['gpu_error']=type(e).__name__
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs): return None
try:
    with socket.create_connection(('127.0.0.1',8191),timeout=.8): pass
    r['queue']={'state':'listening_queue_unavailable'}
    opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    with opener.open('http://127.0.0.1:8191/queue',timeout=2) as response: data=json.loads(response.read(2097153))
    if not all(isinstance(data.get(k),list) for k in ('queue_running','queue_pending')): raise ValueError()
    r['queue']={'state':'observed','running':len(data['queue_running']),'pending':len(data['queue_pending'])}
except Exception as e: r['queue']['error']=type(e).__name__
try:
    out=P('/mnt/workspace/kage-h3-recovery'); out.mkdir(exist_ok=True)
    path=out/('quick-'+datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S-')+uuid.uuid4().hex[:8]+'.json')
    with path.open('x',encoding='utf-8') as f: json.dump(r,f,ensure_ascii=False,indent=2)
    r['report']=str(path)
except OSError as e: r['report_save_error']=type(e).__name__
print(json.dumps(r,ensure_ascii=False,separators=(',',':')))
