# 开发 Orchestrator：组织阶段、结束轮次并验证恢复

如果每轮选定父版本后就结束，变的是一次演进调用哪些阶段、何时收尾。本篇实现一个只执行 Select 的编排器，并在正常结束和轮内中断后核对归档。 [开发指南](../reference/README.md)

## 从默认流程找到改动位置

默认编排器先评估初始版本的 Validation，再按尝试上限组织各轮并保存结果。每轮通常会选父版本、收集训练反馈、诊断、修改和初筛，之后用 Validation 与 Gate 决定候选是否晋升。示例继承基线评测、尝试循环及运行收尾，只覆写每轮内部的 `attempt()`。 [默认编排器](../../../library/orchestrators/default.py)

## 先写预期流程和终态

1. 调用 Select 选出父版本。
2. 把父版本 ID 交给轮次终态。
3. 以 `no_change` 结束这一轮。该状态在本例表示只完成选父，未生成新候选。

预期在归档中看到一次 Select 开始、一条 Select 完成记录和一条 `no_change` 轮次终态。第 0 轮不进入 Rollout。继承的初始 Validation 仍会执行。

## 通过受管运行时调用 Select

在仓库根目录的 `library/orchestrators/my_search.py` 保存以下实现。

```python
from library.orchestrators.default import DefaultOrchestrator, normalize_config


class Orchestrator(DefaultOrchestrator):
    def attempt(self, runtime, attempt, versions, history):
        choice = runtime.call(
            runtime.operators.select,
            key=f"{attempt}:select",
            input=dict(
                attempt=attempt,
                versions=runtime.versions(versions),
                history=tuple(history),
                ctx=runtime.context(attempt),
            ),
        )
        runtime.finish_attempt(
            attempt, "no_change", "Selection-only check", parent=choice.parent_id
        )


def prepare(config, **requirements):
    return normalize_config(config), {}, None, False
```

`runtime.operators.select` 由 Recipe 绑定具体选父策略。编排器用 `runtime.call()` 指定这轮何时调用它，框架负责受管调度和归档。输入含轮次、可选版本、尝试历史和上下文。第 0 轮的调用 key 为 `attempt-0:select`。同一个逻辑步骤恢复时必须用同一个 key 和同一份输入，框架也会核对绑定的实现身份。

Select 返回的 `choice.parent_id` 通过 `finish_attempt()` 进入轮次终态。该终态会被默认循环读取，随运行结果保存。

## 注册并启动

在 `library/orchestrators/__init__.py` 的 `BUILTINS` 中加入 `"my_search": "library.orchestrators.my_search"`。从源码根目录执行 `mkdir -p local_runs`，将以下配置保存为 `local_runs/select-demo.yaml`。

复制 [官方配置](../../../examples/searchqa_harness/searchqa.yaml)，在副本中修改以下字段。保留其他必填配置。

```yaml
name: searchqa-select-demo
benchmark:
  counts: {train: 2, val: 1, test: 1}
training: null
loop:
  max_attempts: 1
orchestrator:
  use: my_search
  operators:
    rollout:
      use: full_or_random_sampler
```

保留所复制的官方算子和 Scope。取消 epoch 训练后，改用单轮可装配的 Rollout 绑定。Recipe 中仍有六个算子，实际调用哪些由本篇的 `attempt()` 决定。

按 CLI 用户指南设置模型环境，在仓库根目录运行实验。 [CLI 运行环境](../tutorial/01-first-evolution.md#准备案例和运行环境)

```sh
uv run corsi run \
  --config local_runs/select-demo.yaml --output local_runs/select-demo
```

## 验证正常结束与轮内恢复

### 正常结束

在主机打开 `local_runs/select-demo/run/archive.jsonl`，读取每行的 `event`。找到 `kind: call_result` 且 `call_id: attempt-0:select` 的记录。再找同一轮的 `attempt_finished`，它应保存所选父版本的 `parent.snapshot_id`、`status: no_change` 和理由 `Selection-only check`。

`kind: runtime_recorded` 中，`metadata.key: attempt-0:select:start:0` 只应出现一次。该轮没有 `attempt-0:rollout:start:` 开头的 key。对已经结束的目录执行 `uv run corsi run --resume --output local_runs/select-demo`，可确认终态和开始次数仍相同。

### Select 已提交，本轮尚未收尾

轮内恢复要用一个新目录，把中断点放在 `runtime.call()` 返回后、`finish_attempt()` 写入终态前。中断前，归档已有 Select 的开始和完成记录，轮次终态尚未提交。恢复后，应新增 `kind: recovery_recorded`、`call_id: attempt-0:select`、`action: reused` 的记录和一条 `no_change` 终态。Select 的开始记录仍为一条。

可用仓库的离线 Recipe 验证该窗口。完成上面的模块注册后，在完整 Git 检出中把下列测试保存为临时文件 `tests/integration/test_select_only_example.py`。这个测试在宿主使用确定性的测试组件。它通过异常让本次执行停在轮内，再用原目录恢复。

```python
import json

import pytest
import yaml

from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.recipe import load_recipe
from corsi.orchestration.runtime import OrchestrationRuntime


def test_select_only_recovery(tmp_path, recipe_config, monkeypatch):
    recipe_config["orchestrator"]["use"] = "my_search"
    path = tmp_path / "recipe.yaml"
    path.write_text(yaml.safe_dump(recipe_config), encoding="utf-8")
    recipe = load_recipe(path)
    run_dir = tmp_path / "run"
    archive = run_dir / "archive.jsonl"

    def read_events():
        return [json.loads(line)["event"] for line in archive.read_text().splitlines()]

    def interrupt(*args, **kwargs):
        raise RuntimeError("Interrupt before finishing the round")

    with monkeypatch.context() as patch:
        patch.setattr(OrchestrationRuntime, "finish_attempt", interrupt)
        with pytest.raises(RuntimeError, match="Interrupt before finishing the round"):
            with create_run(recipe, run_dir=run_dir) as run:
                run.run()

    before = read_events()
    assert sum(e["kind"] == "runtime_recorded"
               and e.get("metadata", {}).get("key") == "attempt-0:select:start:0" for e in before) == 1
    assert any(e["kind"] == "call_result" and e.get("call_id") == "attempt-0:select" for e in before)
    assert not any(e["kind"] == "attempt_finished" for e in before)

    with resume_run(run_dir) as run:
        run.run()

    after = read_events()
    starts = [e.get("metadata", {}).get("key", "") for e in after if e["kind"] == "runtime_recorded"]
    assert starts.count("attempt-0:select:start:0") == 1
    assert not any(key.startswith("attempt-0:rollout:start:") for key in starts)
    assert any(e["kind"] == "recovery_recorded" and e.get("call_id") == "attempt-0:select"
               and e.get("action") == "reused" for e in after)
    terminal, = [e for e in after if e["kind"] == "attempt_finished"]
    assert terminal["status"] == "no_change" and terminal["parent"]["snapshot_id"]
```

```sh
uv run --locked pytest tests/integration/test_select_only_example.py
```

框架在复用前先核对调用身份，已有结果才能按 key 继续。若变更了同一 key 的输入，框架会报告身份冲突。 [运行时复用实现](../../../src/corsi/orchestration/runtime.py#L88)

## 扩展到自己的阶段组合

新增分支时，逐条写清条件、下一次调用、终态和从哪里恢复。例如，Filter 裁决为拒绝时，保存候选和拒绝理由，以 `rejected_filter` 结束。如果通过，再通过受管接口请求父子 Validation，交给 Gate 决定准入。恢复时重新读取已提交的 Filter 裁决，并沿同一分支继续。每个新步骤都要有稳定的调用 key 和对应的归档判据。 [默认流程](../../../library/orchestrators/default.py) · [RRSI 专题](configure-rrsi.md) · [执行与恢复](../explanation/execution-and-recovery.md)
