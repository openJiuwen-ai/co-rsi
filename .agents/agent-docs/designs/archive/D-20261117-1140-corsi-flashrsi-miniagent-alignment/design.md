---
id: D-20261117-1140-corsi-flashrsi-miniagent-alignment
title: FlashRSI 主表 MiniAgent 的 C 侧适配
type: D
slug: corsi-flashrsi-miniagent-alignment
status: superseded
stage: archive
approved-date: '2026-11-17'
author: longyongliu
author_email: longyongliu@huawei.com
reviewers:
- 用户
created: '2026-11-17'
updated: '2026-11-23'
domain: harness
modules:
- experiments/harness-method-comparison
- experiments/transfer
- src/corsi/agents/miniagent
- library/orchestrators
tags:
- corsi
- flashrsi
- miniagent
- fixed-dataset
- gepa
- ace
- opro
- ahe
scope: C 侧对齐主表相关历史实验；仅承诺 Experiment 主入口；A 仅允许零演进 Sealed-only 的最小兼容修正
related:
- D-20261112-1950-corsi-yaml-native-methods
- D-20261110-1623-corsi-multi-resource-evolution
- D-20261123-1634-miniagent-harness
- D-20261116-1028-evolution-orchestrator
- D-20261105-1541-recipe-assembly
- D-20261105-1420-kernel-runtime
- D-20261105-1420-evaluation-engine
files: []
archived-date: '2026-11-23'
---

# FlashRSI 主表 MiniAgent 的 C 侧适配

> 2026-11-23 维护位置调整。整理前阶段为 active，状态为 in-development。归档保留原方案和当时的评审依据。

- 固定成员、评分、模型与对照条件。[FlashRSI 对照与可比性](../../../../../experiments/harness-method-comparison/README.md#flashrsi-对照与可比性)
- Target 与 Worker 两条链。[从 Harness 注册到一道题的输出](../../proposals/D-20261123-1634-miniagent-harness/design.md#从-harness-注册到一道题的输出)
- OPRO 父本、AHE 保留和终选。[原生方法与交付](../../active/D-20261116-1028-evolution-orchestrator/design.md#原生方法与交付)
- 旧配置与冻结输入。[历史名称、冻结配置与恢复](../../active/D-20261105-1541-recipe-assembly/design.md#历史名称冻结配置与恢复)
- 提交复用与恢复。[中断恢复与记录迁移](../../active/D-20261105-1420-kernel-runtime/design.md#中断恢复与记录迁移)
- 固定包、公开输入与私有判分。[任务准备与三分评估](../../proposals/D-20261105-1420-evaluation-engine/design.md#任务准备与三分评估)

## 1. 目标与确认范围

本设计将 SearchQA、HotpotQA 的 GEPA、ACE、OPRO、AHE 从“适配 A 当前算法”调整为“按 FlashRSI 主表相关历史实验组织”。模型由用户现有环境变量提供，使用 deepseek-flash；不读取、修改或提交根 .env。数据采用指定固定包，不将模型或数据差异作为本轮阻断条件。

用户先确认进入设计阶段，成稿后明确答复“允许该最小 A 兼容修正，实施完整方案”。本方案及限定的 A 例外已获实施批准。实际实施与验证由 jw-dev 维护 F 记录，设计中的目标不代表代码已经完成。

本设计局部替代 [D-20261112-1950-corsi-yaml-native-methods](../D-20261112-1950-corsi-yaml-native-methods/design.md) 中 OPRO 的 Batch/Gate 选择、AHE 的六个已有文件及最后版本交付、统一单轮 Worker 的选择。旧设计的公共 Runner、权限、计量、失败报告和数据隔离原则继续适用；旧实验及 component_rca 行为不在本轮改写范围内。

## 2. 参考版本与证据边界

| 资料 | 固定版本 / 位置 | 用途 |
| --- | --- | --- |
| FlashRSI | RSI/code/FlashRSI；cbba2e081108ae98dad0477d147a36c1499086df | examples/experiments 中对应 MiniAgent YAML、算法与 Worker 实现 |
| 官方历史过程 | 上述仓库 docs/public/experiment-data/{searchqa,hotpotqa}/{gepa,ace,opro,ahe}.json 及 resources/ | 实际父子关系、保留与终选、修改的资源内容 |
| 数据仓库 | RSI/code/rsi-experiment；gxh_experiment；b464e6931189d5da74bd644fc564fed54faf4823 | datasets/flashrsi_fixed_v1，复用既定分割 |
| 数据包身份 | flashrsi_fixed_v1；manifest SHA256：14a81c76d302c66aa786f44da48f01f9b0cba8e1419d631b2526b1959c7735c5 | 导入前校验及运行身份 |

配置依据是 examples/experiments/{method}-miniagent-{benchmark}.yaml，不能换成 quickstarts 或算法缺省值。过程档案省略 test 结果和完整模型会话，不能声称已经核验主表每个数字的原始生成链。

历史视图的 OPRO selectionRule 写“每次从固定 seed 提案”，但资源 states.parent 由原始 parent_id 直接导出，显示父本随 Train 最佳版本推进；当前算法源码也采用 parent=self._best()。本设计以父子记录和源码为准，修正此前“固定初始父本”的解释。官方初始 Worker source_dir 未完整公开，无法证明其全部资源字节；exports 是最终 Harness，禁止直接作为初始 Harness。

## 3. 对齐表

### 3.1 算法和调用结构

| 项目 | FlashRSI 依据 | CO-RSI 当前 | 拟采用 |
| --- | --- | --- | --- |
| GEPA 搜索 | 实验 YAML：1 epoch、反思 batch 3、skip perfect、Pareto、no merge、evidence 24000、seed 42 | 这些参数一致 | 保持，预算按完整 Train/Gate 大小重新推导，不硬套旧 11 次上限 |
| GEPA 提案 | algorithms/gepa 的一次 ask 完成反思与指令生成 | Diagnose、Mutate 各一次模型调用 | Diagnose 仅组织 Train 证据，Mutate 单次调用；继续使用 A 的 population 编排 |
| ACE | offline、1 epoch、batch 1、max_steps null、eval_steps 100、反思 3、curator_frequency 1、playbook 8000、edit_budget 4、evidence 24000 | batch 8、eval 1、playbook 80000 | 按左栏 YAML 设置；保留 A 的任务流、经验操作、周期验证及 offline 最优交付 |
| OPRO | 5轮×4候选、history 20、threshold 0.1、few_shot 3、evidence 24000、seed 42 | 4轮×4候选，额外 Diagnose 调用，evidence 30000 | 5×4直接文本提案；不为重复或空提案补采样 |
| OPRO 父本/终选 | 每轮从当前 Train 历史最佳提案，同轮共享父本；Train 历史全局最优交付 | 通用 Batch、正式 Gate 严格提升/保留率/Token 比例筛选 | C 编排使用 Train 历史；同分保留较早者；不额外用 Gate 改写 OPRO 结果 |
| AHE 迭代 | max_steps 5、target_score 1、use_debugger true、debugger_max_tasks 10、evidence 30000 | 4步、debugger 8 | 按左栏配置；保留 A 的逐步修改、manifest 与 Train 归因 |
| AHE 终选 | 历史 selection-dev 对初始和保留版本选优 | 最后保留版本交付 | 正常结束后对这些版本运行完整 Gate，最终选择最高分，平分保留较早者 |
| AHE 编辑范围 | evolve_scope={*}；Target 声明全部组件；支持新增/删除 | 六个已有精确文件，最多6次文件操作 | YAML 开放全部声明组件的目录；支持增删；edit_budget:null，不额外限制文件数 |

### 3.2 执行条件

下表为每次输出 Token 上限、每次调用/任务超时；均使用 high reasoning。Target 最多10轮；Agent Worker 最多10轮。重试字段按对应官方 YAML 显式保留，不把 max_retries 和 llm_max_retries 混为同一层重试。

| 实验组 | Target Tokens / 秒 | Worker Tokens / 秒 | Worker 类型 |
| --- | --- | --- | --- |
| SearchQA ACE、OPRO、AHE | 16384 / 300 | 32768 / 600 | ACE/AHE：MiniAgent；OPRO：直接 LLM |
| SearchQA GEPA | 32768 / 600 | 65536 / 900 | 直接 LLM |
| HotpotQA 四方法 | 32768 / 600 | 65536 / 900 | GEPA/OPRO：直接 LLM；ACE/AHE：MiniAgent |

CO-RSI 当前四方法统一 Target 16384/300、Worker 32768/600，AHE 编辑器另为30轮/1200秒。拟改为上表；保持模型环境变量引用，模型实际名称写入运行身份，不把凭据写入 YAML。原始 shell、文件工具、仅模型网络出口、空初始 Skill 保持现有受控条件。

Broker 的可信服务许可至少容纳 65536 Tokens 和900秒；每个 Target/Worker 请求仍受自己的较低预算约束。10轮不等于最多10次 HTTP 请求：MiniAgent 耗尽工具轮次后可能追加 forced answer，配置的 SDK 重试也会增加请求；调用许可须按原生路径推导并记录，不能以硬编码10次提前截断。改动 config/broker.yaml 时保留 JiuwenSwarm 已有镜像许可。新方法取消无官方依据的6小时/24小时整轮硬截止；保留明确的单题/单次 Worker 超时、取消和已知用量保护。整次评估/阶段期限若保留，应由题数和单题上限推导，不能让原7200秒隐式截断更大的固定集合。

## 4. 数据导入与评分

| Benchmark | Train | Gate | Sealed | 路线 |
| --- | ---: | ---: | ---: | --- |
| SearchQA | 100 | 50 | 300 | 源任务 |
| HotpotQA | 100 | 50 | 300 | 源任务 |
| NQ | 0 | 0 | 75 | SearchQA 冻结迁移 |
| TriviaQA | 0 | 0 | 75 | SearchQA 冻结迁移 |
| MuSiQue | 0 | 0 | 30 | HotpotQA 冻结迁移 |

共1080题，完整有序 ID 位于包 manifest 中，没有独立 split_ids.json。native train/dev/test 映射为 Train/Gate/Sealed。固定包已产生过实验结果，应称固定对比集，不再称从未查看的新盲测集。AIME 不在此包中，本轮不改。

新增 C 侧固定分割数据源，复用现有 Benchmark 准备、Task/私有答案分离及评分协议。源任务必须使用全部既定成员和顺序；counts 仅作一致性断言，不用于抽样。目标数据计划如实为 0/0/N，不复制或伪造 Gate 题。未知角色、源任务缺训练集、迁移目标启用搜索均拒绝。

**Sealed-only 公共入口存在阻断，尚不能承诺 C-only 可运行。** HarnessSmoke.prepare 虽能省略 None，但 kernel/assembly.py 的 _validate_prepared 根据真实 Task 平表，无条件要求存在 Gate 题；evaluate_frozen 的初始化也经过此校验。没有空 TaskSplit 元数据可绕过，增加 splits 字段会被严格 schema 拒绝。用户此前不修改 A/B 的约束继续有效。

完整实现三条迁移需要另行确认一项最小 A 例外：零演进、含 Sealed 的准备结果允许没有 Gate，搜索仍要求真实 Train/Gate；对无 Gate 的显式 Gate 评估或搜索运行应明确拒绝。只放宽该准备/入口兼容性，不改候选选择、评分、权限或用量。若不获准，本轮 C-only 仅交付两个源任务的基线和四方法演进；三个目标仍可完成数据导入/计划及 YAML，但不得宣称正式公共 Runner 迁移已能执行。

```yaml
benchmark:
  name: searchqa
  source: flashrsi_fixed_v1
  scoring: text_em_f1
  counts: {train: 100, gate: 50, sealed: 300}
  seed: 42
  options:
    bundle: /datasets/flashrsi_fixed_v1
    manifest_sha256: 14a81c76d302c66aa786f44da48f01f9b0cba8e1419d631b2526b1959c7735c5
```

导入逐字保留 JSONL 的 prompt、expected 别名字符串、task_id、group 和顺序；不得经过旧 task_from_row 重渲染。校验 manifest、28份管理文件、条数、有序 ID、五字段类型、别名内容及 split 间重复；有冲突即报错，不通过 exclude 删题。已核对该固定包不存在跨 split 重复问题，MuSiQue 同一 Sealed 内共享分解子题不构成删题依据。

数据包的 text_em_f1 映射到对应现有文本评分器；hotpotqa_official_em_f1、musique_official_em_f1 分别映射到现有 HotpotQA、MuSiQue 原生答案评分。保留特殊答案及空答案规范化差异，未知 grading 拒绝，禁止统一替换成通用文本评分。SearchQA 改用此包的文本 EM/F1，不能沿用旧 skillopt Hard 作为这一批主指标。主指标、失败计零和完整分母写入报告。

Windows 首次 checkout 曾转换为 CRLF；已从固定 Git blob 获取 LF 原件，manifest 及28份文件均匹配公开 SHA256。运行导入要求原始字节严格匹配；发现换行转换时给出恢复原件的提示，不悄悄正规化或跳过校验。

Compose 主客户端只读挂载该目录到 /datasets/flashrsi_fixed_v1；不得把数据仓库整体挂载给 Task 或 Worker。prepare 固化本次必要输入及哈希，resume 使用固定副本，不重新下载、不重新选题。resolved config 保存 dataset_id、仓库提交、manifest/split SHA、成员与映射。普通配置解析不联网、不读取题目正文，实际校验和导入在 prepare。plan_experiment 的 data_plan 必须同时路由到本地固定 manifest/文件计划，不能继续无条件读取旧 source.json/sources.json 并让 doctor 检查旧远端缓存。

## 5. C 侧编排与恢复

```mermaid
flowchart LR
  Y[实验 YAML] --> C[C 装配与固定分割导入]
  C --> R[公共 Runner / runtime]
  R --> G[已有 GEPA / ACE 编排]
  R --> O[C OPRO 历史选择编排]
  R --> H[C AHE 终选适配]
  G --> S[公共候选 / 权限 / 快照 / 计量]
  O --> S
  H --> S
  S --> F[最终选中版本]
  F --> E[Sealed / 冻结迁移]
```

当前 A 仅从 library.orchestrators.BUILTINS 加载编排，没有公开 module/name 注入。拟新增 C 的显式 register_flashrsi_entries()，仅追加 flashrsi_opro、flashrsi_ahe 两个独立名称；重复相同映射无副作用，名称冲突拒绝，禁止覆盖 batch/ahe。C 的配置加载及新建/恢复入口在调用公共 Recipe 装配之前完成注册。

这是受控 C 桥接，不是 A 已提供的通用插件 API。承诺入口为 doctor --experiment、experiment prepare/run/evaluate/resume；每条链路包括 components=False 都需验证注册先于编排解析。生成 Recipe 在新进程直接使用公共 load_recipe、doctor --recipe、init --recipe 或 resume_run 时，必须由调用者显式执行 C bootstrap；裸公共入口会拒绝未知编排。README 应说明这一限制，不使用 sitecustomize、修改 Kernel 私有成员或覆盖加载函数来隐式绕过。若要求生成 Recipe 无 bootstrap 独立运行，需要另行确认 A 的公开扩展，不属于本方案。

C OPRO 仅实现流程策略，使用 A runtime 的 start/call/evaluate/retain_update/record/promote/finish_selected 等现有能力。复用已有批候选的独立调用身份、版本与权限校验；每个有效候选完整评分 Train，报告 complete 且 conditions 与初始 Train 完全可比，包括成员、重复次数、指标协议及方向；历史绑定每个 evaluation_id。该可比性由 C 显式检查，不能只依赖不带 Gate decision 的 retain_update。未使用 Gate 不伪造 Gate 通过记录。按已评分完整历史生成下一轮提案，先生成同轮候选再评分；空输出、重复文本、不合法输出均记录真实终态，不重试补足数量。最终交付初始或已保留且 Train 最优的版本。

C AHE 复用 A 的现有 _step（算法步骤 helper）和规范化，不复制执行、快照或评估内核；仅在正常结束时增加历史中的独立 Gate 选优阶段。_step 不是冻结公共 API，此内部算法依赖和实际源码摘要必须进入身份；版本变化拒绝恢复，并触发适配回归。若后续无法维持此边界，应停止而不是私自改 A 或复制其内核。不得先调用原 AHE.run 写完结束记录，再补改选中版本。

根版本和所有合法 retained 版本进入 AHE 终选，内容相同快照只评一次；稳定顺序为初始、保留顺序。最终 Gate 逐题信息不传回 Worker。OPRO/AHE 的 normalize_config/prepare 返回实现摘要、配置、评估额度及必要逐题分数要求，沿用公共身份和额度校验。

所有阶段使用稳定 call/evaluation/state key；保存 OPRO 历史、轮次父本、去重决定以及 AHE 保留列表和终选证据。恢复复用已提交调用和已完成评测，不重复其请求；未确认的远端调用沿用现有不确定执行及用量保护，不能承诺物理执行恰好一次。C 入口及所复用 A 算法源码摘要变化时拒绝原身份恢复。旧 Recipe 名称及旧批次恢复语义保持原样，不能把历史 ahe/batch 静默解释成新策略。

## 6. Worker 与可编辑资源

GEPA/OPRO 使用直接文本 Worker，仅提供算法 Worker 系统指令和用户提案输入，复用现有流式传输、模型网关和计量；不再经过 MiniAgent 默认 system、Skill 或强制末轮处理。GEPA 继续原有筛选/种群算法，OPRO 不额外调用模型做 Diagnose。

Worker 角色也显式写入 YAML：agent.worker.type 为 llm 或 agent；agent 时 name:miniagent，并以 resources 指定冻结的内置 Worker 资源档。由 C 装配分别绑定文本客户端或隔离 Agent 客户端；不能只根据 Target 的 backend 推断 Worker 类型。新方法 YAML 显式填写这些字段；旧配置缺省仍采用原行为，不改变 component_rca。C 当前“所有资源演进 Worker 必须 max_turns=1”的检查应改为按 Worker 类型校验，直接 LLM 不创建工具循环，Agent 使用显式10轮。算法自身的角色要求和 YAML 不一致时在 prepare 前报错。

ACE/AHE 使用冻结的 MiniAgent Worker 资源，ask 不自行编辑 Target，edit 只操作当前候选 checkout；10轮预算实际传入。历史 Worker 初始目录缺失，不能宣称字节级重建；拟采用已固定版本的项目内置 MiniAgent Worker 资源，并完整记录其哈希。不得拿最终 exports 或演进后的 Target 当 Worker 初始资源。

如保留 MiniAgent 的 shell/Skill，Worker 必须通过已有 Broker 隔离。公共 Broker 请求已支持通用 argv/files/result_paths；C 新增固定 Worker 容器入口，payload 区分 ask/edit，保留现有预算许可字段，结果以 checkout 与元数据导出。容器只含 Train 证据、授权资源、固定 Worker runtime 和模型网关，不包含 Gate/Sealed、源数据包、其他报告、真实 Key、宿主挂载或 Docker socket。复用现有 C Broker 网关、用量结算、取消和回收，不修改 A/B 协议。该 Worker 容器入口尚未实现，必须先离线 Docker 验证；失败时不回退到客户端 process shell。

AHE 默认范围与 Target 当前五类组件声明等价，仍由 YAML 选择并可收窄：

```yaml
evolution:
  strategy: ahe
  editable_components: [prompt, skill, tool, code, config]
  observable_components: []
  edit_budget: null
  modules:
    instructions: [prompts/**, skills/**]
    tool_use: [tools/**, tool_descriptions/**]
    agent_loop: [runtime/**]
    middleware: [middleware/**]
    sub_agents: [sub_agents/**]
    resource_selection: [agent.yaml]
  agent: {backend: miniagent, max_turns: 10}
```

components 声明归属、editable_components 选择类别、modules 决定最终路径，不从已存在文件反推权限。C staging、编辑工具、NativeAgentClient 和 mutator 传递同一可信 scope；增删改均逐项经公共 CandidateWorkspace、SurfaceGuard 检查，整个候选提交前检查实际 diff、manifest 和用量。拒绝越界、穿越、链接、超出公共文件大小限制、伪造或漏报路径；不先写一部分再报错。

components.yaml、模型连接、预算、评分和计量控制仍在可信侧。agent.yaml 维持五类资源选择白名单；这是 C 保留的额外校验，官方没有同样严格的未知字段白名单，但已公开主表实际修改在此范围内。该约束须在说明中保留，不能声称官方全部未知配置扩展均可使用。GEPA/ACE/OPRO 仍只开放 Target 声明的 instruction_file。

## 7. YAML、基线和冻结迁移

保留 experiments/<benchmark>/methods/<method>.yaml 和 transfer/<method>/ 三条路线，不新增全组合调试配置。主线的五个 Benchmark 切换到固定包；旧小批量结果沿用冻结配置，不能覆盖或据新协议重命名成绩。

执行预算按真实条件分组复用。SearchQA 的 ACE/OPRO/AHE 可共享16384/300基线，GEPA 需要32768/600基线；HotpotQA 四方法共享32768/600基线。只为实际不同执行条件增加必要的 baseline-32k.yaml，不按方法重复生成同条件基线。NQ/TriviaQA 如需两种源预算的严格配对，同样只保留两种预算条件，不能把16k基线用于32k迁移。报告明确基线身份，不能只因资源初始相同就声称完全配对。

报告自动配对也按实际条件分组：Target 实际配置/模型身份、完整初始资源哈希、Sealed 成员和评分身份共同决定条件键，不再只按“批次+benchmark”要求唯一基线。否则16k/32k两份基线会被现有 experiment_catalog 判为不唯一。一个条件键内若仍有多个来源不明的基线则拒绝自动配对，不按文件名猜测。

保持 SearchQA→NQ/TriviaQA、HotpotQA→MuSiQue；正式运行取决于第4节的 A 兼容性例外是否获准。目标只有 Sealed，禁止目标训练、Gate、Worker 或用其成绩选源版本；获准后只走 experiment evaluate / evaluate_frozen，C 明确拒绝误用搜索 run。迁移全部实际变化资源，新增及删除也需保留；不只迁 Prompt。目标按源执行条件匹配对应初始基线。公开资料未完整提供历史迁移 test 配置，此处是本项目的明确配对选择，不声称已经确认所有官方迁移运行条件。

全部命令和扩展用法集中更新 README.md，详细验证/复现续 local_runs/C_开发与验证记录.md，不再新增重复使用说明。报告自动生成，分别列训练、选择、最终评测成本及失败/未知用量；保留实际修改页和现有目录结构。本轮不启动付费实验、不提交或推送。

## 8. 失败与兼容

模型过滤、空输出、重复文本、非法 manifest、权限拒绝、超时、用量缺失、预算终止分别保留状态；失败题计零且保留分母。已知合法但退步的 AHE 修改可继续保留，不以“必须提升”验收。模型响应不完整不能当作有效候选；清理状态未知保留现场，禁止替代执行。

只有正常算法终止且必要选择阶段完整时，报告才标为完成并允许最终 Sealed/迁移；AHE 终选中断不能回退到最后版本冒充已选优。预算/取消保留可恢复事实，但不补造完整终选。改代码、模型、许可、数据或预算均使用新目录，旧批次不切换新规则。

主方案不修改 kernel、frozen、substrate、公共 orchestration、library 的 A/B 文件与总体规划。第4节的 Sealed-only 准备例外为单独待确认项，未获准前不得实施；也不能伪造 Gate 代替该确认。已有 JiuwenSwarm 工作区修改保持，不覆盖或提交；确需同一 C 文件时按当前实际内容作最小合并并回归两个 Harness。

## 9. 验收与实施顺序

以下均为待执行验收，不是本轮已通过测试。

| 顺序 | 可观察验收 | 证据 |
| --- | --- | --- |
| 1 数据/配置 | 28份管理文件及 manifest 校验；1080成员、顺序、prompt/aliases一致；5个Benchmark的3种grading正确映射；与固定版本原生评分器对照空输出、Unicode/标点、多个别名、HotpotQA yes/no/noanswer；错误哈希/数量/未知grading拒绝 | prepare/offline集成、固定数据报告；零模型调用；未获A例外时只验迁移数据计划 |
| 2 编排装配 | 全部8份方法配置解析；独立进程 Experiment doctor/prepare/run/resume 可注册；映射冲突拒绝；裸Recipe限制可复现；身份变化拒绝恢复 | 公共入口+本地HTTP替身，无A/B差异 |
| 3 算法 | GEPA单次提案；ACE100题完整epoch/batch1/周期100；OPRO5×4、父本随Train最佳推进、重复不补采样、无Gate择优；AHE终选中间版本 | 受控算子/模型、独立评分与调用计数 |
| 4 Worker/资源 | Broker隔离ask/edit，真实文件增删进入公共快照并执行；无法读取Gate/Sealed/宿主报告/Key；10轮及预算透传；forced-final及配置的重试不被错误限流 | 正式Linux/Docker+本地模型替身，容器回收和用量完整 |
| 5 迁移/报告 | 新增middleware/运行时代码随选中版本冻结；只有选中版本执行Sealed；16k/32k两条基线分别自动配对；失败不减分母；费用分阶段 | 配对核验、报告及恢复无重复调用；正式Sealed-only迁移须获准A例外后验收 |
| 6 回归 | 旧component_rca、原batch/ahe Recipe和已有报告仍可读；MiniAgent/JiuwenSwarm当前改动互不破坏 | 相关现有回归，不运行格式化或静态检查 |

完成离线验收后，另行确认小规模真实冒烟范围；仅为验证连通性、资源修改、评分和账目，不以提升作为通过条件。固定比较集本身不抽成新训练/最终对照冒充完整实验，冒烟使用独立目录并明确用途。全部离线证据和真实证据分开记录。

## 10. 主要取舍与待确认

1. 采用 C 显式编排注册和限定 Experiment 主入口，代价是新方法生成 Recipe 的裸公共入口需要 bootstrap；若不能接受，应另行确认 A 的最小公开扩展。本方案不暗中扩大 A/B 修改范围。
2. AHE 使用 A 的算法步骤 helper 并冻结源码身份；这保留现有算法实现，但属于内部算法依赖，后续升级需回归。
3. Worker 初始资源未完整公开；采用可追溯的内置 MiniAgent 资源，不能宣称历史字节级一致。agent.yaml 保留 C 白名单，也是明确边界。
4. 多种输出预算必须对应不同基线；不以减少配置文件为由混用基线。
5. 正式 Sealed-only 初始化与 A 当前“必须有 Gate 题”的公共契约冲突。需要选择：允许明确限定的最小 A 兼容性修正，或本轮严格 C-only、迁移暂只准备配置与数据。不能承诺不存在的空分割支持。

用户已选择允许第4节限定的最小 A 兼容性修正并实施完整方案；其他 A/B 扩展仍不在授权范围内。

## 11. 评审与交接

2026-11-17：用户要求更新 FlashRSI、使用指定固定数据并修正主表相关条件；先答复“同意，先完成这套 C 侧适配设计”，成稿后答复“允许该最小 A 兼容修正，实施完整方案”。后者确认完整实施及仅针对零演进 Sealed-only 的 A 例外，未授权其他 A/B 改动。

设计检视：代码追踪发现 Sealed-only 公共准备阻断，已撤回“C传None即可”的初稿结论；补齐双基线条件配对、固定源预检路由、OPRO完整性和forced-final额度。此为设计修订依据，不是生产代码已修复或回归通过。

实施交接：本文件、固定参考提交及数据 manifest 为依据；开发后维护 C 的 S_15 相关约定和关联 F，A 的 S_11/S_21 不被解释为已新增通用插件协议。若 Sealed-only 最小例外获准，再维护实际受影响的 A 准备/评估 spec 和对应回归，否则保留迁移阻断。先数据与配置，再 Worker/资源和 C 编排，完成验收后更新 README 及已有开发记录。所有实施、测试结果和遗留写入 F，不回填本设计为已实现事实。
