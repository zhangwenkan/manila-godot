"""Run only the remaining stages of the recorded cloud sample, with concise progress."""
import json
import sys
import time
from pathlib import Path


def finish(c):
    work = c.DEFAULT_ROOT / 'run'
    saved = c.read(work / 'jobs/sample/job.json')
    c.require(saved['prompt_id'] == '474ceaad-a4eb-4153-9217-0e881aa9caed', 'Unexpected sample job')
    logpath = work / 'logs' / ('finish-' + str(time.time_ns()) + '.jsonl')
    with logpath.open('x', encoding='utf-8') as log:
        last, shown = None, 0.0

        def show(report):
            nonlocal last, shown
            log.write(json.dumps(report, ensure_ascii=False) + '\n')
            log.flush()
            key, now = (report.get('stage'), report.get('state')), time.monotonic()
            if key != last or now - shown >= 60:
                summary = {k: report[k] for k in ('stage', 'state', 'prompt_id', 'error', 'verification_error') if report.get(k) is not None}
                ram = report.get('resources', {}).get('available_ram_gib')
                if ram is not None:
                    summary['RAM_GiB'] = round(ram, 2)
                print(json.dumps(summary, ensure_ascii=False), flush=True)
                last, shown = key, now

        c.emit = show
        runner = c.Runner(Path('/mnt/workspace/kage-h3-deploy'), c.DEFAULT_ROOT / 'ComfyUI', work)
        print('Checking saved sample; keeping existing service running.', flush=True)
        result = runner.status('sample')
        show(result)
        c.require(result.get('state') == 'success', 'Sample audit not successful; stopped')
        print('Preparing decode; checking models and free memory.', flush=True)
        result = runner.decode()
        show(result)
        c.require(result.get('state') == 'submitted', 'Decode submission not confirmed; do not resubmit')
        result = runner.monitor('decode', interval=5)
        c.require(result.get('state') == 'success', 'Decode not technically successful; stopped')
        print('Exporting 1280x720, 5 seconds.', flush=True)
        result = c.export(runner)
        show(result)
        c.require(result.get('state') == 'technical_export_success_visual_review_pending', 'Export not technically successful')
        print('VIDEO:', work / 'delivery/preview-1280x720-5s.mp4', flush=True)
        print('LOG:', logpath, flush=True)


if __name__ == '__main__':
    sys.path.insert(0, '/mnt/workspace/kage-h3-deploy')
    import run_cloud as c
    try:
        finish(c)
    except Exception as error:
        print('STOPPED:', str(error), flush=True)
        raise SystemExit(2)
