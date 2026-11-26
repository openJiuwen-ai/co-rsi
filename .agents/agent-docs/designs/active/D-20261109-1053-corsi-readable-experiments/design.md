---
id: D-20261109-1053-corsi-readable-experiments
title: CO-RSI 实验目录与阅读层设计
type: D
slug: corsi-readable-experiments
status: in-development
stage: active
author: longyongliu
author_email: longyongliu@huawei.com
reviewers: []
created: '2026-11-09'
updated: '2026-11-24'
approved-date: '2026-11-09'
domain: tooling
modules:
- src/corsi/reports
- src/corsi/run
- src/corsi/substrate/storage
related:
- D-20261109-0949-corsi-qa-benchmarks
- D-20261106-1015-corsi-agent-integration
- D-20261105-1541-recipe-assembly
- D-20261114-1123-corsi-doctor
- D-20261110-1623-corsi-multi-resource-evolution
- D-20261105-1721-unified-cli
- D-20261111-1538-corsi-readable-artifacts
supersedes:
- D-20261111-1538-corsi-readable-artifacts
scope: 实验目录、准备发布、单实验阅读页、导航比较与兼容保护的统一方案
files: []
---

# CO-RSI 实验目录与阅读层设计

运行目录保存可独立核对的输入、正式事实和派生阅读页。维护者从实验首页定位结果，再回到归档确认该结果由哪一份配置、候选和评估产生。

[归档事实](../../../specs/corsi/S_04_version-records.md) · [用量解释](../../../specs/corsi/S_06_call-metering.md#外部-agent-派发与阅读层解释) · [冻结输入](../../../specs/corsi/S_11_recipe-assembly.md#5-新建与恢复) · [报告重建与发布](../../../specs/corsi/S_12_unified-cli.md#312-报告发布与完成标记)

## 工作区、正式归档与派生产物

| 层 | 位置和职责 |
| --- | --- |
| 用户工作区 | RSI Lab 持有生成的配置、作业状态、日志和运行路径。一次作业可包含结构化 Experiment 子目录；直接 Recipe 入口可直接生成归档。 |
| Experiment 输入 | reports/experiment.yaml 与 reports/experiment.json 保存冻结的展开配置和来源，input/ 保存准备后 Recipe、资源与数据计划，reports/input.json 记录 Recipe 摘要。 |
| 正式运行 | run/ 下保存 archive.jsonl、快照和调用产物；直接 Recipe 输出时以其运行根为准。报告和恢复共读同一组事实。 |
| 派生阅读层 | 实验 README、changes.md、reports/report.json、评估与演进摘要、配对与批次报告。读取同一归档可再生成，发布注意保护人工维护页面。 |

[Experiment 运行](../../../../../src/corsi/run/experiment_run.py) · [发布](../../../../../src/corsi/reports/publication.py) · [产品工作区](../../proposals/D-20261123-1634-rsi-lab-module/design.md)

## 一次发布怎样确定完成

准备发布后首先可以读到输入和未完成状态。内核运行写尝试、候选和评估；结果汇总读取归档的终止原因、选中版本与 Test 覆盖，匹配选中快照后才提供最终指标。要求最终审计时，运行正常结束且审计完整、报告可读才返回成功。判断最终成绩时检查完整读取、适用的结束原因、评测快照匹配 selected_version，以及 complete 与覆盖条件；失败计分保留分母和实际覆盖。reports/summary.md 是兼容入口。运行阶段先发布最终阅读页，再发布 logs/last-command.json 的阶段 completed 并退出，作业退出与最终审计完成分别据各自事实展示。 [报告读取](../../../../../src/corsi/substrate/reporting.py) · [结果发布](../../../../../src/corsi/reports/publication.py) · [CLI 契约](../../../specs/corsi/S_12_unified-cli.md)

阅读页可从入选快照和父本重建文件变化；比较报告先核对分割成员、模型和评分条件，然后展示成功、失败和未知用量。保留阶段日志和归档便于排查，人工页面与生成页按所有权隔离。验收时从一次完成和一次提前停止的归档重建页面，核对缺 Test、旧入口兼容、失败原因和选中快照。

论文的 TeX 差异以正式快照和父本为输入，PDF 与页面图片是派生文件。实验详情怎样选择候选及显示构建见 [论文候选预览](../../proposals/D-20261123-1634-rsi-lab-module/design.md#查看论文候选的-tex-差异和-pdf)。

## 历史决定与评审

各项决定的评审记录见下列原设计。

- 报告读取与终态。[统一命令行与显式评估设计](../../archive/D-20261105-1721-unified-cli/design.md)
- 保留阅读入口与对比报告的历史归并。[实验产物阅读入口与对比报告](../../archive/D-20261111-1538-corsi-readable-artifacts/design.md)

<details>
<summary>原方案正文、取舍与历次评审</summary>

**Experiment 管理输入与执行入口，阅读层从正式归档生成可重建的页面。** 本文集中维护实验目录、准备发布、报告刷新、修改展示和批次比较方案。准备如何避免部分目录、阅读页如何表达实际结果、刷新如何保护旧档案，分别在第 2、3、4 节说明。运行事实仍由 Archive 管理，现行接口见 [S_12](../../../specs/corsi/S_12_unified-cli.md)。

## 1 目标、职责与设计归属

用户在 2026-11-09 确认新实验自动生成可读目录，要求输入、恢复记录、报告、日志与调试材料分开。2026-11-11 的阅读层续案扩展首页、资源差异、历史导航和配对比较；2026-11-12 又明确单一完整首页、按实验类型展示和终端进度。上述阅读层方案统一由本文维护，原续案的依据和确认记录保留在 [readable-artifacts](../../archive/D-20261111-1538-corsi-readable-artifacts/design.md)。

Experiment 是公共装配与运行服务的薄入口：prepare 创建输入，run 自动准备和初始化后调用原 RunSession，显式最终留出调用原 audit；summarize 刷新单实验阅读页，index 刷新导航与批次比较。公共 init/run/eval/report 的身份、恢复和 JSON 规则继续有效。阅读层不增加内核循环、选择策略或第二份运行账本。

## 2 实验目录、校验与发布

新实验以 README.md 为阅读入口，input/ 保存准备好的输入，run/ 保存正式恢复事实，reports/ 保存冻结配置、目录归属和派生报告，logs/ 保存分阶段日志。目录元数据只证明入口归属及冻结配置身份，last-command 只记录最近命令结果。资源准备失败的暂存输入放在 _debug，缓存通过显式 --dataset-cache 定位；调试脚本和构建包不混入实验顶层。

### 2.1 准备前校验

本设计的接线约束是：Experiment 先校验 Experiment YAML，并生成内存 Recipe 计划，再调用 [D-20261105-1541-recipe-assembly](../D-20261105-1541-recipe-assembly/design.md) 的统一校验核心。校验阶段在该设计唯一维护；Experiment 不得先写 profile、资源或 Recipe 文件再验证派生配置。按 Recipe 的“数据 → 最小范围自检 → 组件 → 完整环境 → 资源准备”顺序执行，最小范围自检是组件阶段前置条件；不能复用历史 doctor 结果。

校验全部通过前不写实验目录、不下载、不捕获快照、不调用模型，也不为冻结 YAML、归属元数据或日志提前建树。数据准备、Agent 资源、迁移和报告仍由 Experiment 负责，它只消费校验后的计划，不增加第二套校验规则或内核循环。

已核实源码事实（HEAD 12cdf868）：`CO-RSI/v1_mvp/src/corsi/scenarios/experiment.py:292` 调用 prepare_profile，`:305` 写 resolved-experiment，`:310` 才 load_recipe；`CO-RSI/v1_mvp/src/corsi/scenarios/harness.py:59` 创建目录，`:61` 准备数据。上述顺序是本次需要前移校验的依据，不是修订后的实施结果。

### 2.2 发布与恢复

冻结 YAML 和派生 Recipe 通过校验及环境 preflight 后，才能创建新实验目录。prepare 在临时位置完成准备，再原子发布。新建不覆盖已有目录；恢复只接受本入口拥有的目录与原冻结配置，继续消费原 Recipe 和快照事实。组合 experiment run 只在顶层执行一次 preflight，内部 prepare/init 不重复自检或组件导入。

目录和生成文件拒绝符号链接与文件别名，POSIX 非阻塞拥有锁阻止并发编排。派生报告通过原子替换写入。运行档案的内部路径和文件名保持稳定，避免破坏恢复及来源引用。执行平台沿用 Runtime 的现行支持范围；已生成材料可在其他平台阅读。

## 3 阅读顺序与派生内容

**阅读顺序为总入口、批次比较、单实验结果、具体修改。** 每层仅使用已提交事实。页面分别展示配置规模和实际完成规模，未执行或不完整评测显示原因，未知用量和缺价格分别说明。

### 3.1 单实验首页与修改页

README.md 是唯一完整正文；已有手工首页时生成 EXPERIMENT.md，reports/summary.md 保留短兼容跳转，返回字段不变。首页先显示条件、最终百分制分数、正常完成与失败分母、累计用量及终态，配置题量、阶段明细和分项请求/Token 收入折叠区。摘要区分配置题量、可用池、实际候选和评测规模。人类页面使用初始验证、最终评测等阶段名，机器 CSV 保留技术 ID。

基线不新建空候选、空失败或空修改页；演进展示候选决策，迁移展示冻结来源及源修改链接。评测、候选和失败 CSV 有记录时新建，已有 CSV 继续刷新，无记录时保留表头。历史页面和文件路径保留。

changes.md 从公共 SnapshotStore 比较初始与最终选中版本，以及各候选相对父版本的真实差异。拒绝候选与最终资源变化分开展示，不能用 Agent 自述替代 Diff。文本差异脱敏并使用安全代码围栏；二进制或超过 200 KB 的文件不内联，单文件 diff 超过 20000 字符时截断并说明。差异或阶段用量读取失败时标记不可用，不阻止主报告保存，不伪造零用量，完整原档案保留。

reports/ 保存公开 report.json、冻结 experiment.yaml、归属 experiment.json 和 input.json 摘要。logs/ 区分 prepare/init/run，last-command.json 只记录最近命令结果，不代替内核终态。页面及 CSV 只展示数据池的公开规模，不披露题面、答案、题目成员 ID、Worker 指令或私有来源资料。

### 3.2 导航与配对比较

index 支持总目录、批次及直接实验子目录，最多四层内识别 reports/experiment.json，跳过隐藏/下划线目录、input/run/reports/logs 和符号链接。刷新已登记实验首页及 changes.md，生成总导航和批次比较页；未知历史目录只列导航，不推断成绩。手工批次 README 保留，生成页使用 EXPERIMENTS.md；手工单实验 README 保留，使用 EXPERIMENT.md 并同步链接。

自动比较按同批次、同 benchmark 分组，基线和演进必须各唯一。复用 experiment_comparison 核验配置、逐集合成员、Task 配置、初始资源及归档初始快照；冻结配置中的 training 也须比较。比较还要求正常终态、一次所选版本的完整 Sealed、相同执行模式，以及账本中唯一且一致的实际 Task 模型身份。

条件满足后显示注册主指标的百分点差值，注明是单次观察。条件不满足时只显示不可比原因，不计算差值；迁移不自动计算常规演进收益，保留显式 source-run 核验工具。每次批次刷新对每个实验只读取一次公开运行报告，阅读页与比较使用同一已提交前缀，派生 JSON 不代替 Archive。

生成标记、文件别名检查、并发写保护及原子发布继续生效。错误实验在导航中明示并使 CLI 返回 1，刷新不删除或搬动 input/run；既有版式元数据、恢复路径和 summarize/index 返回字段保持不变。

### 3.3 终端进度与失败诊断

终端进度的数据源、计数和恢复方案由[运行视图与终端进度设计](../D-20261125-1923-corsi-run-views/design.md)接续。失败诊断只披露白名单 HTTP 状态和原因，按调用起始时间及失败评测与任务过滤。

失败、未开始、未执行 Sealed 与不完整用量分别说明，不伪造零分或零成本。开发用 JUnit 与离线核验工具的输出位置、参数及历史验证见 [Feature](../../../features/F_20261110_1655_corsi-multi-resource-evolution.md#阅读层离线核验工具与开发产物)；日常命令说明集中到项目 README。

### 3.4 指标、用量与训练覆盖

最终成绩必须来自完整读取的正式报告，运行以 attempt_limit 或 evaluation_only 正常结束，评测属于选中版本的 Sealed，且满足 `complete=true AND (coverage=1 OR require_all_attempted=true)`。采用失败计分时保留原分母和成功覆盖率；“最终处理完成”不表示成功覆盖全部题目，“正常完成”也不表示答对。

首页及批次页同时显示分数、valid/planned 和 failure_scored。evaluations.csv 包含 coverage/failure_scored/errors/cancelled/not_started/denominator，task-failures.csv 仅保存安全失败元信息。取消、预算或配置故障造成未处理完时不显示有效最终成绩；缺失指标留空，用量不完整与缺价格分别呈现。公共运行命令和严格评分策略不被改写，旧运行仍需原固定实现与镜像。

主指标按冻结 benchmark 的注册评分协议命名：AIME 为 Accuracy，SearchQA 专用协议为 Hard，其余已注册文本/context 协议为 EM；F1 单列为答案辅助指标。主指标及配对差值读取注册的 primary_metric，不从 benchmark 概览推断 Joint F1 或 Answer F1。HotpotQA/MuSiQue 明示 context、不含支持事实。

资源演进报告提供 evolution.json，记录选中资源实际变化、Task/Worker 模型身份，以及 Worker diagnose/mutate、Train、Gate、Sealed 用量投影。投影遵循 UsageMeter 去重、缺价和未知语义，通过未完成评测的既定计划关联已发生用量，不向 Worker 开放报告。run 与 attempt 终态同时展示，attempt_limit 不证明改善；最终 Sealed 只按公共 audit 规则评估选中版本。

训练页按已归档完整 Train 评测统计连续完成的批次和 epoch；未完成、取消、预算或超时不能声称完整覆盖，评分失败保留原状态和分母。训练装配与基线/迁移禁用规则唯一维护于 [S_11 §3.8](../../../specs/corsi/S_11_recipe-assembly.md#38-train-epoch-训练装配)。该训练组织对齐 FlashRSI epoch，不等于 SkillOpt 反思合并算法或主表复现。刷新只更新派生页面，不改写历史评分、候选选择、输入或运行档案，也不迁移和热更新历史运行。

## 4 失败处理、数据保护与取舍

校验失败只输出脱敏的结构化结果和 stderr 诊断，不留下部分实验树，也不为了日志创建 output、_debug 或 reports。调用方如需持久保存，可显式将输出重定向到自行选择的位置；默认入口不写业务证据文件。已有目录保持不变，不能以校验失败为由清理旧材料。

校验通过并进入资源准备后，继续使用现有暂存/发布流程；该阶段失败或取消的日志和可用证据保留在本次准备归属明确的 _debug 暂存位置，并在诊断中给出实际路径。已发布实验的运行失败使用既有 logs/reports 及只读 run 事实，不覆盖旧档案。组件第三方代码的副作用按 Recipe 信任边界单独说明，不能由“没有实验树”推断整个账户无副作用。

已发布实验失败或取消后，仍尽力刷新可用阅读页；派生报告失败不能替换原执行异常。summarize/index 不调用模型、不运行评分，也不写 input/run。公共 report 继续只读。日志、错误和导出复用脱敏规则，CSV 防公式执行，Markdown 转义用户内容；阅读信息不进入 Worker 工作区或历史。

保留原始档案并重建视图，避免移动历史产物破坏恢复路径、源运行引用和复现命令。用户在后续阅读层修订中允许旧目录生成导航，但没有授权迁移或覆盖原档案。该区别替代初稿中“index 只识别新批次”的限制；单一首页及按需生成页面替代初稿的重复摘要和空页面。

## 5 验收计划与交接

验收通过公开 CLI、真实临时目录和本地 HTTP 模型替身进行，区分计划与实际验证结果。实际执行记录不回填本设计。

- prepare/run/最终留出/恢复正常工作；等价 Recipe 与 Experiment 使用同一校验核心，单条顶层命令只预检一次。
- 派生 Recipe、组件或环境校验失败时，没有新增业务目录，原输入和已有目录字节不变；资源准备失败才在归属明确的 _debug 保留证据。
- summarize/index 不新增模型请求，刷新前后 input/run 和手工文件字节不变；日志损坏或输出失败不影响业务结果。
- 正常、失败、未完成、基线、演进和迁移均有明确首页；旧 summary 跳转有效，新基线无空修改页，失败分母与正式评分一致。
- 修改页使用实际快照差异；配对条件、模型或资源不一致时显示原因，不生成可靠提升结论。
- 历史批次可导航，符号链接、别名、并发写、脱敏和 CSV/Markdown 边界保持有效；开发 XML 不被识别为实验。
- 安装 wheel 后仍可使用入口，旧 CLI JSON 和只读行为保持兼容；Linux 锁定环境的验证采用原依赖，不产生新的付费调用。

## 6 评审、设计修订与历史归并

### 2026-11-11 阅读层扩展批准

用户在 2026-11-11 批准 [D-20261111-1538-corsi-readable-artifacts](../../archive/D-20261111-1538-corsi-readable-artifacts/design.md) 的阅读层扩展：总入口、批次比较、单实验结果与实际修改分层展示，并保留历史档案和手工首页。该批准只覆盖相应阅读层章节，不表示本文整篇在 2026-11-09 获得用户评审。原设计的作者、`reviewers: [用户]`、批准日期与完整取舍均保存在 archive；本文原 frontmatter 保持不变。

### 2026-11-12 输出规则确认

用户批准单一完整首页、按实验类型展示、终端进度和安全失败说明，替代重复正文及空页面默认生成。完整确认记录与参考依据保存在上述归档设计，当前方案由第 3、4 节承接。

### 2026-11-14 准备校验与失败证据边界

用户对话确认第一批文档归属，授权在本设计补充 Experiment 的内存计划、准备前校验和失败证据边界。保留原 author longyongliu、active/in-development 状态及历史批准字段，不把本次新增目标归入历史批准；本次不新增 approved 或实施结果。

当时确定的接入顺序为：先接入 Recipe 校验核心，再接入 [doctor](../../archive/D-20261114-1123-corsi-doctor/design.md) 必需环境检查，最后调整目录发布时机。[使用 Skill 方案](../../archive/D-20261114-1126-corsi-usage-skills/design.md) 引用这些行为。S_12 同步 Experiment 准备与失败边界，S_11 承接 Recipe 校验核心；相关 Spec 在该日期记录为目标契约，待评审与实施，文档同步不代表批准。

组合命令按 S_12 §3.6 执行：`experiment run` 在自动 prepare 前只执行一次 preflight，内部 prepare/init 不重复自检和组件导入。`experiment prepare` 与 `experiment run` 分别作为顶层入口时，各执行一次 preflight。

### 2026-11-16 历史归并

旧设计以原标识归档，本文通过 `supersedes` 承接当前阅读层方案；归档文件以 `superseded-by` 回指本文。完整历史内容只在 archive 维护，不复制到本节。此次归属整理不新增批准或实现验收结论。

</details>
