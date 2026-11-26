# 第一次评测并演进一个 Agent

先评测初始 MiniAgent Harness，再运行演进。最后用两份报告确认选中了哪个版本，以及它在相同测试条件下比初始版本表现如何。已经按首页跑过基线的读者可以从[读取基线报告](#读取基线报告)继续。

以下命令从源码目录运行，Windows 使用 PowerShell。使用 wheel 时，把 `uv run corsi` 换成 `corsi`。

终端在 stderr 显示准备、初始化、实际算子阶段和评测进度。交互终端在同一行更新当前评测，重定向时逐行追加。一题的全部计划采样获得有效评分后计入已评题数，有效零分也计入。有效采样、失败和未完成另列。阶段和评测显示可确认的轮次、版本、划分、成绩及裁决理由。恢复沿用已持久化的数量。`--format json` 的结果仍从 stdout 读取。详细诊断见实验的 `logs/` 或直接 Recipe 的 `logs/runtime.log`。

## 查看要执行的配置

两条命令共用 `builtin:searchqa/searchqa.yaml`。 `evaluate` 使用初始 Harness 回答 Test，`run --audit-final` 在演进后用同一组 Test 评估选中版本。每条命令使用独立的输出目录。

执行前可先预览所选实验、评测任务和每个角色的 Harness。基线只准备负责答题的 Target。演进还会显示 Worker 的后端、执行方式、镜像和各操作预算。官方配置默认分别为支持的角色使用容器。预览和 `corsi agent check` 可在 Docker 停止时执行。需要查看完整配置时，加上 `--format json`。

```sh
uv run corsi agent plan --config builtin:searchqa/searchqa.yaml --format json
```

## 准备案例和运行环境

首次从源码运行 SearchQA 时，先执行 `uv sync --locked` 安装开发环境。在执行命令的目录创建 `.env`，填写答题模型的连接信息。

```dotenv
OPENAI_BASE_URL=<容器可访问的模型服务地址>
OPENAI_API_KEY=<模型服务密钥>
MODEL_NAME=<答题模型名>
```

运行演进时再设置 `WORKER_MODEL_NAME`。已有模型环境文件时，可用 `CORSI_MODEL_ENV_FILE` 指定该文件的绝对路径。需要检查环境时运行 `uv run corsi doctor --experiment builtin:searchqa/searchqa.yaml`。

## 运行基线

启动 Docker（Windows 上打开 Docker Desktop），在源码目录执行下面的命令，让 MiniAgent 回答 SearchQA 测试题。CLI 会准备所需的镜像和容器。

```sh
uv run corsi evaluate --config builtin:searchqa/searchqa.yaml --output ./runs/searchqa-baseline
```

执行基线只需答题模型凭据。

### 读取基线报告

打开 `runs/searchqa-baseline/README.md`。先确认报告标为基线并使用初始 MiniAgent Harness。然后看「最终成绩」中的 Hard 和完成题数。完成题数说明有多少题得到可评的答复，Hard 才是严格匹配成绩。最后看「用量」中的实际答题模型和 Token。这份报告给演进提供比较起点。

也可以在终端运行 `uv run corsi report --output ./runs/searchqa-baseline` 读取这份报告。

## 运行演进并读懂一次候选裁决

演进配置在 Train 上收集反馈，按策略修改 Prompt、Skill 或工具等可编辑资源，再用 Validation 判断候选能否晋升。正常结束时，`--audit-final` 为选中的版本执行 Test。

```sh
uv run corsi run --config builtin:searchqa/searchqa.yaml --output ./runs/searchqa/evolution --audit-final
```

在主机打开 `runs/searchqa/evolution/README.md`。先在「尝试」表中查看第一轮的结果和原因，再沿「查看实际资源修改与来源」进入 `changes.md`。需要核对快照 ID 时，打开 `reports/report.json`，对照 `attempts` 中记录的父版本、候选和裁决，以及报告顶层的 `selected_version`。

一次记录可以这样读。以初始版本为父版本，候选改动了 `prompts/system.md`，框架在 Validation 上得到父本与候选的结果，并将候选记为「晋升」。最后核对 `selected_version` 是否对应这个候选。尝试表中也可能出现无修改或候选被拒绝的记录，报告会继续使用当时符合选择规则的版本。

## 比较最终版本

当前 Experiment 返回 `final_complete: true` 时，最终 Test 已完成，累计用量包含这次评测。两次运行都获得完整的 Test 结果后，用比较命令核对初始快照、Test 任务、评分协议和实际答题模型。条件一致时，再读两份报告的最终 Hard、完成题数和用量，并核对 `selected_version` 对应哪个版本。 [评估与版本比较](../explanation/evaluation-and-comparison.md)

```sh
uv run corsi report --output ./runs/searchqa/evolution --compare ./runs/searchqa-baseline
```

一份实际生成的离线报告可以这样写。「第一次尝试改了 `prompts/system.md`，候选 Validation 从 0% 升至 100% 并被采用。基线和选中版本在同一题上的 Test 分别为 0% 与 100%，已知累计用量分别是 6 和 72 Token。」这份归档使用本地模型替身和一题 Test，结果用于演示怎样阅读报告。

如果选中的仍是初始版本，可以写成「本次演进没有采用候选，最终 Test 评测的是初始 Harness」。演进报告的总用量还包含搜索阶段。比较单次答题成本时，查看报告中单列的最终 Test 用量。

## 从历史候选或轮末继续

`corsi checkpoint list --source RUN` 列出正式归档中的候选节点与已提交轮末。候选节点用 `source_run_id`、`node_id` 和 `snapshot_id` 固定选择。轮末用 `source_run_id` 和 `checkpoint_id` 固定选择。源运行推进后仍可按同一组 ID 选中原位置。

```bash
corsi checkpoint list --source ./run-a
corsi checkpoint preview --source ./run-a --source-run-id RUN_ID --checkpoint-id round:3
corsi checkpoint create --source ./run-a --source-run-id RUN_ID --checkpoint-id round:3 --output ./run-b
corsi run --resume --output ./run-b
```

选择候选时，把 `--checkpoint-id round:3` 换成列表中的 `--node-id NODE_ID --snapshot-id SNAPSHOT_ID`。新运行从首轮开始。选择轮末时，新运行从下一轮开始。新目录保存独立的 `run_id`、有效 Recipe 与来源标识。原目录恢复仍使用 `corsi run --resume --output ./run-a`。

给 `preview` 和 `create` 传入同一个 `--override overrides.yaml` 可预览并应用 Recipe 覆盖。例如 Batch 可以将 `orchestrator.config.candidate_count` 改为 8。轮限仍以完整运行的绝对轮序计算。预览返回起始轮、继承的任务与评分、要重建或补评的依赖以及逻辑字节估算。含评分相关算法状态的 ACE、AHE、RRSI 要求原评分条件，改变条件时可从候选创建新运行。

## 使用自己的问答数据

在已有 Experiment 中替换整个 `benchmark` 配置。基线或冻结迁移可只提供 Test。提供 Train 时同时提供 Validation，演进配置使用全部三个切分。每个路径相对于声明它的 YAML。JSONL 每行放一条记录，框架按文件行序登记任务。需要逐条向模型发送时，将评估并发设为 1。框架按输入派生题量，如配置显式声明 `counts`，准备时核对实际题量。训练采样可使用 `seed`，缺省为 `0`。

```yaml
benchmark:
  name: musique
  source: local
  scoring: musique_answer_em_f1
  options:
    splits:
      test: data/musique-test.jsonl
```

| 名称 | 每行的字段 | 可选评分 |
| --- | --- | --- |
| `musique` | MuSiQue-Ans 的 `id`、`question`、`answerable: true`、`answer`、`answer_aliases`、`paragraphs`。段落提供 `title` 和 `paragraph_text`。 | `musique_answer_em_f1` |
| `hotpotqa` | `_id` 或 `id`、`question`、`answer`、`context`。上下文使用 `[标题, 句子列表]` 的数组，或同长 `title` 和 `sentences` 数组。 | `hotpot_answer_em_f1` |
| `nq`、`triviaqa` | MRQA v2 问题记录的 `qid`、`question`、`answers` 加所属段落的 `context`。每行应为一题。 | `text_em_f1` |
| `searchqa` | `id`、`input` 和 `answers`。保留 SkillOpt 题面中的完整指令、上下文与问题分隔。 | `skillopt_hard_f1` 或 `text_em_f1` |

MuSiQue 的一条示例记录如下。

```json
{"id":"q-2","question":"Which city hosted the event?","answerable":true,"answer":"London","answer_aliases":["City of London"],"paragraphs":[{"title":"Event","paragraph_text":"The event took place in London."}]}
```

评估配置使用 `loop.max_attempts: 0`、`training: null` 和 `orchestrator: {use: evaluation, operators: {}}`。保留所选 Harness 及其他运行参数，再执行 `corsi evaluate --config my-evaluation.yaml --output runs/my-evaluation`。输出的 `input/dataset/manifest.json` 记录输入 SHA-256、切分成员顺序、评分协议和准备后的文件摘要。Target 只接收公开题面。参考答案及别名保存在评分侧私有文件，普通 Train 反馈沿用评分与执行证据。将运行目录按含私有答案的工件管理。

### 从历史 FlashRSI 配方迁移

`flashrsi_fixed_v1` 和 `flashrsi_prepared_v1` 已退役。恢复旧运行需要创建它的 CO-RSI 版本和原输入。当前版本可读取已有归档中的记录与报告。新实验请自行准备 JSONL，选择原题目的身份和顺序，并核对新适配器生成的题面与预期评分。使用新的输出目录保存这次实验。SearchQA 的 `skillopt2000` 保留为独立的正式入口。 自备数据运行也会冻结适配器实现身份。恢复时若提示实现摘要不一致，使用创建该运行的版本。

[历史固定成员和来源](../../../experiments/harness-method-comparison/README.md#历史基线与主表对照) · [历史迁移组合](../../../experiments/transfer/README.md#历史对照)
