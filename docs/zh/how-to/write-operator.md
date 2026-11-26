# 开发 Operator：实现、绑定并验证一个阶段策略

用 Prompt 长度上限拒绝候选，是改变一个阶段判断规则的需求。本篇用 `PromptLengthLimit` 完成接口实现、配置绑定和归档核验。 [开发指南](../reference/README.md)

## 先判断该改哪个阶段

| 阶段 | 回答什么问题 | 主要输入 | 产出 |
| --- | --- | --- | --- |
| Select | 本轮从哪个版本开始？ | 可选版本和尝试历史 | 包含父版本 ID 的 `Selection` |
| Rollout | 用哪些训练任务了解父版本的表现？ | 父版本、Train 任务和可复用结果 | `RolloutPlan`，框架据此执行或复用评测 |
| Diagnose | 训练表现暴露了什么问题？ | 可见的父版本和训练报告 | `DiagnosisReport` |
| Optimize | 要改哪些资源？ | 候选工作区和诊断 | 工作区改动，由框架生成候选快照及差异 |
| Filter | 候选是否满足进入正式评测的条件？ | 父版本、候选、差异和训练报告 | `Decision`，决定候选是否继续评测 |
| Gate | 评测结果是否支持接纳候选？ | 可比较的候选与父版本 Validation 报告 | `Decision`，供框架提交准入结果 |

本例的长度检查只需查看候选内容，可以在 Validation 前完成，归 Filter。要求候选 Validation 分数达到门槛时，应修改 Gate。 [阶段接口](../../../src/corsi/contracts/interfaces.py)

## 把需求写成可检查的行为

读取候选中的 `prompts/system.md`，按 UTF-8 字节数与 `max_bytes` 比较。假设上限为 3，文本 `好` 恰好是 3 个字节，通过。文本 `好!` 为 4 个字节，拒绝。文件缺失或为空时拒绝。

## 实现 Filter 接口

在仓库根目录的 `library/operators/filter/prompt_length.py` 保存完整实现。

```python
from corsi.contracts.interfaces import FilterOperator
from corsi.contracts.models import Decision
from corsi.substrate.configuration import fields, integer


class PromptLengthLimit(FilterOperator):
    retry_safe = True

    @classmethod
    def normalize_config(cls, config, *, base_dir):
        result = fields(config, {"max_bytes": 2048})
        integer(result["max_bytes"], "max_bytes", 1)
        return result

    def __init__(self, max_bytes=2048):
        self.max_bytes = max_bytes

    def check(self, parent, candidate, diff, rollout, ctx):
        prompt = candidate.files.get("prompts/system.md")
        if not prompt:
            return Decision(False, "System prompt is missing")
        size = len(prompt)
        return Decision(size <= self.max_bytes, f"System prompt is {size} bytes")
```

装配先调用 `normalize_config()`，检查已知字段及 `max_bytes` 的正整数约束。框架用归一化参数构造实例，再调用 `check()`。五个参数分别对应父版本的可见文件、候选的可见文件、已保存的修改差异、Rollout 评测报告和当前 Filter 调用上下文。本例只从 `candidate.files` 读取快照字节。

`Decision.accepted` 为真时可以继续 Validation，为假时默认编排器结束本轮。理由随调用结果归档。`retry_safe = True` 适用于这个实现，因为它只读固定输入，根据字节数返回裁决，重复调用没有外部副作用。

## 绑定到 SearchQA

从仓库根目录创建 `local_runs`，把 [官方演进配置](../../../examples/searchqa_harness/searchqa.yaml) 复制为 `local_runs/operator-demo.yaml`，并在副本内修改下列字段。Filter 用 `module/name` 绑定实现，并显式设置长度上限。候选可编辑范围收窄到系统 Prompt，样本和尝试次数缩小到一次验证所需的规模。

```yaml
name: searchqa-prompt-length
benchmark:
  counts: {train: 2, val: 1, test: 1}
training: null
loop:
  max_attempts: 1
evolution:
  editable_components: [prompt]
  modules:
    instructions: [prompts/system.md]
orchestrator:
  operators:
    rollout:
      use: full_or_random_sampler
    filter:
      module: library.operators.filter.prompt_length
      name: PromptLengthLimit
      config:
        max_bytes: 2048
```

实验的演进配置会装配出运行的 Scope。Scope 先约束候选工作区可编辑的文件，Filter 再检查形成的候选。涉及代码、工具或配置的修改可能需要模板提供的 ResourceGuard，此处让示例只改 Prompt。 [Scope 与快照](../explanation/evolution-process.md#scope-怎样约束修改)

## 分两层验证策略生效

### 用固定候选复算裁决

在开发检出根目录执行下列检查。它只需要候选的可见文件，可以在调用模型前完成。

```sh
uv run --locked python - <<'PY'
from types import SimpleNamespace
from library.operators.filter.prompt_length import PromptLengthLimit

policy = PromptLengthLimit(max_bytes=3)
for content, accepted in [(None, False), ("", False), ("A", True), ("好", True), ("好!", False)]:
    files = {} if content is None else {"prompts/system.md": content.encode("utf-8")}
    verdict = policy.check(None, SimpleNamespace(files=files), (), None, None)
    assert verdict.accepted is accepted, (content, verdict)
    print(repr(content), verdict.accepted, verdict.reason)
PY
```

这里验证了缺失、空文件、上限以内、恰好等于上限和超过上限五种输入。

### 从公开入口核对绑定、调用和拒绝

按 CLI 用户指南准备模型与 Docker 环境。在仓库根目录执行下列命令。 [CLI 运行环境](../tutorial/01-first-evolution.md#准备案例和运行环境)

```sh
uv run corsi doctor \
  --experiment local_runs/operator-demo.yaml --components --format json
uv run corsi run \
  --config local_runs/operator-demo.yaml --output local_runs/operator-demo --audit-final
```

| 要确认什么 | 到哪里看 | 判断依据 |
| --- | --- | --- |
| 已加载实现 | `doctor --components` 和 `local_runs/operator-demo/input/recipe.yaml` | 组件检查通过，生成的 Recipe 绑定 `PromptLengthLimit` 及所设的 `max_bytes`。 |
| 本轮实际调用了实现 | `local_runs/operator-demo/run/archive.jsonl` | 该轮有 `event.kind: call_result`，`event.call_id` 为 `attempt-0:filter`。从 `run/` 打开 `event.artifacts` 引用的结果工件，查看 `value.fields.accepted` 和 `value.fields.reason`。用 `attempt_id` 关联轮次终态的候选快照。 |
| 该实现拒绝了候选 | 同一归档中的 `attempt_finished` 和实验首页的「尝试」 | 终态为 `rejected_filter`，`event.candidate.snapshot_id` 指出输入候选，`event.reason` 报告缺失或实际字节数。本轮该候选未进入正式 Validation。 |

尝试拒绝分支时，可以把 `max_bytes` 设为 1，用新输出目录运行。若 Optimize 没生成实际修改，本轮会以 `no_change` 结束，没有 Filter 调用。先在归档中确认这轮是否形成候选，再根据固定输入检查长度规则。调整阈值本身不会生成候选。

## 推广到自己的 Operator

先在阶段表中确定接口，明确返回对象、业务失败条件和允许的副作用。用固定输入检查判断分支，再从公开入口核对绑定、调用和实际产物。涉及受管 Worker 的算子，还要核对回执和费用记录。 [Operator 接口](../../../src/corsi/contracts/interfaces.py) · [评估和计量](../explanation/evaluation-and-comparison.md#报告怎样呈现质量用量与费用) · [测试入口](../../../tests/README.md)

### 算子注册与发现

显式的 `module/name` 适合直接验证本地实现。需要复用短名时，可在 Python API 的阶段注册表中登记，再在完整 Recipe 对应阶段写 `use: my_select`。该阶段原有的 `module/name` 应移除，`use` 和显式引用二选一。`config` 缺省为 `{}`。

```python
from corsi.kernel.registry import builtin_registry
from corsi.kernel.recipe import load_recipe

registry = builtin_registry()
for entry in registry.list("select"):
    print(entry.name, entry.module, entry.implementation)

registry.register(
    "select", "my_select", module="my_package.selection", implementation="MySelect"
)
# 自定义模块须位于当前解释器和受管子进程的导入路径。
recipe = load_recipe("recipe.yaml", registry=registry)
```

`OperatorRegistry()` 创建空注册表，`builtin_registry()` 返回内置阶段目录。同阶段重复名称或未知名称都会报错。CLI 使用显式短名配置及内置目录，外部实现可通过 `module/name` 加载。自定义模块须能被主进程和受管子进程导入，在容器执行时也须随镜像提供。归档保存展开后的实现和配置，恢复时会核对实现身份。 [注册表实现](../../../src/corsi/kernel/registry.py)


## 内置方法与自定义绑定

`library/recipes/` 中的 [GEPA](../../../library/recipes/gepa.yaml)、[ACE](../../../library/recipes/ace.yaml)、[AHE](../../../library/recipes/ahe.yaml) 和 [OPRO](../../../library/recipes/opro.yaml) 提供默认方法流程。在完整 Recipe 中用方法模板替换顶层 `orchestrator`，再合并模板的 `loop` 字段。Scope、Target、Worker 和 Benchmark 按任务设置。旧的四个 `*_search.yaml` 对应现在的方法名文件。ACE 使用嵌在指令文件中的 playbook。

需要 JiuwenSwarm 跨轮连续编辑时，合入[连续会话模板](../../../library/recipes/continuous_session.yaml)，为运行指定独立的会话目录和 scope ID。使用 Docker 时，将 `sandbox.profile` 设为 `container`，填入镜像和驱动路径，再将 Broker 中已注册的模型名填入 `session.model`。每轮使用当前父候选重新装配产品工作区，原生对话从会话目录中的检查点接续。

旧 `ace.yaml` 的内容放在 `orchestrator.operators` 下，优化对象是独立 JSON playbook。若继续使用 JSON playbook，可在默认六阶段 Recipe 的其他算子配置旁指定以下组合，并让 Scope 开放该文件。若改用原生 ACE，合并新的顶层方法配置，并让 Target 加载含 playbook 的指令文件。

```yaml
orchestrator:
  use: default
  operators:
    diagnose:
      use: ace_reflection
      config:
        components:
          playbook: [knowledge/playbook.json]
        optimization_object:
          kind: playbook
          paths: [knowledge/playbook.json]
    optimize:
      use: ace_playbook
      config:
        objective: Accumulate reusable strategies
        optimization_object:
          kind: playbook
          paths: [knowledge/playbook.json]
```

在单文件 Experiment 中声明方法、算法参数和可配置阶段。将所选模板的绑定写入 `orchestrator`，并按 Target 调整资源路径。GEPA 的评测次数阈值位于 `orchestrator.config.max_metric_calls`。

AHE 的 Gate 由方法固定。允许替换的 Filter 可写在 `orchestrator.operators.filter` 下。准备后的 Recipe、Lab 预览和运行报告均可查看生效绑定。
