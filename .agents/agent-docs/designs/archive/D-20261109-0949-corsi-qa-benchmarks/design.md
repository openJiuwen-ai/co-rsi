---
id: D-20261109-0949-corsi-qa-benchmarks
title: CO-RSI 主实验表问答基准扩展
type: D
slug: corsi-qa-benchmarks
status: superseded
stage: archive
author: longyongliu
author_email: longyongliu@huawei.com
reviewers: []
created: '2026-11-09'
updated: '2026-11-23'
approved-date: '2026-11-09'
domain: harness
modules:
- src/corsi/adapters/benchmarks
- src/corsi/run
related:
- D-20261106-1015-corsi-agent-integration
- D-20261105-1420-evaluation-engine
scope: HotpotQA、NQ、TriviaQA、MuSiQue 的固定发布题池与 YAML 装配
files: []
archived-date: '2026-11-23'
superseded-by: D-20261105-1420-evaluation-engine
---

# CO-RSI 主实验表问答基准扩展

> 2026-11-23 维护位置调整。整理前阶段为 active，状态为 in-development。归档保留原方案和当时的评审依据。

- QA 任务身份、上下文及基准专用评分。[任务准备与三分评估](../../proposals/D-20261105-1420-evaluation-engine/design.md#任务准备与三分评估)

## 范围与确认

基线为 co-rsi-architecture / 34f1603。用户在说明首批为 HotpotQA、NQ、TriviaQA、MuSiQue，区分 HotpotQA context 答案评分与主表 Joint F1 后回复“同意”。此记录承接该范围确认，不表示用户评审过实现或取得真实成绩。旧 Agent 接入设计的快照、权限、计量与 Runner 决定继续有效；本方案仅扩展基准适配层，不修改其他保护设计及 figures。实施与验证续写 C_开发与验证记录.md。

## 已核对事实与方案

本地 FlashRSI README 主结果表有 SearchQA/HotpotQA 源任务与 NQ/TriviaQA/MuSiQue 迁移任务。其 QABenchmark 管理题目与评分，_prepared.py 校验固定发布包，runner 装配 YAML。固定 HF 仓库 RUC-NLPIR/FlashRSI revision 8e226b748e648d4e001cf247f255cfb9eb752292 提供上述四个基准的 Parquet、split_ids 和 manifest。NQ/TriviaQA 是 MRQA public dev 的自定义实验角色，不是原生 NQ/rc.wikipedia；MuSiQue 来自官方 dev；HotpotQA 为历史 750 题实验成员。

采用该固定发布包，逐文件 SHA 固定并保留原始 split_ids。Train/Gate/Sealed 映射 train/dev/test；各角色内按 seed/ID SHA 排序选子集，完整题池先查 ID、问题与题族重叠。MuSiQue 同时核对 decomposition ID。不能把公开实验角色声称为官方隐藏 test。数据及评分标签位于 source 快照之外，只进入 Benchmark 私有准备域；公开题面仅保留上下文和问题。

HotpotQA 首批只提供 context + 官方答案 EM/F1（含 yes/no/noanswer 特例）；不实现检索/Joint F1。MuSiQue context 使用原生答案别名最大 EM/F1；NQ/TriviaQA 明确 MRQA text_em_f1，与 FlashRSI prepared 路径一致。各协议独立 grader_id，correct 映射答案 EM，沿用 AgentGate；MuSiQue F1 为报告指标，不静默更改 Gate。固定评分来源和许可证随包保存。

为读取发布包，增加显式可选 qa 数据 extra（PyArrow），以 uv 更新现有锁；不替换核心依赖或现有 Windows 环境。不引入 FlashRSI 运行依赖。仅 prepare/init 的数据校验需要该 extra。

YAML 经现有 prepare_profile 编译 Recipe，继续公共 init/run/eval/report；不扩展内核。提供 smoke/pilot/full 配置（full 仅配置，不默认真实运行）。冻结迁移通过 YAML transfer_from 指向已完成源运行：只提取 selected_version 的 prompts/system.md，固定来源 run/snapshot/prompt SHA，要求目标 loop.max_attempts=0。目标 Train 不交 Worker，Gate/Sealed 继续公共评估流程；迁移 source 与独立基准演进分别报告。

## 取舍、失败路径与兼容

不直接下载原生完整大库：它们与主表发布题池不同，依赖和下载量更大。优先小型固定发布包，不为了省数据依赖手写 Parquet 解码。拒绝任意 URL、未知协议、损坏缓存、缺失角色、重复题族、篡改成员/来源/评分。离线缺缓存立即失败，不隐式联网；准备目录不覆盖。AIME/SearchQA 原协议、CLI 默认和既有配置保持。

## 验收计划

离线 fixture 覆盖四个真实 schema、划分/标签投影、族重叠、来源/成员/评分漂移、负向 YAML 与冻结迁移；评分对照本地 FlashRSI 实际函数。Linux/Docker 使用 uv 和锁定环境验证 YAML→prepare→init→公共 Runner，回归 AIME/SearchQA 与权限/计量路径；检查安装 wheel 独立资源。离线通过后，四基准最小真实 smoke，包含 HotpotQA 一候选闭环及冻结 Prompt 迁移，检查 Sealed 完整性、账本与 Worker 实际输入，恢复不新增调用。真实小样本不作为优化收益或主表复现成绩。

## 2026-11-09 数据策略细化

同角色重复问题默认拒绝；允许 YAML 显式 duplicate_questions: exclude，排除整个组，绝不任取一个答案或改 ID。跨角色题族默认拒绝，允许 overlapping_families: exclude 排除所有受影响角色的全部相关记录，记录族键与排除 ID；跨角色直接重复问题仍拒绝。MuSiQue 配置采用两项显式策略，派生 manifest 必须记载排除成员及可用数量，full 只能选择过滤后的可用全池。该细化维持用户确认的数据隔离与可复现要求，实际源数据发现及验证归 C 记录，不视为新增基准或扩展优化表面。
