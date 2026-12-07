"""Build the current reference seal through a task-owned GUI Blender MCP session."""
import importlib.util
from pathlib import Path


def build_submit_control():
    source = Path(__file__).with_name('build_submit_seal.py')
    spec = importlib.util.spec_from_file_location('manila_submit_seal', source)
    model = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(model)
    model.build_submit_seal()
    report = model.check_asset()
    if not report['pass']:
        raise RuntimeError('Seal model QA failed. Inspect model-qa.json before export.')
    model.bake_surface()
    model.export_asset()
    return report


if __name__ == '__main__':
    SUBMIT_CONTROL_RESULT = build_submit_control()
