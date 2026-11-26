# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Generic CANNBench task assembly, handoff, official scoring and recovery."""
import json
import os
import sys

import pytest

from examples.cannbench_operator.cannbench_product import build_recipe, export_product, prepare_seed
from tests.support.cannbench_agents import resources
from tests.support.cannbench_product import inputs
def test_task_files_are_frozen_and_source_bundle_is_preserved(tmp_path):
    dataset, source, _ = inputs(tmp_path)
    bundle = resources(tmp_path / "bundle")
    seed = prepare_seed(source, tmp_path / "seed", dataset_root=dataset, operator="level1/exp", knowledge_dir=bundle)
    for name in ("KNOWLEDGE.md", "task.json", "DIAGNOSIS.md", "IMPLEMENT.md"):
        assert (seed / "context" / name).is_file()
    assert (seed / "context/knowledge/ROUTING.md").read_bytes() == (bundle / "ROUTING.md").read_bytes()
    assert not (seed / "context/golden.py").exists()
    (bundle / "ROUTING.md").write_text("external change")
    assert (seed / "context/knowledge/ROUTING.md").read_text() != "external change"


def test_formal_recipe_rejects_missing_knowledge_before_agent_launch(tmp_path):
    dataset, source, _ = inputs(tmp_path)
    seed = prepare_seed(source, tmp_path / "seed", dataset_root=dataset, operator="level1/exp")
    with pytest.raises(ValueError, match="prepared knowledge snapshot"):
        build_recipe(dataset, seed, operator="level1/exp", evaluation=dict(command="unused", timeout=10))


@pytest.mark.skipif(os.name != "posix", reason="Component validation requires POSIX")
def test_formal_task_uses_only_generic_operators(tmp_path):
    dataset, source, _ = inputs(tmp_path)
    bundle = resources(tmp_path / "bundle")
    seed = prepare_seed(source, tmp_path / "seed", dataset_root=dataset, operator="level1/exp", knowledge_dir=bundle)
    config = build_recipe(dataset, seed, operator="level1/exp", agent_uid=10001,
        evaluation=dict(command="unused", timeout=10)).config
    stages = config["orchestrator"]["operators"]
    assert stages["diagnose"]["name"] == "ArtifactAgentDiagnoser"
    assert stages["optimize"]["name"] == "ArtifactAgent"
    assert stages["filter"]["name"] == "TaskFunctionFilter"
    assert stages["gate"]["name"] == "TaskFunctionGate"
    assert stages["gate"]["config"]["function"]["module"] == "examples.cannbench_operator.gate"
    assert stages["gate"]["config"]["parameters"] == {"min_relative_gain": 0.015}
    assert config["evaluation"]["benchmark"]["config"]["profiling"]["enabled"] is True
    for stage, required in (("diagnose", False), ("optimize", True)):
        service = stages[stage]["config"]["session_service"]
        assert service["name"] == "CANNProbeSession"
        assert service["config"]["require_delivery_validation"] is required
    assert all(".cannbench" not in ref["module"] for ref in stages.values())


@pytest.mark.skipif(os.name != "posix", reason="Product execution requires POSIX")
def test_generic_loop_accepts_rejects_and_resumes_without_replaying_diagnosis(tmp_path):
    from corsi.kernel.assembly import create_run, resume_run
    dataset, source, _ = inputs(tmp_path)
    (dataset / 'tasks/level1/exp/cases.yaml').write_text('cases: [{case_id: 1}]')
    kernel = source / 'csrc/ops/exp/op_kernel/kernel.cpp'
    kernel.parent.mkdir(parents=True)
    kernel.write_text('control kernel')
    bundle = resources(tmp_path / "bundle")
    seed = prepare_seed(source, tmp_path / "seed", dataset_root=dataset, operator="level1/exp", knowledge_dir=bundle)
    calls = tmp_path / "calls.jsonl"
    agent = tmp_path / "agent"
    agent.write_text(f'''#!{sys.executable}
import json,re,sys,shutil,subprocess
from pathlib import Path
args=sys.argv[1:];prompt=Path(args[args.index('--_prompt-file')+1]).read_text()
w=Path(re.search(r'WORKSPACE: (.+)',prompt)[1])
assert (w/'context/DIAGNOSIS.md').is_file() and (w/'context/IMPLEMENT.md').is_file()
assert (w/'context/knowledge/ROUTING.md').is_file()
f=w/'project/cann_bench/__init__.py';value=int(f.read_text().split('=')[1])
role='diagnose' if 'Platform diagnosis rules:' in prompt else 'optimize'
if role=='diagnose':
 (w/'.diagnosis/REPORT.md').write_text('Change project/cann_bench/__init__.py VALUE by one; preserve the interface.')
else:
 assert 'Change project/cann_bench/__init__.py' in prompt
 api=Path(re.search(r'Only measurement entry: python (.+?)/probe.py',prompt)[1])/'probe.py'
 experiments=Path(re.search(r'PROBE EXPERIMENTS: (.+)',prompt)[1])
 for label in ('A','B'):
  arm=experiments/('mechanism-'+label)
  shutil.copytree(w/'project',arm)
  if label=='B':
   k=arm/'csrc/ops/exp/op_kernel/kernel.cpp';k.write_text(k.read_text()+' variant')
 result=json.loads(subprocess.check_output([sys.executable,str(api),'--experiment','mechanism','--a-description','control','--b-description','variant'],text=True))
 assert result['verdict']=='PASS', result
 f.write_text('VALUE = '+str(value+1)+'\\n')
 result=json.loads(subprocess.check_output([sys.executable,str(api),'--case','1'],text=True))
 assert result['build_status']=='passed' and result['correctness_status']=='passed', result
 assert result['delivery_source_sha256']
 (w/'project/DELIVERY.md').write_text('Source delivered; platform verification pending.')
with Path({str(calls)!r}).open('a') as log:log.write(json.dumps(dict(role=role,parent=value))+'\\n')
''')
    agent.chmod(0o755)
    grader=tmp_path/'grade.py'
    grader.write_text('''import argparse,json
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--source-dir');p.add_argument('--reports-dir');a,_=p.parse_known_args()
v=int((Path(a.source_dir)/'cann_bench/__init__.py').read_text().split('=')[1]);r=Path(a.reports_dir);r.mkdir(parents=True,exist_ok=True)
d=dict(overall_score={1:50,2:60,3:40}[v],total_cases=1,passed_cases=1,failed_cases=0,result_stage='final',contains_performance=True,
 operators=[dict(operator='Exp',rel_path='level1/exp',cases=[dict(case_id='level1/exp_1',status='success',elapsed_us=v*2,accuracy=dict(passed=True),op_times=dict(device_kernels=dict(kernel=v*2)))])])
(r/'cann_final_eval_test.json').write_text(json.dumps(d))
print('[staged_eval] stage 2/3: correctness')
''')
    script=tmp_path/'scripts/run_evaluation.sh'
    script.parent.mkdir()
    script.write_text(f'#!/bin/sh\nexec {sys.executable} {grader} "$@"\n')
    recipe=build_recipe(dataset,seed,operator="level1/exp",max_attempts=2,agent_timeout=120,
        agent_command=str(agent),profiling={"enabled":False},
        evaluation=dict(command=f"bash {script} --source-dir {{project}} --reports-dir {{reports}}",timeout=45))
    directory=tmp_path/'run'
    def interrupt(point):
        if point=="diagnose:committed":raise KeyboardInterrupt
    with create_run(recipe,run_dir=directory) as run:
        run._kernel.checkpoint=interrupt
        with pytest.raises(KeyboardInterrupt):run.run()
    assert [json.loads(x)["role"] for x in calls.read_text().splitlines()]==["diagnose"]
    with resume_run(directory) as run:result=run.run()
    assert result["reason"]=="attempt_limit"
    events=[json.loads(x)["event"] for x in (directory/'archive.jsonl').read_text().splitlines()]
    assert [e["status"] for e in events if e["kind"]=="attempt_finished"]==["promoted","rejected_gate"]
    assert len([e for e in events if e['kind']=='stage_result' and e.get('stage')=='optimize']) == 2
    export_product(directory,result["selected_version"],tmp_path/'selected')
    assert (tmp_path/'selected/cann_bench/__init__.py').read_text()=="VALUE = 2\n"
    before=calls.read_text()
    with resume_run(directory) as run:assert run.run()==result
    assert calls.read_text()==before

