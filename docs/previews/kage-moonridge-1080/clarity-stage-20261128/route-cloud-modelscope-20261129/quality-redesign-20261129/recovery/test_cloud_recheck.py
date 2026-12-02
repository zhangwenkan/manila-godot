"""CPU/offline tests: false success, memory limits, bounded reads and non-mutation."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import runpy
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location('cloud_recheck', HERE / 'cloud_recheck.py')
check = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(check)
ID = '474ceaad-a4eb-4153-9217-0e881aa9caed'


def put(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value) if isinstance(value, dict) else value, encoding='utf-8')


class Checks(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def level(self, path, cap, used, stats, v2=True):
        put(path / ('memory.max' if v2 else 'memory.limit_in_bytes'), str(cap))
        put(path / ('memory.current' if v2 else 'memory.usage_in_bytes'), str(used))
        put(path / 'memory.stat', stats)

    def test_size_match_is_never_sha_verification(self):
        root, deploy = self.base/'root', self.base/'deploy'
        fake = (('unet/fake.gguf', 3, 'a'*64),)
        put(root/'ComfyUI/models/unet/fake.gguf', 'xyz')
        put(deploy/'models.json', {'models':[{'path':fake[0][0],'bytes':3,'sha256':'a'*64}]})
        with patch.object(check, 'MODELS', fake):
            result = check.models_info(root, deploy)
        self.assertTrue(result['files'][0]['size_matches'])
        self.assertFalse(result['files'][0]['current_sha_verified'])
        self.assertFalse(result['fresh_sha_check_performed'])

    def test_expected_manifest_is_not_historical_receipt(self):
        relative, size, digest = check.MODELS[0]
        p = self.base/'record.json'
        put(p, {'models':[{'path':relative,'bytes':size,'sha256':digest}]})
        row = check.receipt_summary(p)['claims'][0]
        self.assertEqual(row['claim'], 'expected_hash_or_unverified_record')

    def test_historical_verified_claim_not_current_verification(self):
        relative, size, _ = check.MODELS[0]
        p=self.base/'record.json'
        put(p, {'complete_files_sha_verified':True,'models':[{'path':relative,'bytes_present':size,'state':'verified'}]})
        row=check.receipt_summary(p)['claims'][0]
        self.assertEqual(row['claim'],'historical_sha_verification_claim')
        self.assertIsNone(row['sha256_recorded'])
        self.assertFalse(row['current_sha_verified_by_recheck'])

    def test_oversized_and_malformed_json_are_graceful(self):
        p=self.base/'record.json'
        put(p,'x'*101)
        with patch.object(check,'JSON_LIMIT',100):
            self.assertEqual(check.read_json(p)[1],'too_large')
        put(p,'{ invalid')
        self.assertIsNone(check.read_json(p)[0])

    def test_v1_recursive_counters_are_not_mixed_with_local(self):
        text='inactive_file 9999\ndirty 0\nwriteback 0\nshmem 0\ntotal_inactive_file 900\ntotal_dirty 10\ntotal_writeback 20\ntotal_shmem 30'
        result=check.memory_stat(text,1000,False)
        self.assertEqual(result['reclaimable_estimate_bytes'],840)

    def test_missing_counter_and_duplicate_fall_back_to_raw(self):
        for text in ('inactive_file 900\ndirty 0', 'inactive_file 9\ninactive_file 8\nfile_dirty 0\nfile_writeback 0\nshmem 0'):
            result=check.memory_stat(text,1000,True)
            self.assertFalse(result['reclaimable_estimate_valid'])
            self.assertEqual(result['reclaimable_estimate_bytes'],0)

    def test_over_limit_does_not_add_raw_after_clamp(self):
        p=self.base/'cg'
        self.level(p,1000,1100,'inactive_file 300\nfile_dirty 20\nfile_writeback 30\nshmem 50')
        result=check.memory_level(p,True)
        self.assertEqual(result['raw_headroom_bytes'],0)
        self.assertEqual(result['available_estimate_bytes'],100)

    def test_parent_limit_and_host_are_respected(self):
        proc,cg=self.base/'proc',self.base/'cg'
        stats='inactive_file 100\nfile_dirty 10\nfile_writeback 10\nshmem 0'
        self.level(cg,1000,900,stats)
        self.level(cg/'child',5000,3000,stats)
        put(proc/'meminfo','MemTotal: 100 kB\nMemAvailable: 20 kB\n')
        put(proc/'self/cgroup','0::/child')
        put(proc/'self/mountinfo',f'1 0 0:1 / {cg.as_posix()} rw - cgroup2 cgroup rw')
        result=check.memory_info(proc,cg)
        self.assertEqual(result['effective_available_estimate_bytes'],180)
        self.assertEqual(result['cgroup_raw_headroom_bytes'],100)

    def test_invalid_capacity_is_conservative(self):
        p=self.base/'cg'; self.level(p,'bad',100,'')
        result=check.memory_level(p,True)
        self.assertFalse(result['capacity_valid'])
        self.assertEqual(result['available_estimate_bytes'],0)

    def test_no_cgroup_is_explicitly_unknown(self):
        proc=self.base/'proc'; put(proc/'meminfo','MemAvailable: 100 kB\n')
        result=check.memory_info(proc,self.base/'missing')
        self.assertTrue(result['cgroup_cap_unverified'])
        self.assertEqual(result['effective_available_estimate_bytes'],102400)

    def test_non_listening_service_does_not_make_http_request(self):
        with patch.object(check.socket,'create_connection',side_effect=ConnectionRefusedError()), \
             patch.object(check,'build_opener',side_effect=AssertionError('must not use HTTP')):
            result=check.queue_info()
        self.assertFalse(result['queue_http_requested'])

    def test_live_queue_never_returns_prompt_or_token(self):
        class Response:
            def __enter__(self): return self
            def __exit__(self,*args): pass
            def read(self,n): return json.dumps({'queue_running':[[0,ID,{'secret':'TOKEN_SHOULD_NOT_LEAK'}]],'queue_pending':[]}).encode()
        class Opener:
            def open(self,request,timeout):
                self_test.assertEqual(request.get_method(),'GET')
                self_test.assertEqual(request.full_url,'http://127.0.0.1:8191/queue')
                return Response()
        self_test=self
        with patch.object(check.socket,'create_connection',return_value=contextlib.nullcontext()), \
             patch.object(check,'build_opener',return_value=Opener()):
            result=check.queue_info()
        self.assertEqual(result['queue_running_count'],1)
        self.assertEqual(result['queue_running_prompt_ids'],[ID])
        self.assertNotIn('TOKEN_SHOULD_NOT_LEAK',json.dumps(result))

    def test_redirect_is_rejected(self):
        self.assertIsNone(check.NoRedirect().redirect_request(None,None,302,'',{},'https://example.invalid'))

    def test_history_success_label_does_not_hide_interrupt(self):
        root=self.base/'root'; folder=root/'run/jobs/sample'
        put(folder/'job.json',{'prompt_id':ID,'state':'success','graph':{}})
        put(folder/'history.json',{'prompt':[0,ID,{}],'status':{'status_str':'success','completed':True,'messages':[['execution_interrupted',{}]]}})
        row=check.jobs_info(root)['stages'][0]
        self.assertTrue(row['history_has_failure_event'])
        self.assertTrue(row['history_uuid_matches'])

    def test_missing_messages_and_foreign_audit_do_not_crash(self):
        root=self.base/'root'; folder=root/'run/jobs/sample'
        put(folder/'job.json',{'prompt_id':ID,'state':'success','graph':{}})
        put(folder/'history.json',{'prompt':[0,ID,{}],'status':{'status_str':'success','messages':None}})
        put(folder/'audit.json',{'prompt_id':'00000000-0000-0000-0000-000000000000','technical_success':True,'latents':{}})
        row=check.jobs_info(root)['stages'][0]
        self.assertFalse(row['audit_uuid_matches'])
        self.assertNotIn('latent_files',row)
        summary=check.compact({'jobs':{'stages':[row]}},None)
        self.assertFalse(summary['saved_jobs'][0]['matching_audit_success_claim'])

    def test_artifact_path_escape_not_read(self):
        foreign=self.base/'secret'; put(foreign,'token')
        row=check.artifact_info({'path':str(foreign),'bytes':5},self.base/'output')
        self.assertEqual(row['state'],'outside_expected_output_root_not_read')

    def test_reports_are_unique_and_existing_evidence_unchanged(self):
        out=self.base/'recovery'; out.mkdir(); original=out/'old.json'; put(original,'old-evidence')
        a=check.write_report({'n':1},out); b=check.write_report({'n':2},out)
        self.assertNotEqual(a,b)
        self.assertEqual(original.read_text(),'old-evidence')
        self.assertEqual(json.loads(a.read_text()),{'n':1})

    def test_absent_environment_collect_is_structured_and_nonmutating(self):
        root=self.base/'absent'; deploy=self.base/'deploy'
        with patch.object(check,'memory_info',return_value={}), patch.object(check,'gpu_info',return_value={'state':'unavailable'}), \
             patch.object(check,'queue_info',return_value={'state':'not_listening'}):
            result=check.collect(root,deploy)
        self.assertFalse(root.exists()); self.assertFalse(deploy.exists())
        self.assertFalse(result['environment']['root_exists'])
        self.assertEqual(len(result['models']['files']),3)
        self.assertTrue(result['no_workload_mutation'])

    def test_gpu_timeout_is_structured_without_stderr(self):
        with patch.object(check.subprocess,'run',side_effect=subprocess.TimeoutExpired('nvidia-smi',6,stderr='TOKEN')):
            result=check.gpu_info()
        self.assertEqual(result['state'],'unavailable')
        self.assertNotIn('TOKEN',json.dumps(result))

    def test_venv_interpreter_probe_does_not_import_site_or_torch(self):
        p=self.base/'python'; put(p,'fixture')
        def run(args,**kwargs):
            self.assertEqual(args[1:4],['-I','-S','-B'])
            self.assertNotIn('torch',args[-1])
            return subprocess.CompletedProcess(args,0,'3.12.13\n','')
        with patch.object(check.subprocess,'run',side_effect=run):
            self.assertEqual(check.python_probe(p)['state'],'interpreter_runs')

    def test_quick_script_cpu_fake_directory(self):
        real_path=Path
        mapping={'/mnt/workspace':self.base/'workspace','/proc':self.base/'proc','/sys/fs/cgroup':self.base/'cgroup'}
        (self.base/'workspace').mkdir()
        put(self.base/'proc/meminfo','MemAvailable: 100 kB\n')
        def mapped(value='.'):
            value=str(value)
            for prefix,target in mapping.items():
                if value==prefix or value.startswith(prefix+'/'):
                    return target/value[len(prefix):].lstrip('/')
            return real_path(value)
        output=io.StringIO()
        with patch('pathlib.Path',side_effect=mapped), patch('subprocess.run',side_effect=FileNotFoundError()), \
             patch('socket.create_connection',side_effect=ConnectionRefusedError()), \
             patch('urllib.request.build_opener',side_effect=AssertionError('no HTTP without listener')), contextlib.redirect_stdout(output):
            runpy.run_path(str(HERE/'cloud_recheck_quick.py'),run_name='__main__')
        data=json.loads(output.getvalue())
        self.assertFalse(data['fresh_sha_verified'])
        self.assertEqual(data['queue']['state'],'not_listening')
        self.assertFalse(data['venv_interpreter_runs'])
        self.assertEqual(len(list((self.base/'workspace/kage-h3-recovery').glob('*.json'))),1)
        self.assertFalse((self.base/'workspace/kage-h3-cloud').exists())


if __name__ == '__main__':
    unittest.main(verbosity=2)
