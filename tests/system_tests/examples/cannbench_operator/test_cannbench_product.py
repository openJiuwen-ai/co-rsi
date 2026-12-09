# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Generic CANNBench task assembly, handoff, official scoring and recovery."""

import json
import os
import sys

import pytest

from examples.cannbench_operator.cannbench_product import build_recipe, export_product, prepare_seed
from tests.unit_tests.adapters.benchmarks.cannbench.product_inputs import inputs
from tests.unit_tests.examples.cannbench_operator.knowledge_files import resources


@pytest.mark.skipif(os.name != "posix", reason="Product execution requires POSIX")
@pytest.mark.usefixtures("local_component_checks")
def test_generic_loop_accepts_rejects_and_resumes_without_replaying_diagnosis(tmp_path):
    from corsi.adapters.workers.agentic import tool_relay

    backend = "codex"
    from corsi.kernel.assembly import create_run, resume_run
    from corsi.views.reporting import read_report

    dataset, source, _ = inputs(tmp_path)
    (dataset / "tasks/level1/exp/cases.yaml").write_text("cases: [{case_id: 1}]")
    kernel = source / "csrc/ops/exp/op_kernel/kernel.cpp"
    kernel.parent.mkdir(parents=True)
    kernel.write_text("control kernel")
    bundle = resources(tmp_path / "bundle")
    seed = prepare_seed(source, tmp_path / "seed", dataset_root=dataset, operator="level1/exp", knowledge_dir=bundle)
    calls = tmp_path / "calls.jsonl"
    agent = tmp_path / "agent"
    agent.write_text(f"""#!{sys.executable}
import json,re,sys,shutil,subprocess
from pathlib import Path
args=sys.argv[1:]
native=args[0]=='exec'
prompt=sys.stdin.read() if native else Path(args[args.index('--_prompt-file')+1]).read_text()
def call(method, params):
 if native:
  options=dict(item.split('=',1) for item in args
               if item.startswith('mcp_servers.corsi_stage.') and '=' in item)
  command=json.loads(options['mcp_servers.corsi_stage.command'])
  endpoint=json.loads(options['mcp_servers.corsi_stage.args'])
 else:
  assert args[0]=='--corsi-stage-tools'
  relay = {tool_relay.__file__!r}
  command,endpoint=sys.executable,[relay,args[1]]
 request=dict(jsonrpc='2.0',id=1,method=method,params=params)
 reply=json.loads(subprocess.check_output([command,*endpoint],input=json.dumps(request),text=True))
 return reply['result']
def tool(name, arguments):
 reply=call('tools/call',dict(name='benchmark_'+name,arguments=arguments))
 assert not reply['isError'],reply
 return json.loads(reply['content'][0]['text'])
w=Path(re.search(r'WORKSPACE: (.+)',prompt)[1])
assert (w/'context/DIAGNOSIS.md').is_file() and (w/'context/IMPLEMENT.md').is_file()
assert (w/'context/knowledge/ROUTING.md').is_file()
f=w/'project/cann_bench/__init__.py';value=int(f.read_text().split('=')[1])
role='diagnose' if 'Platform diagnosis rules:' in prompt else 'optimize'
names=[entry['name'] for entry in call('tools/list',{{}})['tools']]
expected=['benchmark_profile']
if role=='optimize': expected.append('benchmark_compare_sources')
assert names==expected
assert call('tools/call',dict(name='benchmark_validate_public',arguments={{}}))['isError']
if role=='diagnose':
 (w/'.diagnosis/REPORT.md').write_text(
  'Change project/cann_bench/__init__.py VALUE by one; preserve the interface.')
else:
 assert 'Change project/cann_bench/__init__.py' in prompt
 lines=Path({str(calls)!r}).read_text().splitlines()
 previous=sum(json.loads(line)['role']=='optimize' for line in lines)
 if native or previous:
  path='csrc/ops/exp/op_kernel/kernel.cpp'
  result=tool('compare_sources',dict(
   A={{}}, B={{path:'control kernel variant'}}, descriptions=dict(A='control',B='variant')))
  assert result['verdict']=='PASS',result
  f.write_text('VALUE = '+str(value+1)+'\\n')
  result=tool('profile',dict(case_id='1'))
  assert result['build_status']=='passed' and result['correctness_status']=='passed', result
  assert result['delivery_source_sha256']
  if not native and previous==1:
   f.write_text('VALUE = '+str(value+2)+'\\n')
 else:
  f.write_text('VALUE = '+str(value+1)+'\\n')
 (w/'project/DELIVERY.md').write_text('Source delivered; platform verification pending.')
if native: print(json.dumps(dict(type='turn.completed')))
with Path({str(calls)!r}).open('a') as log:log.write(json.dumps(dict(role=role,parent=value))+'\\n')
""")
    agent.chmod(0o755)
    grader = tmp_path / "grade.py"
    grader.write_text("""import argparse,json
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--source-dir');p.add_argument('--reports-dir');a,_=p.parse_known_args()
v=int((Path(a.source_dir)/'cann_bench/__init__.py').read_text().split('=')[1]);r=Path(a.reports_dir);r.mkdir(parents=True,exist_ok=True)
d=dict(overall_score={1:50,2:60,3:40}[v],total_cases=1,passed_cases=1,failed_cases=0,result_stage='final',contains_performance=True,
 operators=[dict(operator='Exp',rel_path='level1/exp',cases=[dict(case_id='level1/exp_1',status='success',elapsed_us=v*2,accuracy=dict(passed=True),op_times=dict(device_kernels=dict(kernel=v*2)))])])
(r/'cann_final_eval_test.json').write_text(json.dumps(d))
print('[staged_eval] stage 2/3: correctness')
""")
    measurement_calls = tmp_path / "measurement-calls.jsonl"
    with grader.open("a") as stream:
        stream.write(f"\nwith open({str(measurement_calls)!r}, 'a') as stream: stream.write(str(v) + '\\n')\n")
    script = tmp_path / "scripts/run_evaluation.sh"
    script.parent.mkdir()
    script.write_text(f'#!/bin/sh\nexec {sys.executable} {grader} "$@"\n')
    attempts = 4 if backend == "workswarm" else 2
    selected_backend = {} if backend == "workswarm" else {"agent_backend": backend}
    recipe = build_recipe(
        dataset,
        seed,
        operator="level1/exp",
        max_attempts=attempts,
        agent_timeout=120,
        agent_command=str(agent),
        profiling={"enabled": False},
        **selected_backend,
        evaluation=dict(command=f"bash {script} --source-dir {{project}} --reports-dir {{reports}}", timeout=45),
    )
    directory = tmp_path / "run"

    def interrupt(point):
        if point == "diagnose:committed":
            raise KeyboardInterrupt

    with create_run(recipe, run_dir=directory) as run:
        run._kernel.checkpoint = interrupt
        with pytest.raises(KeyboardInterrupt):
            run.run()
    assert [json.loads(x)["role"] for x in calls.read_text().splitlines()] == ["diagnose"]
    with resume_run(directory) as run:
        result = run.run()
    assert result["reason"] == "attempt_limit"
    events = [json.loads(x)["event"] for x in (directory / "archive.jsonl").read_text().splitlines()]
    prefix = ["rejected_filter", "rejected_filter"] if backend == "workswarm" else []
    assert [e["status"] for e in events if e["kind"] == "attempt_finished"] == prefix + [
        "promoted",
        "rejected_gate",
    ]
    assert (
        len(
            [
                e
                for e in events
                if e["kind"] == "stage_result" and e.get("stage") == "optimize" and e["status"] == "completed"
            ]
        )
        == attempts
    )
    if backend == "workswarm":
        rejections = [
            e["reason"]
            for e in events
            if e["kind"] == "stage_result" and e.get("stage") == "filter" and e["status"] == "rejected"
        ]
        assert len(rejections) == 2
        assert "A/B comparison" in rejections[0]
        assert "final source" in rejections[1].lower()
    export_product(directory, result["selected_version"], tmp_path / "selected")
    assert (tmp_path / "selected/cann_bench/__init__.py").read_text() == "VALUE = 2\n"
    report = read_report(directory)
    assert report["benchmark"]["variant"] == "fixed-operator"
    assert report["benchmark"]["fixed_operator"] == "level1/exp"
    assert report["benchmark"]["suite_policy"] == "shared-public-suite"
    assert report["benchmark"]["primary_metric"] == "score"
    before = calls.read_text()
    measurements_before_resume = measurement_calls.read_text()
    with resume_run(directory) as run:
        assert run.run() == result
    assert calls.read_text() == before
    assert measurement_calls.read_text() == measurements_before_resume
    assert read_report(directory)["benchmark"] == report["benchmark"]
