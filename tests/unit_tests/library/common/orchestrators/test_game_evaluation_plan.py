from types import SimpleNamespace

import pytest


def test_fixed_group_evaluation_plan_across_rounds():
    from adapters.benchmarks.games.kitchen.benchmark import Benchmark
    from adapters.benchmarks.games.kitchen.rules import ROLES
    from library.common.orchestrators.artifact_group import Orchestrator, _tasks, normalize_config
    plans = []
    class StopAtEvaluation(Exception):
        pass
    class Runtime:
        run_id = 'offline-seed-test'
        tasks = [SimpleNamespace(**t, seed=t['public_input']['seed'])
                 for t in Benchmark.prepare({}, None)['tasks']]
        def load_record(self, key):
            return None
        def record(self, key, value):
            plans.append(value)
            return value
        def evaluate(self, *args, **kwargs):
            raise StopAtEvaluation
    config = normalize_config(dict(evaluation_seed=17))
    for index in (0, 7):
        with pytest.raises(StopAtEvaluation):
            Orchestrator().round(Runtime(), f'round-{index}', index, 'parent',
                                 [dict(id=r) for r in ROLES], {}, config, previous=None)
    assert plans[0]['seed'] == plans[1]['seed'] == 17
    assert plans[0]['orders'] == plans[1]['orders']
    for plan in plans:
        tasks = _tasks(Runtime(), plan)
        assert len(tasks) == 12
        assert [t.public_input['seed'] for t in tasks] == [101]*4 + [211]*4 + [307]*4
