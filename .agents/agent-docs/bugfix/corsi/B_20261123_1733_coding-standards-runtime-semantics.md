---
title: 运行配对、回调、异常链与事件上下文
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules: [corsi, rsi-lab]
files:
  - library/operators/optimize/ahe_agentic_mutator.py
  - plugins/rsi-lab/tools/rsi_lab_core.py
  - plugins/rsi-lab/tools/rsi_lab_dataset_structured.py
  - plugins/rsi-lab/tools/rsi_lab_cannbench.py
  - src/corsi/adapters/benchmarks/paper/judge/calibration/build_iclr_manifest.py
  - src/corsi/adapters/benchmarks/paper/judge/calibration/common.py
  - src/corsi/adapters/benchmarks/paper/judge/client.py
  - src/corsi/adapters/benchmarks/paper/judge/pairwise.py
  - src/corsi/adapters/benchmarks/paper/judge/rubric.py
  - src/corsi/agents/jiuwenswarm/runner.py
  - src/corsi/kernel/execution/process_scope.py
  - src/corsi/kernel/scheduling.py
  - src/corsi/orchestration/runtime.py
  - src/corsi/reports/catalog.py
  - src/corsi/reports/comparison.py
  - src/corsi/substrate/sandbox/process.py
  - src/corsi/substrate/storage/run_events.py
  - tests/run/test_jiuwenswarm_profile_wiring.py
  - tools/verify_experiment_pair.py
designs: []
design_note: 按现有配对、调用和错误契约裁决诊断，修复异常输入与上下文隔离。
id: B_20261123_1733_coding-standards-runtime-semantics
type: B
updated: 2026-11-24
---

# 运行配对、回调、异常链与事件上下文

以 `a755336f` 为基线，核对 26 处 B905、17 处 B023、11 处 B904 和 1 处 B039。修正 51 条诊断，保留 Codex 上游种子中的 4 条。

## 配对契约

| 位置 | 数量 | 输入、边界和结果 |
| --- | ---: | --- |
| AHE 清单 `impact` | 1 | 两个影响字段与默认值按位置配对，本地构造两项默认值。配对使用 `strict=True`。 |
| RSI Lab `rsi_lab_core.py` | 2 | Run 列表与并行映射生成的摘要或配置按原始顺序一一对应，两个位置均要求等长。 |
| RSI Lab `rsi_lab_dataset_structured.py` | 4 | `_overlap` 比较字段路径共同前缀，较短路径覆盖较长路径时禁止把包含私有答案的父字段放入提示。该处显式截断。展开先检查同一记录的数组长度，再逐项、逐字段严格配对。最后一个位置将三个划分名称与三个样本数严格配对。映射回归验证了前缀保护和长度错误，后者在发布材料前失败。 |
| 论文校准 `build_iclr_manifest.py`、`common.py` | 6 | 校准清单的两个类别按相同数量抽样。指标输入的评分、标签或成对观测必须等长，长度错误报告两侧数量，避免生成截断分数。回归覆盖非空与空侧不等长。 |
| 论文 `pairwise.summarize` | 1 | 预期标签与报告先校验数量，长度基线从同一批报告生成，三者严格配对。 |
| JiuwenSwarm `runner.py` | 2 | 账单字段与内部计量字段来自两组四项声明。终态解析与部分用量恢复均要求字段一一对应。 |
| 编排 `runtime.map` | 1 | 来自调用者的输入与调用 key 在记录计划前检查数量。回归覆盖拒绝后无计划和调用终态，以及两条延迟派发分别使用自己的输入和 key。 |
| `reports/catalog.py`、`reports/comparison.py`、`tools/verify_experiment_pair.py` | 5 | 基线和候选的配置、报告与数据由同一对路径加载，所有位置按两侧严格配对，验证沿用配对报告和 CLI 用例。 |
| 沙箱 `process.py` | 1 | 子进程标准输出和标准错误各对应一个收集器，配对在启动读取线程前完成。 |
| 私有评分、历史归档构造和原生方法用例 | 3 | 分别配对固定题目与答案、任务与分数、阶段与执行类。固定夹具少一项会失败。 |

## 回调、错误诊断和事件上下文

- B023 的 15 处自维护诊断均按实际作用域处理。索引同步替换、JiuwenSwarm 终态替身、Worker 文件写回、MiniAgent 响应变换和协议分块各自绑定本轮值。连续会话测试直接传入本轮字典的 `setdefault`。真实 Linux JiuwenSwarm 的分块和连续会话验证依赖受管环境，在本机跳过。
- B904 的 9 处自维护诊断均显式保留根因。RSI Lab CANNBench 保留 `CANNBENCH_CONFIG` 错误码和消息。Judge 的 HTTP、URL、超时和 JSON 解析保留原有异常类型和消息。进程锁等待超时保留 `ExecutionUncertain` 和底层锁异常。HTTP 429 耗尽重试的回归同时核对错误类型、消息和 HTTP 原因链。
- B039 使用只读的空上下文默认值。事件作用域复制继承的标识，协调器为每次受管调用持有自己的字典，并在推进完成后恢复 token。回归覆盖内层异常退出、外层恢复、两个独立 `Context` 之间隔离和默认值拒绝写入。
- 保留 Codex 种子 `python_core/shell.py` 的 2 条 B023，以及 `python_core/client.py` 和 `python_core/subagents_v2.py` 各 1 条 B904。三个文件的 SHA-256 均匹配 `upstream.json` 声明，按固定上游来源维护。

Ruff 0.17.3 的全仓诊断从 1,137 降为 1,086。定向行为测试覆盖 RSI Lab、论文 Judge、报告、沙箱进程、事件、运行恢复、Harness 和算子。真实 Docker、固定 Linux JiuwenSwarm 环境、Windows 专用语义及依赖本地 FlashRSI checkout 的测试受环境限制。

## 固定运行资源复核

在临时副本使用 Ruff 0.17.3 修复 `profile.py` 两处、`prompt_guard.py` 一处 I001。通过实际 `load_experiment` 生成冻结配置，再经 `experiment_run.execute(..., resume=True)` 验证。原版资源和原冻结配置能够通过身份检查、进入准备阶段。排序后的资源可冻结新配置，但原配置在加载及恢复时均返回 `Jiuwen prompt profile runtime identity changed`，恢复在准备前停止。既有迁移按 [S_15 §12](../../specs/corsi/S_15_agent-components.md#12-jiuwenswarm-可信文本提示策略) 让冻结运行使用原版本。当前保留三处诊断，增加回归验证资源字节漂移会在恢复前被拒绝，且不会改写报告或生成日志。此次验证止于准备入口，未启动模型。

Codex 清单固定在 FlashRSI `78f8252dcdc275c4279418833e108f773353264e`。重新校验清单的 127 个文件，SHA-256 全部匹配。72 条 Ruff 诊断均落在登记的 15 个文件，除前述 4 条外，另外 68 条分布如下。

| 位置相对 `seed/python_core/` | 数量 |
| --- | ---: |
| `apply_patch.py`、`context.py`、`hooks.py`、`mcp.py`、`resources.py` | 8 |
| `system_skills/imagegen/scripts/` 下的 `image_gen.py`、`remove_chroma_key.py` | 53 |
| `system_skills/plugin-creator/scripts/` 下的 `create_basic_plugin.py`、`update_plugin_cachebuster.py`、`validate_plugin.py` | 4 |
| `system_skills/skill-creator/scripts/generate_openai_yaml.py` | 1 |
| `system_skills/skill-installer/scripts/install-skill-from-github.py` | 2 |

表中 `system_skills/` 位于 `resource_assets/`。首批导入记录、`NOTICE` 和来源校验测试共同约束这批文件的原样交付。仓内未发现为该基线同步新版本或记录本地补丁的机制。保留当前种子字节及全部诊断。
