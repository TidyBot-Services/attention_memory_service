"""Which lock paths count as source a Dev-tier run may change: the lists in source_policy give the answers the
spelled-out rule gave (cf94da3), so naming the directories once changed nothing."""
from pathlib import Path

from attention_memory_service import source_policy


def spelled_out(lock, name):
    path = Path(name)
    root = Path(lock['source_root'])
    if not path.is_relative_to(root):
        return False
    rel = path.relative_to(root)
    return ('model' not in rel.parts and name not in lock.get('model_sources', {})
            and name != lock['planner_lock']['path']
            and (str(rel)=='benchmarks/attention_harness/dev_failure_rules.json'
                 or rel.parts[0] in {'openarm365', 'openarm365_dev', 'openarm365_dev_v2', 'curobo_v2'} and path.suffix == '.py'
                 or str(rel).startswith('benchmarks/attention_harness/') and path.suffix in {'.py', '.js', '.html', '.css'}))


def test_source_file_answers_as_the_spelled_out_rule_did():
    lock = dict(source_root='/r', model_sources={'/r/openarm365/robot.py': 'x'}, planner_lock=dict(path='/r/curobo_v2/lock.py'))
    tops = ('openarm365', 'openarm365_dev', 'openarm365_dev_v2', 'curobo_v2', 'tidybot_sdk', 'benchmarks/attention_harness',
            'benchmarks/attention_harness/dev_ui', 'benchmarks/attention_harness_other', 'benchmarks', 'hail/agents/dev', 'model')
    files = ('a.py', 'a.js', 'a.html', 'a.css', 'a.json', 'a.png', 'dev_failure_rules.json', 'model/a.py', 'sub/a.py', 'lock.py', 'robot.py', 'tests/a.py')
    names = ['/r/' + top + '/' + name for top in tops for name in files] + ['/elsewhere/openarm365/a.py', '/r/a.py']
    answers = [source_policy.source_file(lock, name) for name in names]
    assert answers == [spelled_out(lock, name) for name in names]
    assert any(answers) and not all(answers)
    assert source_policy.source_file(lock, '/r/openarm365_dev_v2/runner.py') and source_policy.source_file(lock, '/r/benchmarks/attention_harness/dev_failure_rules.json')
    assert not source_policy.source_file(lock, '/r/tidybot_sdk/a.py') and not source_policy.source_file(lock, '/r/curobo_v2/lock.py')
