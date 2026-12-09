"""Shared frozen-tier source policy; historical limits always win."""
from pathlib import Path

LEGACY_SOURCE_BYTES = 16384
DEV_SOURCE_BYTES = 32768

# Which paths (relative to a lock's source_root) a Dev-tier run may change between its original lock and the code it
# runs on. HAIL-Bench keeps the same rule in openarm365_dev_v2/lock_sources.py and a test there
# (test_lock_sources.py) asks both for every file its lock can name. These lists are ADD ONLY: when HAIL-Bench moves
# code to a new directory, add the new place here and keep the old one, because old locks name the old place for ever.
SOURCE_PYTHON_ROOTS = ('openarm365', 'openarm365_dev', 'openarm365_dev_v2', 'curobo_v2')    # *.py below these top-level directories
SOURCE_HARNESS_ROOTS = ('benchmarks/attention_harness',                                     # code and page files below these
                        # 12-08: harness code moves into the hail package (HAIL-Bench lock_sources.HAIL_HARNESS)
                        'hail/storage', 'hail/agents', 'hail/memory', 'hail/server', 'hail/sim',
                        # 12-08: the harness, Franka and OpenArm tests move into these folders of tests/
                        'tests/agents', 'tests/core', 'tests/fakes', 'tests/fixtures', 'tests/harness', 'tests/helpers',
                        'tests/memory', 'tests/server', 'tests/sim', 'tests/storage')
SOURCE_HARNESS_SUFFIXES = ('.py', '.js', '.html', '.css')
SOURCE_FILES = ('benchmarks/attention_harness/dev_failure_rules.json',)


def dev_tier(config):
    return (config.get('budget_tier') == 'dev'
            and config.get('budget_boundary', config.get('runner_boundary')) == 'dev_loop')


def source_limit(config, manifest=None):
    if manifest is not None and 'source_size_limit_bytes' in manifest:
        return manifest['source_size_limit_bytes']
    return DEV_SOURCE_BYTES if dev_tier(config) else LEGACY_SOURCE_BYTES


def source_file(lock, name):
    path = Path(name)
    root = Path(lock['source_root'])
    if not path.is_relative_to(root):
        return False
    rel = path.relative_to(root)
    return ('model' not in rel.parts and name not in lock.get('model_sources', {})
            and name != lock['planner_lock']['path']
            and (str(rel) in SOURCE_FILES
                 or rel.parts[0] in SOURCE_PYTHON_ROOTS and path.suffix == '.py'
                 or any(str(rel).startswith(folder + '/') for folder in SOURCE_HARNESS_ROOTS) and path.suffix in SOURCE_HARNESS_SUFFIXES))


def drift_record(config, origin, current, origin_sha, current_sha):
    """Only source contents/sets may differ. Resources and planner remain exact."""
    if origin == current:
        return None
    if not dev_tier(config):
        raise ValueError('source evidence digest drift')
    if {k:v for k,v in origin.items() if k not in ('files','source_sets')} != {k:v for k,v in current.items() if k not in ('files','source_sets')}:
        raise ValueError('non-source identity drift')
    if set(origin['source_sets']) != set(current['source_sets']):
        raise ValueError('SDK source root drift')
    differing=[]
    for name in sorted(set(origin['files']) | set(current['files'])):
        old=origin['files'].get(name);new=current['files'].get(name)
        if old != new:
            if not source_file(origin,name):raise ValueError('non-source identity drift: '+name)
            differing.append(dict(path=name,origin_sha256=old,current_sha256=new))
    for lock in (origin,current):
        for folder,names in lock['source_sets'].items():
            if any(n not in lock['files'] or not Path(n).is_relative_to(folder) for n in names):
                raise ValueError('incomplete source file set')
    return dict(schema_version='attentionbench.source-drift.v1',origin_lock_sha256=origin_sha,
                current_lock_sha256=current_sha,files=differing)
