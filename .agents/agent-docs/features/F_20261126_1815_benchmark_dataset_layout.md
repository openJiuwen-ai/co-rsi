---
id: F_20261126_1815_benchmark_dataset_layout
title: 独立问答数据集适配与用户切分
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules:
- src/corsi/adapters/benchmarks
- src/corsi/run
- src/corsi/reports
- plugins/rsi-lab
files:
- src/corsi/adapters/benchmarks/registry.py
- src/corsi/adapters/benchmarks/searchqa
- src/corsi/adapters/benchmarks/hotpotqa
- src/corsi/adapters/benchmarks/nq
- src/corsi/adapters/benchmarks/triviaqa
- src/corsi/adapters/benchmarks/musique
- src/corsi/run/experiment.py
- src/corsi/run/experiment_composition.py
- src/corsi/run/experiment_run.py
- tests/integration/experiments/test_user_qa_inputs.py
- tests/integration/packaging/test_qa_wheel.py
- tests/support/native_methods.py
designs: []
design_note: 设计在对话中确认。最终修订将 context_qa 的 FlashRSI 发布题池和历史切分交还实验作者。
---

# 独立问答数据集适配与用户切分

Benchmark 按数据集解释记录和评分。实验作者选择成员、顺序、切分及迁移关系。CO-RSI 通过原 Experiment 入口装配任务、隔离答案并归档。开发基线为 `9084a0fa153125acc68f0e8dcc5f3f30c872bed1`。

[Recipe 装配契约](../specs/corsi/S_11_recipe-assembly.md) · [问答数据契约](../specs/corsi/S_15_agent-components.md#8-自备问答数据) · [用户操作](../../../docs/usage/cli.md#使用自己的问答数据)

## 入口和决定

`benchmark.source: local` 要求 `benchmark.options.splits.test`。提供 Train 时同时提供 Validation，演进使用完整三组。JSONL 行序进入任务和成员清单。显式 counts 校验实际行数，缺省时推导。训练 seed 用于采样器。适配器只把上下文和问题投影到公开任务，评分器从私有参考答案取标签。清单保存原始文件和准备后文件的 SHA-256、成员及评分协议。用户在发布输入前中断后恢复时需使用原文件版本。发布完成后，恢复直接读取运行目录。

SearchQA 保持 SkillOpt 参考题面的来源及两种评分语义。它的既有评分绑定路径和代码身份保留，自备输入使用同目录的新准备入口。其余四项的题面构造和评分分别落入对应目录。NQ 和 TriviaQA 使用 MRQA v2 每行一题的形式。自备输入的各评分器冻结其数据校验模块及参考答案基类的实现身份。基线中的固定包 Train 标签反馈随该入口退役，普通 Train 使用现有运行器的评分和执行反馈。

## 基线影响

| 基线路径 | 实际处理 |
| --- | --- |
| `examples/searchqa_harness/` 的发布题池、方法比较中的 SearchQA 抽样与全量、AIME 配方 | 继续运行，保留原题集、评分、约束与配对条件。 |
| 方法比较的 `miniagent-{searchqa,hotpotqa}-component-fixed.yaml` | 两份固定包配方退役。 |
| 方法比较的 `{miniagent,jiuwenswarm}-hotpotqa-{baseline,component,ace,ahe,gepa,opro}.yaml` | 十二份 FlashRSI 发布题池配方退役。 |
| `experiments/transfer/` 的目标基线和迁移 YAML | 十八份退役，其中六份使用固定包、十二份使用发布题池。NQ、TriviaQA、MuSiQue 的历史条件留在基线 Git 对象和历史说明中。 |
| `examples/jiuwenswarm_harness/jiuwenswarm-hotpotqa-smoke.yaml` | 历史配方退役。JiuwenSwarm 环境自检说明指向原有的一题 Hello World。 |
| 官方入口与 RSI Lab 的历史别名、数据片段、Compose 和 Lab 固定包挂载 | 移除退役配方的活动入口与固定包挂载。保留其他配置和可用的用户数据接入。 |
| `context_qa`、`fixed_dataset`、Parquet 准备依赖 | 删除旧运行实现和固定包导入路径。旧模块及评分身份由只读报告识别。需要继续执行旧运行时回到创建它的版本。 |
| SearchQA 评分声明 | 将原声明原文移到仓库根目录并纳入 wheel 单一许可资源，数据格式和版本另由来源清单记录。 |

活动配方没有自动换用其他题集。实验作者提交自备题时核对题面、顺序、答案与评分，并新建运行目录。

## 验证与恢复边界

- 从公共 CLI 执行 MuSiQue Test，模型替身按给定顺序收到两道题，别名 EM/F1 均为 1。私有答案和 decomposition 未进入模型请求。准备完成后移走原始文件，再次恢复没有重发请求。
- 从公共 CLI 执行带 Train、Validation 和 Test 输入的 SearchQA。独立 Train 和 Test 评估使用实际题面，Train Hard/F1 均为 1。HotpotQA 演进与 MuSiQue 冻结迁移回归核对 Worker 证据及恢复。
- 使用 `9084a0fa` 的代码和测试夹具在临时目录生成两份历史归档。当前版本读取两份报告。SkillOpt SearchQA 恢复后的 Hard 为 1，归档 SHA-256 为 `7bc6e0e188fcead57312973b8ca7387b81e5edb093ef76187ce116418f9cb516`。固定包 NQ 的恢复返回原版本提示，归档 SHA-256 为 `3f7bf64873b0dbef88fcbbeafea24e1db4cc42ee0d171918a2ec051a2d17f782`。两份归档在读取和恢复尝试前后的摘要相同。
- 用 `uv build --offline` 构建 wheel，从独立的 macOS CPython 3.13 环境安装。使用 `CORSI_INSTALLED_PYTHON` 执行 [仓外 QA 验收](../../../tests/integration/packaging/test_qa_wheel.py)，逐项核对注册、来源、用户输入和准备产物。常规 SearchQA 的仓外执行与恢复使用同一已安装候选。

相关 Python 回归通过 887 项、跳过 4 项。最后一轮兼容复查针对旧包路径及 ACE 封装内的两种历史模块引用，4 项通过。RSI Lab 前端行为测试通过 21 项。最终 wheel 以锁定依赖重新安装并通过 7 项仓外验收。wheel SHA-256 为 `32e30537c4864161405ad0c80a0d0b8de891290e3ac7e7106931c9b4e03519de`。

本次验收使用合成夹具和本地模型替身。真实模型、FlashRSI 原始数据和真实 Docker Lab 环境的执行留待各自环境验证。

## 审查返修

自备输入中的 Unicode 分隔字符保留在题面正文。返修前后的 CLI 行为、仓外 wheel 和基线恢复验证见 [JSONL 记录边界修复](../bugfix/corsi/B_20261126_1821_qa_jsonl_record_boundaries.md)。

本轮返修移除自备问答的共享输入模块和评分父类。五个数据集各自校验来源与清单、构造任务、计算分数，并直接复用参考答案基类。注册表按所选数据集分派准备入口。自备输入的冻结实现摘要随代码布局更新，已经冻结旧实现的试跑使用创建它的版本恢复。

本轮以锁定依赖离线构建并安装 wheel。仓外验收 7 项通过，覆盖五项注册、来源及自备输入准备，以及运行和无重放恢复。另使用 `9084a0fa` 创建 SkillOpt SearchQA 与固定包 NQ 的合成归档。当前 wheel 恢复 SearchQA 时成绩和请求数相同。固定包 NQ 报告可读，继续执行提示使用原版本。两份归档字节均一致。wheel SHA-256 为 `4a14c1a42f7cc3f69a90ee212db989e0bd7e45dc86ffa82f6dd50a509eec117f`。RSI Lab 前端行为测试 21 项通过。

源码定向回归 84 项通过，覆盖公开 Test、含 Train 的评估、组合配方、评分及恢复。追加复测中 63 项通过。HotpotQA 方法实验的合成夹具改为声明自己生成的成员，已通过数据准备并进入演进。扩展方法与资源演进用例仍有 Worker 未取得 `CORSI_BROKER_URL` 及其下游断言失败，资源演进的 skill 用例在 `9084a0fa` 也复现失败。真实模型和 Docker Lab 未验证。
