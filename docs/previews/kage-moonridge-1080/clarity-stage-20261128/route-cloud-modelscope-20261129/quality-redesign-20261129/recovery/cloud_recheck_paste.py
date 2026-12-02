from pathlib import Path
import importlib.util, json, subprocess, urllib.request

root = Path('/mnt/workspace/kage-h3-cloud')
deploy = Path('/mnt/workspace/kage-h3-deploy')
result = {'read_only': True, 'cloud_dir': root.is_dir(), 'deploy_dir': deploy.is_dir(),
          'comfy_main': (root/'ComfyUI/main.py').is_file()}

def run(args):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=15)
        return (p.stdout.strip() if p.returncode == 0 else 'failed, exit ' + str(p.returncode))[:500]
    except Exception as e:
        return type(e).__name__

result['venv_python'] = run([str(root/'.venv/bin/python'), '--version'])
result['gpu_name_total_free_MiB'] = run(['nvidia-smi',
    '--query-gpu=name,memory.total,memory.free', '--format=csv,noheader,nounits'])
result['models_size_only'] = {}
for name, expected in {
    'unet/minimax_h3_fl2va_turbo_Q4_K_M.gguf': 11388228544,
    'vae/minimax_h3_video_vae_int8_convrot.safetensors': 2811065184,
    'vae/minimax_h3_audio_vae_fp32.safetensors': 605254808,
}.items():
    p = root/'ComfyUI/models'/name
    try:
        result['models_size_only'][p.name] = 'size_ok' if p.stat().st_size == expected else 'size_mismatch'
    except OSError:
        result['models_size_only'][p.name] = 'missing_or_unreadable'

try:
    spec = importlib.util.spec_from_file_location('kage_restart_preflight', deploy/'preflight.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    cg = module.cgroup_memory()
    host = module.parse_meminfo(Path('/proc/meminfo').read_text()).get('MemAvailable')
    raw = cg.get('effective_headroom_bytes')
    estimate = cg.get('effective_available_bytes', raw)
    values = [v for v in (host, estimate) if v is not None]
    gib = lambda v: None if v is None else round(v/1024**3, 2)
    result['ram_GiB'] = {'raw_container_headroom': gib(raw),
        'available_estimate': gib(min(values)) if values else None,
        'cache_fix_present': 'effective_available_bytes' in cg}
except Exception as e:
    result['ram_GiB'] = {'check_error': type(e).__name__}

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise RuntimeError('redirect refused')

try:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    with opener.open('http://127.0.0.1:8191/queue', timeout=3) as response:
        q = json.loads(response.read(1048576))
    result['service_8191'] = {'running': len(q['queue_running']), 'pending': len(q['queue_pending'])}
except Exception as e:
    result['service_8191'] = 'unreachable_or_unverified: ' + type(e).__name__

print(json.dumps(result, ensure_ascii=False, indent=2))
