# 为已有 Target 接入问答任务

已有 Target 可以执行 Harness，接下来接入一套自己的任务和评分。教程从一道自造的题开始。上下文是 `The conference was held in New York.`，问题是 `Where was the conference held?`，参考答案是 `New York`。如果候选回答 `York`，按 SearchQA 的 `skillopt_hard_f1` 协议，期望得到 Hard 为 0、词级 F1 为 2/3。

接通后要能从配置找到评分器，从清单找到这道题，并在正式报告中核对评分。下面先沿 SearchQA 的实现走一遍，再把同一道题接入名为 `my_qa` 的本地 Benchmark。

## 从原始样本准备固定任务

SearchQA 的原始记录中，`id` 标识题目，`input` 包含作答指令、上下文和问题，`answers` 保存一个或多个可接受答案。准备之后，本例的 `test-1` 仍用原 ID。上下文和问题随 `prompt` 交给 Target。参考答案序列化到准备文件的 `expected` 字段，评分器准备运行时将其写入私有答案工件。

| 数据模块入口 | SearchQA 的做法 | 接入自有任务时需要提供 |
| --- | --- | --- |
| `definition()` | 读取随适配器维护的来源描述。预检用文件名和 SHA-256 检查缓存。 | 来源、固定版本、许可和文件摘要。 |
| `sources(cache, *, offline, cancelled)` | 通过固定来源取得或校验原始文件，支持仅使用已有缓存。 | 原始文件的获取或本地校验方式，遵守离线和取消的约定。 |
| `write_dataset(destination, raw, **options)` | 校验来源和原始清单，按切分抽样，写出任务文件和新的 `manifest.json`。 | 样本到任务的转换规则，以及可重建成员的切分和采样规则。 |

SearchQA 将上游 `dev` 映射为 Validation，对每个切分用固定种子抽样并按原顺序写出。清单记录来源、种子、`members`、`scoring` 和任务文件的 `sha256`。对比或恢复时，可以核对 Test 成员、评分协议和实际输入。配置作者决定本地数据的切分、成员和顺序。各数据集目录维护有序 JSONL 读取、输入与清单校验、任务转换、评分和来源说明。注册表分派数据入口，`ReferenceAnswerBenchmark` 提供任务校验、答案隔离和评分执行。任务 ID、题目族和内容仍须满足评分基类的唯一性检查。 [SearchQA 数据实现](../../../src/corsi/adapters/benchmarks/searchqa/data.py) · [来源声明](../../../src/corsi/adapters/benchmarks/searchqa/assets/source.json)

## 用已有框架评分

`ReferenceAnswerBenchmark` 把 `prompt` 装配成公开任务，把 `expected` 存入私有答案工件。恢复时，基类从运行条件加载私有答案。在 `grade()` 中核对任务 ID、内容身份、重复序号和执行回执，再将文本交给 `score_answer()`。最后按声明的指标汇总各题得分。复用它的 Target 需要交回符合这套约定的文本与完整 Token 记录。

SearchQA 的 `prepare()` 先重验清单并核对协议，再委托基类准备任务。它的 `score_answer()` 支持参考答案别名，按协议提取和归一化预测，计算 Hard 和词级 F1。对 `York` 与 `New York`，两边归一化后分别有 1 和 2 个词，重合 1 个，所以 F1 是 `2 × 1 / (1 + 2)`。完整答案不同，Hard 为 0。

在仓库根目录执行下面的检查。若采用自己的评分协议，可替换 `score_answer()`，并同步声明指标、失败分数和 `grader_id`，使读报告的人能分辨两套协议。

```sh
uv run --locked python - <<'PY'
import math
from corsi.adapters.benchmarks.searchqa.benchmark import SearchQA

scores = SearchQA.score_answer("York", '["New York"]', "skillopt_hard_f1")
assert scores["hard"] == 0
assert math.isclose(scores["f1"], 2 / 3)
print(scores["hard"], scores["f1"])
PY
```

预期得到 `0.0 0.6666666666666666`。 [参考答案评分基类](../../../src/corsi/adapters/benchmarks/reference_answer.py) · [SearchQA 评分实现](../../../src/corsi/adapters/benchmarks/searchqa/benchmark.py)

## 注册并选择评分器

SearchQA 在 Experiment YAML 中用 `benchmark.name: searchqa` 选择注册项。注册项绑定数据模块、评分模块和来源标识 `skillopt2000`，再用 `scoring` 选择 Python 类。同一个数据来源可以有不同的评分协议。 [Benchmark 注册表](../../../src/corsi/adapters/benchmarks/registry.py) · [官方配置](../../../examples/searchqa_harness/searchqa.yaml)

| `benchmark.scoring` | 最终评分器 |
| --- | --- |
| `skillopt_hard_f1` | `corsi.adapters.benchmarks.searchqa.benchmark.SearchQA` |
| `text_em_f1` | `corsi.adapters.benchmarks.searchqa.benchmark.SearchQAText` |

在开发检出中，新建 `src/corsi/adapters/benchmarks/my_qa/`，包含 `__init__.py`、`data.py`、`benchmark.py` 和 `assets/source.json`。本例沿用 SearchQA 的原始数据格式与评分规则，可以从同目录的 `searchqa/data.py` 和 `searchqa/benchmark.py` 起步，保留来源说明。

- 在 `data.py` 让生成的清单使用 `dataset="my_qa"`。保留原始行格式中的 `metadata.task_type: searchqa`，以便沿用原格式校验。
- 在 `benchmark.py` 从本包的 `.data` 导入 `verify_dataset`，把 `SearchQA` 改名为 `MyQA`，并给它自己的 `grader_id`，例如 `my-qa:skillopt-hard-f1:v1`。本例只注册 `skillopt_hard_f1`，可以删去复制来的 `SearchQAText` 类。

在 `registry.py` 的 `BENCHMARKS` 中增加以下条目。

```python
"my_qa": Benchmark(
    "corsi.adapters.benchmarks.my_qa.data",
    "corsi.adapters.benchmarks.my_qa.benchmark",
    {"skillopt_hard_f1": "MyQA"},
    source="local_qa_v1",
),
```

Experiment 首页还要知道怎样展示主指标。当前 `score_protocol()` 按 Benchmark 和协议返回指标键、显示名和说明。在它现有的 SearchQA 分支前加入下列分支。缺少这一登记时，`agent plan` 可以展开配置，`prepare` 生成首页时会报 `Unknown report scoring protocol`。 [报告协议映射](../../../src/corsi/views/reading.py)

```python
    if name == "my_qa" and scoring == "skillopt_hard_f1":
        return key, "Hard", "My QA 严格答案匹配（Hard），辅助指标为答案 F1"
```

先执行 `mkdir -p local_runs`。在仓库根目录的 `local_runs/my-qa.yaml` 保存下列配置。它复用官方 SearchQA 的 Target 和运行条件，并将评测固定为初始快照。

复制 [官方配置](../../../examples/searchqa_harness/searchqa.yaml)，在副本中修改以下字段。保留其他必填配置。

```yaml
name: my-qa-baseline
benchmark:
  name: my_qa
  source: local_qa_v1
  scoring: skillopt_hard_f1
  seed: 42
  counts: {train: 1, val: 1, test: 1}
orchestrator: {use: evaluation, operators: {}}
training: null
```

将 `loop.max_attempts` 改为 `0`，并保留 `loop` 中的其余设置。

## 准备三条本地样本

用下面的命令写入三条不同题目，并生成本地来源声明。示例把上一节的 Test 题写为 `test-1`。创建后保持原始文件和对应声明配套，改动数据时更新缓存版本与摘要。

```sh
uv run --locked python - <<'PY'
import json
from pathlib import Path
from corsi.adapters.benchmarks.my_qa.data import PREFIX, SEPARATOR
from corsi.adapters.benchmarks.pinned_data import digest

root = Path("local_runs/qa-cache/local-qa-v1")
root.mkdir(parents=True, exist_ok=False)
samples = {
    "train": ("Paris is in France.", "Which city is in France?", "Paris"),
    "dev": ("Rome is in Italy.", "Which city is in Italy?", "Rome"),
    "test": ("The conference was held in New York.", "Where was the conference held?", "New York"),
}
files = {}
metadata = {}
for split, (context, question, answer) in samples.items():
    name = f"{split}.jsonl"
    row = dict(id=f"{split}-1", input=PREFIX + context + SEPARATOR + question,
               answers=[answer], grader="qa", metadata={"task_type": "searchqa"})
    payload = (json.dumps(row) + "\n").encode()
    (root / name).write_bytes(payload)
    files[name] = {"sha256": digest(payload)}
    metadata[f"sha256.{split}"] = files[name]["sha256"]

payload = json.dumps({"metadata": metadata}).encode()
(root / "manifest.json").write_bytes(payload)
files["manifest.json"] = {"sha256": digest(payload)}
source = dict(benchmark="My QA", cache_key=root.name, license="Synthetic tutorial samples",
              counts=dict.fromkeys(samples, 1), files=files)
Path("src/corsi/adapters/benchmarks/my_qa/assets/source.json").write_text(
    json.dumps(source, indent=2) + "\n", encoding="utf-8")
PY
```

## 从公开入口核对运行

先按 CLI 用户指南准备模型环境，从仓库根目录执行以下命令。用 `--offline` 从刚写入的缓存读取题目。答题时仍会调用你配置的模型服务。 [配置运行环境](../tutorial/01-first-evolution.md#准备案例和运行环境)

```sh
uv run corsi agent plan \
  --config local_runs/my-qa.yaml --format json
uv run corsi prepare \
  --config local_runs/my-qa.yaml --dataset-cache local_runs/qa-cache --offline \
  --output local_runs/my-qa-run
uv run corsi evaluate --resume --output local_runs/my-qa-run
uv run corsi report --output local_runs/my-qa-run --format json
```

| 检查 | 到哪里看 | 预期结果 |
| --- | --- | --- |
| 配置解析 | `agent plan` 的 JSON | `status: planned`，Benchmark 名称是 `my_qa`，评分协议是 `skillopt_hard_f1`，模型调用数为零。 |
| 任务与绑定 | 主机的 `local_runs/my-qa-run/input/dataset/manifest.json` 与 `input/recipe.yaml` | `members.test` 只含 `test-1`。Recipe 的 `evaluation.benchmark` 指向 `corsi.adapters.benchmarks.my_qa.benchmark` 和 `MyQA`。 |
| 正式评分 | 输出目录的首页和 `reports/report.json` | 有一条 `split: test` 且 `complete: true` 的评测，`conditions.tasks` 包含 `test-1`。若模型返回 `York`，指标应为 Hard 0、F1 2/3。模型可能返回其他答案，可用本页的手算检查复核固定预测。 |

### 核对协议不匹配时的失败

在临时目录生成一份完整、摘要一致的 `text_em_f1` 清单，再把它交给绑定了 `skillopt_hard_f1` 的 `MyQA.prepare()`。这能检查评分协议本身的冲突。

```sh
uv run --locked python - <<'PY'
from pathlib import Path
from tempfile import TemporaryDirectory
from corsi.adapters.benchmarks.my_qa import data
from corsi.adapters.benchmarks.my_qa.benchmark import MyQA

with TemporaryDirectory() as tmp:
    destination = Path(tmp) / "dataset"
    data.write_dataset(destination, Path("local_runs/qa-cache/local-qa-v1"),
                       counts={"train": 1, "val": 1, "test": 1},
                       seed=42, scoring="text_em_f1")
    try:
        MyQA.prepare({"manifest": str(destination / "manifest.json")}, None)
    except ValueError as error:
        assert str(error) == "SearchQA scorer differs from frozen dataset protocol"
        print(error)
    else:
        raise AssertionError("Expected a protocol mismatch")
PY
```

错误在 Benchmark 准备阶段、使用准备上下文前出现。若直接编辑已冻结的清单，内容校验也会拒绝。已有测试覆盖原始文件摘要、切分成员、协议与官方配置。 [SearchQA 场景测试](../../../tests/adapters/benchmarks/searchqa/test_searchqa_scenario.py) · [官方配置测试](../../../tests/experiments/harness_method_comparison/test_benchmark_pairs.py)

## 换成你自己的任务

- 保存数据来源、许可与固定版本，明确怎样从原始记录准备、切分和核对任务。
- 提供评分实现、结果指标及失败分数。至少留一条能手算的样本和一个协议或摘要不匹配的用例。
- 注册数据模块和评分器，登记报告指标的展示规则，并准备一份可以从 CLI 展开的配置。从生成的 Recipe 核对类名，再用完整 Test 报告核对分数。
- 正式发布时，更新支持清单和运行资源清单，并在仓外安装 wheel 验证。需要作为官方可运行案例出现时，再列入案例清单。 [支持清单](../reference/supported-components.md) · [打包配置](../../../pyproject.toml) · [案例清单](../../../config/official_cases.json)
