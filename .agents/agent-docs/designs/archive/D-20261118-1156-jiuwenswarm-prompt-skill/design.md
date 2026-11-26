---
id: D-20261118-1156-jiuwenswarm-prompt-skill
title: Jiuwen原生资源的YAML范围配置与演进
slug: jiuwenswarm-prompt-skill
type: D
status: superseded
stage: archive
approved-date: '2026-11-18'
author: longyongliu
author_email: longyongliu@huawei.com
reviewers:
- 用户
created: '2026-11-18'
updated: '2026-11-23'
domain: harness
modules:
- src/corsi/agents/jiuwenswarm
- src/corsi/run
tags:
- jiuwenswarm
- skill
- benchmark
- multi-resource
scope: C侧按YAML声明prompt、skill与资源选择范围，复用现有演进和迁移；不改变A/B内核
related:
- D-20261110-1623-corsi-multi-resource-evolution
- D-20261117-1055-corsi-jiuwenswarm-benchmarks
- D-20261117-2059-corsi-jiuwenswarm-text-profile
- D-20261106-1015-corsi-agent-integration
files:
- src/corsi/agents/registry.py
- src/corsi/agents/jiuwenswarm/__init__.py
- src/corsi/run/evolution.py
archived-date: '2026-11-23'
superseded-by: D-20261106-1015-corsi-agent-integration
---

# Jiuwen系统指令与原生Skill双资源演进

> 2026-11-23 维护位置调整。整理前阶段为 active，状态为 in-development。归档保留原方案和当时的评审依据。

- 系统指令、原生 Skill 资源与身份。[后端专有能力](../../active/D-20261106-1015-corsi-agent-integration/design.md#后端专有能力)

> 2026-11-18范围修订：§2–7保留首轮固定双资源方案依据；其中独立Skill配置、固定strict_output、仅两个已有文件及agent.yaml不可编辑等限制由§9替代。当前实施和验收应使用§9，首轮历史测试仍归对应F记录。

## 1. 设计定位与阅读说明

这是原Benchmark接入之后的新能力决定，承接既有多资源快照、权限、选择和迁移机制；保留旧qa_text_v1及其真实基线的原适用范围。它局部扩展D-20261117-1055的prompt-only范围，不整体替代旧设计，也不调整总体规划或figures。本文是待确认方案，实际开发与测试证据归F/C记录。

用户已同意“先真实指令闭环、再提示词加一个Skill”的阶段计划，并于2026-11-18明确确认本方案进入C侧实现和离线验证。第一阶段真实小实验预算不自动授权本阶段付费调用。

## 2. 背景、目标与范围

### 2.1 已核实的当前行为

基线为4e2ab72。registry中Jiuwen的evolution_paths只有prompts/system.md，text资源默认agent.yaml的tools/skills均为空。底层JiuwenSwarmAdapter的load_agent_resources能验证Skill frontmatter、复制选中目录并将skills传入原生Runtime，且要求read_file；正式Task入口却以空工具许可再次校验并构建Adapter。qa_text_v1及其最终提示守卫也要求无工具/Skill。因此仅改components声明或切换native不足以完成正式入口多资源接入。

已有skills/strict_output/SKILL.md是实际随种子发布的原生Skill，包含任务答案格式约束。候选自定义工具Python实现没有正式加载通路；本方案不宣称支持工具代码或SDK源码演进。

### 2.2 目标行为

同一Experiment入口选择独立的Skill资源profile后，Target实际使用系统指令和选中的strict_output Skill。Worker可按声明修改这两个已有文件；关闭演进的对照使用完全相同的初始资源、工具能力、模型、数据和预算。冻结迁移将选中版本的prompt/skill原始字节及来源摘要带入目标，只重新评测目标Test。

### 2.3 范围

首批支持component双资源与prompt-only消融；AHE仅在其现有文件编辑及权限负向验证完成后开放。GEPA/ACE/OPRO继续保持既有instruction对象契约，不因Harness支持多资源自动扩展算法。资源为已有prompts/system.md和skills/strict_output/SKILL.md，暂不支持增删/重命名文件、切换Skill集合、修改运行代码、工具实现、模型、预算、计量或评分器。

## 3. 约束、假设与待决问题

- 复用Runner、Broker、快照、Scope、计量、过滤、候选选择、独立评分、冻结迁移和报告。A/B源码不改，不新增执行/演进循环。
- 保持既有独立环境、pyproject/uv.lock和源码pin；不修改上游SDK。新profile使用新镜像、新run，旧运行按旧身份恢复。
- Worker只收到Train及允许读取的资源，Validation/Test问题、答案、反馈、私有评分文件均不进入Worker上下文或编辑工作区。
- 原生Skill通过Runtime实际读取是验收门槛。开发前须核对固定SDK工具注册、文件根目录及调用参数的真实接口；不能以资源存在、配置列名或拼接Skill正文代替原生消费证据。
- 已确认选择：采用独立qa_skill_v1可信profile；首批固定strict_output并只开放两个已有文件；先component、再AHE；真实调用另确认范围。

## 4. 总体方案与取舍

新增独立Harness配置/资源profile，qa_text_v1保持原封闭能力。可信代码固定Skill选择、read_file许可及加载根；候选只能改变两份声明文件的内容。新可信profile保留原生安全与敏感记忆约束，输出策略改为描述实际只读Skill能力；完整公开输入、指令与Skill摘要在实际SDK/网关边界核对并冻结。

```mermaid
flowchart LR
  E[Experiment配置] --> C[C侧资源与权限校验]
  C --> S[既有快照及选中版本]
  S --> T[隔离Task与可信profile]
  T --> R[原生Runtime读取Skill]
  R --> G[既有网关计量与独立评分]
```

选择独立profile的代价是新增一组基线与身份验证；它能避免扩大旧文本基线能力。直接放开所有tools/agent.yaml、修改上游Runtime、直接拼接Skill正文均不采用：前两者扩大权限或产生第二事实源，后者不能证明原生Skill链路。若原生注册接口无法在C侧实现受控读取，先阻断该profile并反馈，不静默切换路线。

## 5. 详细设计

### 5.1 资源、权限与职责

拟新增的资源profile以现有Jiuwen seed为基底，由可信准备过程选择strict_output及read_file。agent.yaml、config/**、components.yaml仍不可由Worker改写；Skill frontmatter的name必须保持strict_output，元数据需通过原生解析。公开Skill描述可作为Worker任务说明，但不提供受保护配置全文。

profile与资源权限联动验证：旧text只能编辑系统指令，新Skill profile上限为两个文件；单资源消融将Skill设为Readonly，联合组将其设为Editable。未匹配和NoAccess内容不提供给Worker；旧text不能声明编辑未启用的Skill。复用已有组件声明及modules映射，不另建权限系统。

### 5.2 正式Task通路

C容器载荷仅接受可信配置生成的已知profile；从profile确定允许工具和资源，不让候选agent.yaml自行扩大工具集合。Task仍零宿主挂载、无Docker socket、无真实API Key，仅通过固定模型网关；私有数据仅留评分侧。原生read_file限定在本次公开Skill资源根，路径规范化后拒绝绝对越界、../、链接和其他资源读取；不开放write_file、list_files、Shell或网络工具。

受控路径策略优先使用固定SDK已有的工具权限/文件根能力；其真实接入点在开发前核实。若必须加C包装，只对现有工具执行做参数准入，不实现第二个工具运行时；无法落实时保持profile关闭。

### 5.3 身份、提示与报告

新增qa_skill_v1身份绑定可信Rail/守卫、受控工具策略和资源profile版本。准备阶段冻结身份，执行前比较；公开输入完整且仅一次，自定义指令完整且仅一次，保留安全约束，实际工具集合必须等于许可集合。日志记录摘要、资源路径及合法读取事实，不输出根.env或私有题面。

component继续输出既有候选变更，由原过滤、Gate和选择处理。迁移显式选prompt/skill，核对固定Harness、Task预算、选中快照和两个文件摘要；目标零Worker、零候选，失败或清理不明时停止后续派发。报告区分资源能力基线、演进效果、失败计分与未知费用。

## 6. 验证与验收

| 场景 | 必须观察到的结果 |
| --- | --- |
| 旧profile回归 | qa_text_v1继续无工具/Skill，旧声明越权拒绝；旧报告只读仍可解释 |
| 新入口离线准备 | YAML、公开CLI、安装wheel及正式Task使用同一profile/资源身份；准备零模型调用 |
| Skill消费正证据 | 实际原生Skill读取记录及模型请求含受控canary；修改Skill后请求行为相应改变，禁用/未读对照不含canary |
| 读取负向 | 绝对越界、../、链接、私有题库、配置、env与其他文件拒绝；未授予的工具不出现在SDK/HTTP schema中 |
| Worker边界 | Train哨兵存在，Validation/Test题目/答案/逐题反馈及历史哨兵均缺失；编辑其他文件整批拒绝 |
| 双资源候选 | 两文件实际Diff、候选ID、过滤/Gate终态和最终选择可追溯；非法变更不靠删除断言放行 |
| 冻结迁移 | 迁入两份已选中字节，目标重新评分、零Worker；只读文件/执行位不漂移 |
| 生命周期 | 成功/失败/超时/取消/晚账单均按既有契约计量，Task/Gateway/网络确认删除，resume零新增 |
| 配对实验 | 新能力下相同初始资源的零演进、prompt-only、prompt+Skill三组；数据、工具、模型、预算一致，收益不作通过前提 |

先完成离线与本地HTTP原生Task证据，再申请小规模真实实验范围；不直接跑六基准乘全部算法。费用未知时如实记录Token及软预算边界。

## 7. 兼容、实施与交接

实施顺序：C资源profile及能力准入 → 原生Skill读取与可信提示身份 → component双资源/消融 → 冻结迁移 → AHE边界。每步失败先关闭新入口；不改旧run、旧镜像、迁移白名单摘要或公共内核来绕过失败。日常说明续写README，详细复现写本地C记录，实际实施归独立F记录。

## 8. 评审记录

2026-11-18：用户明确回复“确认方案，进入C侧实现和离线验证”，批准具体资源/profile/验收范围，不包含新付费实验。设计批准不代表实现或测试通过。

## 9. 2026-11-18：按用户要求统一YAML范围

用户要求参照miniagent在YAML声明范围并清理新增冗余配置；进一步明确本轮“先统一YAML，开放已有加载能力”，tool/code原生扩展加载不在本轮范围。本节为已确认的目标修订，不把首轮固定文件上限作为原生后端限制。

### 9.1 配置与职责

沿用_base/jiuwenswarm.yaml、components-jiuwenswarm.yaml、六Benchmark及三条transfer入口；移除components-jiuwenswarm-skill.yaml、jiuwenswarm-skill.yaml、jiuwenswarm-skill-prompt.yaml及新增skill/三个入口。算法参数仍使用公共methods。资源profile统一命名resources，Target沿用qa_skill_v1；旧text/qa_text_v1冻结语义保留，旧镜像/历史run不改。

组件声明支持原有精确文件与目录/**规则，范围由editable_components、readonly_components与modules编译，组件名称和分组不绑定某个Skill。已有实际消费能力为prompts/**、skills/**及agent.yaml；未接入的tools/runtime等路径在准备前明确拒绝，不静默忽略。agent.yaml仅允许mode、tools、skills及可选prompts.system资源选择，不允许模型、凭据、预算、计量或评分设置。prompts.system只能选择prompts/下文件；未设置时沿用system.md。

默认seed仍是中性原始资源，示例modules可以引用已有strict_output，但这不是可信代码的文件白名单。component配置使用明确文件，AHE可以按目录授权并依原Scope支持增删。GEPA/ACE/OPRO仍仅编辑一个instruction对象；只读和配置范围不能借切换算法扩大。

### 9.2 实际加载与冻结

Task按agent.yaml选择系统指令和零个/多个原生Skill，使用现有Runtime与read_file。可信manifest冻结本次实际复制的Skill文件集合及原始字节SHA，公布可读绝对路径；只允许集合内文件，拒绝其他路径、穿越、链接和后置篡改。工具集合从实际选择冻结，禁用Skill时可保持无工具调用。Worker不继承Target工具许可。

C过滤器按通用Scope检查可见资源语法、Skill名称与目录对应、非空元数据和正文、受限agent资源选择；去掉“必须修改两个现有固定文件”的额外上限，AHE保留原manifest校验。config/config.yaml、components.yaml、守卫、模型和评分仍受保护。迁移显式选择实际组件，默认模板携带prompt/skill/config，目标只评分Test、零Worker；全部字节和来源仍走现有核验。

### 9.3 验收与兼容

- 同一Harness YAML配置联合组、指令消融及Skill只读，无专用重复入口；精确文件、目录规则、重叠/越界与NoAccess均按原Scope。
- 改名Skill、多个Skill及切换agent资源选择后，实际SDK请求和原生读取使用新资源；禁用全部Skill无工具请求；不能只断言配置或拷贝文件。
- 正式Broker/Task核验不同Skill名和所选系统指令；越界仍零额外请求，计量、零挂载及清理契约不变。
- component/AHE经真实隔离Task/Worker完成三类资源修改与候选选择，Train以外私有canary不可见；冻结迁移与resume保持原来源及零新增约束。
- 旧text回归与所有公共方法准备身份重验；新默认resources条件不得复用旧无工具基线。仅离线/本地HTTP验证，不新增付费实验。
