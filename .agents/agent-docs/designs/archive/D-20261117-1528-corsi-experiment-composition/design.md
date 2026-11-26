---
id: D-20261117-1528-corsi-experiment-composition
title: 实验方法与数据配置分离
type: D
slug: corsi-experiment-composition
status: superseded
stage: archive
approved-date: '2026-11-17'
author: longyongliu
author_email: longyongliu@huawei.com
reviewers:
- /root/local_alignment
- /root/algorithm_plan
- /root/worker_resource_design
created: '2026-11-17'
updated: '2026-11-23'
domain: harness
modules:
- src/corsi/run
- experiments
tags:
- corsi
- yaml
- experiment
- configuration
scope: C 侧实验配置组合、公开入口清理与离线验证；不改变 A/B、算法选择语义或既有运行档案
related:
- D-20261117-1140-corsi-flashrsi-miniagent-alignment
- D-20261117-1055-corsi-jiuwenswarm-benchmarks
- D-20261105-1541-recipe-assembly
- D-20261105-1420-kernel-runtime
files: []
archived-date: '2026-11-23'
---

# 实验方法与数据配置分离

> 2026-11-23 维护位置调整。整理前阶段为 active，状态为 in-development。归档保留原方案和当时的评审依据。

- 方法、数据、Harness 分离以及冻结迁移。[从方法和数据组合到冻结 Recipe](../../active/D-20261105-1541-recipe-assembly/design.md#从方法和数据组合到冻结-recipe)
- 冻结兼容与恢复。[中断恢复与记录迁移](../../active/D-20261105-1420-kernel-runtime/design.md#中断恢复与记录迁移)

## 1. 目标与当前事实

用户已确认组织方向：每种方法维护一份参数，固定分割和小批量抽样只管理数据，MiniAgent／JiuwenSwarm 的入口组合选择数据、方法和运行条件。设计成稿并复查后，用户答复“确认，但是需要确认methods是对齐了FlashRSI的配置的”，批准实施并要求保留已核对的FlashRSI MiniAgent方法条件。

当前 experiments 有86份 YAML：既有六项8题参考、旧抽样配置、新固定分割、每方法的迁移文件，以及三份 baseline-32k。实际加载器 scenarios/experiment.py::_read 只支持一个 extends，每读完一层立即 normalize evolution 并生成算子绑定。因此，不完整的方法片段不能直接作为现有 extends 父本。仅移动目录无法达到参数独立复用。

当前主要契约见 S_11 §3.7、S_12 §3.8–3.10、S_15 §10。FlashRSI MiniAgent 方法参数及 C 编排已实现于上一设计；本设计只调整参数来源和公开入口，不改其算法。JiuwenSwarm 当前具有独立 Worker、权限和编排，不能通过整理文件静默替换。

目标行为：每个 Benchmark 只有一个常用入口；切换 fixed／sampled 只换数据引用；切换方法只换方法引用；baseline 与 evolution 使用相同 Task 条件和初始资源。YAML 仍通过现有一条命令生成正式实验及报告。

## 2. 范围与取舍

包含 C 配置编译、默认路径、Compose 命令、测试和 README 的配套整理。复用原 Runner、Recipe、候选、快照、权限、计量、评分与选择机制。不修改 A/B、根 .env、依赖锁、figures 或历史运行，不运行付费实验、格式化、静态检查、提交或推送。

本方案增加简短的组合入口，编译为当前完整 Experiment。保留现有 schema_version:1 加载路径，新增 schema_version:2 表示组合入口；不能将旧冻结配置重新套入新默认值。

已评估的其他做法：

| 做法 | 取舍 |
| --- | --- |
| fixed／sampled 各维护一套方法文件 | 用户已指出重复；不采用 |
| 仅重排现有目录，继续复制覆盖块 | 无法集中维护方法与数据规模；不采用 |
| 扩展 extends 为任意多父本 | 顺序合并仍会混合 benchmark/options，难以表达 baseline 与迁移；本次不增加此通用能力 |
| 所有方法统一32k预算，只保留一份实际基线结果 | 改变已对齐的官方方法条件；不采用 |

## 3. 目录与入口

```text
experiments/
  _base/
    miniagent.yaml
    jiuwenswarm.yaml
    components-miniagent.yaml
    components-jiuwenswarm.yaml
  methods/
    component.yaml
    gepa.yaml
    ace.yaml
    opro.yaml
    ahe.yaml
  datasets/
    fixed/{searchqa,hotpotqa,nq,triviaqa,musique}.yaml
    sampled/{aime,searchqa,hotpotqa,nq,triviaqa,musique}.yaml
  miniagent/
    {aime,searchqa,hotpotqa,nq,triviaqa,musique}.yaml
    transfer/{searchqa-to-nq,searchqa-to-triviaqa,hotpotqa-to-musique}.yaml
  jiuwenswarm/
    {aime,searchqa,hotpotqa,nq,triviaqa,musique}.yaml
    transfer/{searchqa-to-nq,searchqa-to-triviaqa,hotpotqa-to-musique}.yaml
```

固定/抽样的数据定义共11份，方法5份，常用实验入口每Harness为6份加3条迁移路线。components 文件是资源声明。此结构共38份 YAML，替代当前86份；若实现需要新增辅助片段，需在开发归档说明真实原因，不能重新展开数据×方法的笛卡尔积。

目标入口骨架（尚未实现）：

```yaml
schema_version: 2
name: miniagent-searchqa
harness: ../_base/miniagent.yaml
dataset: ../datasets/fixed/searchqa.yaml
method: ../methods/gepa.yaml
mode: evolution
```

对同一方法跑基线，将 mode 改为 baseline，使用新的输出目录；恢复原运行不能改变该字段。小批量时将 dataset 改为 ../datasets/sampled/searchqa.yaml。入口可以被批次工具复制并更改选择字段，但实验执行仍走公共 CLI。

源任务默认提供 evolution；三个固定迁移目标默认 baseline；AIME使用sampled与组件演进。JiuwenSwarm默认保留现有sampled协议。不存在fixed AIME时提前报错，不生成占位包。entry名称不作为运行身份的唯一依据。

## 4. 配置归属与严格组合

### 4.1 三类引用文件

**数据文件**只包含完整 benchmark 块，沿用当前字段：name、source、scoring、counts、seed、options和必要去重策略。固定 counts 是成员断言；抽样 counts／seed 是选择参数。不得包含 Worker、算法、工具权限或模型连接。

**方法文件**仅接受id、evolution、training：evolution只含strategy／search及算法使用的edit_budget／max_evidence_chars，training为组件的num_epochs／batch_size或四方法的null。按用户后续明确指令，两个Harness共用MiniAgent已对齐的公共算法参数，不保留harnesses变体或该加载语法。没有固定/抽样分支，不包含数据、凭据、可编辑路径、Worker角色或Task预算；component是项目自有参照，不标成FlashRSI官方算法。

方法文件中声明harnesses（包括空映射）均明确拒绝。缺少Harness自身的方法接线时仍拒绝，不能猜测一个Worker或权限范围。

例如同一份ace.yaml为两个Harness提供共同算法参数：

```yaml
id: ace
training: null
evolution:
  strategy: ace
  search:
    mode: offline
    num_epochs: 1
    batch_size: 1
    eval_steps: 100
    playbook_token_budget: 8000
```

这是字段结构骨架；正式文件须保留当前有效完整参数，而非用此缩写覆盖已对齐的其他显式值。

**Harness文件**保存现有完整运行默认值、固定资源声明与模型环境引用，以及按方法和Benchmark需要的具体适配。拟使用三个明确部分：

- config：当前schema 1的非数据默认配置，不含name；包括合法的零搜索基线算子和资源声明。
- methods：以方法id索引的适配覆盖，只保存Worker、资源范围、目标执行及必要接线。
- benchmarks：以Benchmark名称索引的Task／Worker预算及评估预算覆盖。

Harness文件只接受上述config、methods、benchmarks及下述data_protocols。methods补丁允许既有Worker、evolution中的资源范围／目标描述、loop阶段设置及evaluation适配；不允许重复定义strategy、search、training、edit_budget或max_evidence_chars。benchmarks补丁只允许Task／Worker和评估预算，不允许改变方法、数据或Surface。两者均不引入算子执行器或新的搜索循环；同文件用YAML锚点复用相同预算块，不增加跨文件隐式查找。

config的零搜索骨架也不手工声明search、edit_budget或max_evidence_chars等算法数值；采用原规范化默认并且不执行搜索，避免与公共方法形成第二参数来源。其静态资源策略及零搜索算子继续保留。重复的Prompt范围和Worker描述可用同文件整块alias复用，不引入不受当前严格加载器支持的merge key。

预算合并的局部骨架如下。SearchQA使用config中的16k默认值，GEPA在methods覆盖为32k；不再对所有SearchQA方法追加一个16k覆盖。HotpotQA和MuSiQue统一应用高预算：

```yaml
config:
  agent:
    target: {max_tokens: 16384, timeout: 300}
  evaluation: {execution_timeout: 420}
methods:
  gepa:
    agent:
      target: {max_tokens: 32768, timeout: 600}
      worker: {max_tokens: 65536, timeout: 900}
    evaluation: {execution_timeout: 720}
  ace:
    agent:
      worker: {max_tokens: 32768, timeout: 600}
benchmarks:
  hotpotqa: &high_budget
    agent:
      target: {max_tokens: 32768, timeout: 600}
      worker: {max_tokens: 65536, timeout: 900}
    evaluation: {execution_timeout: 720}
  musique: *high_budget
```

角色、模型引用及权限等字段在正式文件补全；此骨架仅说明优先级，不是独立可执行配置。

JiuwenSwarm既有SearchQA抽样采用Hard，MiniAgent新入口采用EM。为保留现有Jiuwen协议，在Harness增加明确的data_protocols覆盖：仅允许按source与benchmark声明scoring，不允许更改题目、成员或答案。skillopt2000/SearchQA的Jiuwen条目显式保留Hard；固定包必须使用其规范评分，不能沿用该覆盖。报告必须呈现实际评分，不能将两种协议配对或宣称只比较Harness。

### 4.2 组合入口字段

schema 2只接受schema_version、name、harness、dataset、method、mode、overrides，以及transfer模式的transfer_from／transfer_resources。引用均为非空文件路径，相对路径以声明它的文件目录解析。缺文件、未知字段、重复键、非法类型、超大文件、凭据字面量和循环引用在创建输出或访问模型前拒绝。片段不能再引用片段或包含extends，避免新增第二套继承图。

overrides用于明确的本次实验调整，只允许agent.target／agent.worker的既有选项、loop.budget、evaluation、training、evolution.search及benchmark.counts／seed。禁止覆盖backend、方法id／strategy、数据name／source／options、资源声明和transfer_from；这些分别通过引用或专用字段选择。自定义资源范围修改Harness中的适配声明，仍受公共Surface与Guard约束。固定counts改动交由原固定包断言拒绝，不允许借此重抽成员。

完整顺序为：读取各文件并解析各自路径→config→公共方法参数→Harness.methods[id]→Harness.benchmarks[name]→完整数据benchmark→适用的data_protocols评分覆盖→受限overrides→mode转换→完整配置的一次规范化／校验。数据benchmark整块替换，禁止与Harness或旧配置的benchmark深合并，消除bundle／manifest_sha256泄漏。来源文件及字节SHA全部进入sources。引用文件内components_file、环境和价格文件路径仍归声明文件目录，不能归入口目录。

### 4.3 当前接口的复用方式

新增内部 composition 模块，读取严格YAML并完成字段归属、覆盖、mode转换和路径解析。复用重复键拒绝、大小限制、无凭据规则及当前配置校验；完整组装后才normalize方法和生成算子绑定，不将不完整片段传入现有_read。

load_experiment(path)识别schema 2后调用组合器，返回{schema_version:2, config, sha256, sources, composition}。config是完整schema 1，可直接交给原plan_experiment及Recipe装配；composition对schema 2是必需字段，含mode、method_id、harness_backend及三个引用的来源角色映射。三个引用均能在sources中找到路径与字节SHA。旧schema 1／extends返回结构和行为保持原样，不要求composition。agent plan、doctor --experiment和所有experiment入口共用此装配。

新组合器的实现位置与签名属于内部接口，拟为scenarios/experiment_composition.py::compose_experiment(path)。完整配置校验从load_experiment抽取复用时，不改变其对schema 1的接受范围或默认行为；实施以对旧配置和冻结身份的回归为准。

## 5. 模式、预算与迁移

### 5.1 baseline与evolution

evolution使用所选方法的Worker、资源范围、训练参数和原编排。实际Train规模参与attempt／评估额度推导；固定与抽样改变规模时重新计算，不沿用100题派生的attempt。没有Train/Gate的固定目标明确拒绝演进。

baseline先解析所选方法的Task、初始资源及evaluation参数，再从Harness的合法零搜索基线骨架生成配置：loop.max_attempts=0、training=null，使用非搜索算子，不装配GEPA等搜索组件或Agent Worker。必要的现有静态组件策略只是资源声明，不产生候选。不能将带训练前提的GEPAMinibatchSampler带入0/0/N的目标基线。

MiniAgent默认初始资源在各方法之间相同；同方法的baseline／evolution必须具有相同agent非Worker部分、benchmark、evaluation、system_prompt和初始文件及执行位。这由现有check_inputs继续校验，而非由mode名称保证。

SearchQA GEPA为32k/600秒，ACE／OPRO／AHE为16k/300秒；HotpotQA为32k/600秒。NQ／TriviaQA的所选方法继承相应SearchQA条件，MuSiQue继承HotpotQA条件；这些关系由Harness预算块显式声明，不能按固定/抽样选择。入口没有baseline-32k，但实际条件不同仍产生不同的冻结基线运行；相同条件才可复用成绩。

V2阶段／评估期限按实际题量和现有单题／Worker预算推导，两个数据源执行同一推导，避免抽样模式残留另一套任意整轮上限。loop.total_timeout保持新主线的null；已知用量保护、单题超时和失败计分保持现有机制。schema 1保持原冻结数值和现有推导规则。

### 5.2 Harness差异保持

MiniAgent继续GEPA／OPRO直接文本Worker，ACE／AHE隔离MiniAgent Worker。Jiuwen仍不接受worker.type；GEPA／ACE／OPRO沿用Jiuwen Worker，AHE沿用内置MiniAgent编辑器及当前专用编排。

两个Harness使用同一套算法参数：ACE batch1/eval100/playbook8000、OPRO5轮/evidence24000、AHE5步/debug10/edit_budget:null，组件编辑预算6。Jiuwen允许AHE的null编辑预算，仅取消补丁操作数限额；编辑Worker轮数、超时与物理调用上限仍由Harness管理。Prompt-only权限保持，MiniAgent AHE的多资源权限不得因共用方法文件传入Jiuwen。两Harness各自的既有编排接线保持；统一参数不能据此声称其完整执行语义相同。

### 5.3 冻结迁移

每条路线保留一个入口，使用目标dataset、所选method和mode:transfer，另声明transfer_from指向已正常完成的源run。Task条件仍由所选方法和目标预算块显式编译，再由现有selected_resources／plan_experiment与源identity进行严格相等核验；本次不增加将源adapter任意反向转成Harness配置的自动转换。

transfer_resources默认采用该方法在Harness中声明的可编辑类别；可显式收窄，但源中实际修改的类别不能遗漏。最终调用现有资源导出／固定文件检查，保持源码、执行位及删除清单。源失败、终选不完整、资源或模型引用／预算不同均拒绝，不能以回退初始版本掩盖。现有实际模型配对核验继续生效。

准备时还必须核验来源实际方法与入口method_id一致，并把source_method写入迁移provenance。来源方法取其冻结Experiment有效策略并与Archive中的Recipe编排／算子绑定交叉核验，不能取目录名。只有Recipe的来源须可无歧义识别，否则明确拒绝；不能把缺失的方法身份默认成入口值。这样ACE入口指向同预算、同资源范围的OPRO源也会拒绝。

迁移生成合法零搜索配置，仅目标Sealed执行；不传递源Benchmark、源Train/Gate或源Worker。模式与源选中版本在准备后冻结；恢复不追随源最新状态或重新读取当前方法文件。来源可变镜像标签现有校验不保证内容相同，不能据此新增“镜像字节一致”的承诺。

## 6. 冻结、恢复与清理

保留现有reports/experiment.yaml作为权威完整配置，schema 1且不含harness／dataset／method引用；reports/experiment.json的experiment对象冻结加载结果，包括展开配置和全部来源SHA。对V2其schema_version为2且composition必需；对旧V1才允许缺省。生成首页展示模式、方法、数据方式，不新增另一份权威YAML或独立日志目录。

V1语义SHA算法不变。V2的sha256根据完整config与execution_selection={mode,method_id}计算；composition中的backend须与config相等，来源角色须与sources一致。这样V2同一完整基线骨架不会丢失所选方法／模式身份，来源文件路径也不进入条件去重键。_configuration恢复时以已冻结config和selection重新核算V2摘要，不能以单独load冻结V1得到的摘要替代，也不读取当前引用文件。

首次动作校验消费加载结果的composition，resume消费reports中的同一冻结值。不能仅按max_attempts=0猜测V2模式，也不能把V2模式约束套到仍允许零尝试run的旧V1。原执行事实与新mode冲突时明确拒绝。

resume只消费冻结完整配置和Recipe，核对原身份；改动或删除仓库入口、方法、数据定义不能让已准备实验重新选题或换方法。源码／依赖身份仍受原恢复保护，旧运行需要原镜像，本方案不承诺跨实现版本直接续跑。

删除公开目录中的compare-flashrsi、旧Benchmark根目录、按方法复制的transfer及baseline-32k入口；必须保留的旧评分／协议回归配置及其旧公共父本一起转入tests/fixtures。尤其legacy-config/*.yaml继承的_base/miniagent.yaml即将变成Harness片段，必须改指向fixture内旧V1基类；skill／resources fixtures的旧入口和components引用同样迁移。保留schema 1的代码兼容，不在experiments再留同名旧路径转发。Jiuwen本轮已有未提交实现属于需迁移保留的资产，不能作为冗余删除。local_runs及其中冻结配置、结果和文档均不重排。

## 7. 实施影响与顺序

| 顺序 | 范围 | 目标 |
| --- | --- | --- |
| I-01 | scenarios/experiment.py及新composition模块 | 组合输入编译、严格归属与schema 1回归 |
| I-02 | experiments、benchmarks/registry.py | 提取共用方法／数据／Harness，更新builtin_experiment默认路径 |
| I-03 | experiment_run、报告阅读层、Compose | mode与CLI动作一致性、冻结来源及简短展示、默认命令新路径 |
| I-04 | 测试及fixtures | 替换公开路径引用，保留必要旧协议回归，补实际装配／恢复／迁移证据 |
| I-05 | README、S_11/S_12/S_15、现有F及本地C记录 | 用户说明集中README，技术契约与实施证据各归原位置 |

CLI不新增命令：mode=baseline／transfer使用experiment evaluate；mode=evolution使用experiment run，可显式audit-final；prepare支持三种模式。动作与mode冲突在输出目录创建前拒绝。恢复沿用既有执行模式，不能靠更换命令或入口切换。

打包现有pyproject.toml整目录包含experiments，Dockerfile整目录COPY；仍需安装wheel验证新引用可用。Compose只改默认命令路径，不因配置整理重建／停止正在运行的Broker或任务。不对其他会话未提交改动做全量回滚。

## 8. 验证设计与通过条件

| ID | 操作与观察 | 预期 |
| --- | --- | --- |
| V-01 | 同一方法分别组合fixed／sampled | 方法search、Worker及Task／权限参数一致，只有数据相关配置和规模派生量不同；无固定options泄漏；各源保留其现有渲染、grading/runtime与Train反馈协议，不由新目录名推断协议相同 |
| V-02 | 遍历全部公开入口、片段字段及引用 | 每种方法只有一份公共定义；没有旧路径依赖、重复baseline或按方法复制的迁移；非法字段／缺文件提前拒绝 |
| V-03 | GEPA与ACE等baseline／evolution对照，含0/0/N目标 | Task预算与初始资源匹配；基线prepare/init/evaluate无搜索组件、Worker或候选调用 |
| V-04 | Train题量、epoch、batch改变 | 按实际规模派生attempt；固定counts不符拒绝；旧随机训练方式不恢复 |
| V-05 | 两Harness五方法实际Recipe和权限 | 公共算法参数完全一致且无harnesses语法；MiniAgent官方条件保持；JiuwenWorker路由及Prompt-only范围保持；AHE null预算可正常编译 |
| V-06 | 三条路线，用两个不同方法的源；含ACE入口误指同预算OPRO源 | 只目标Sealed；源版本／方法／资源／Target核验保留；错误方法身份／预算、漏资源、失败源拒绝 |
| V-07 | prepare后修改或删除入口及引用，再resume | 冻结配置／成员／Task参数不变；相同已完成事实零新增调用 |
| V-08 | schema 1 flat／extends及历史冻结输入 | 原接受／拒绝边界、语义SHA和路径归属不变；不自动迁移结果 |
| V-09 | 非法mode与CLI冲突、来源变化、凭据字面量 | 模型调用前明确报错；预检前不创建业务产物；失败不伪装成功 |
| V-10 | Linux正式prepare、已安装wheel和本地服务模型替身 | 五QA两种数据准备、完整候选／最终评分／成本记录和清理可观察；不以解析成功代替链路证据 |

本轮先离线与本地服务验证。真实付费冒烟或扩大矩阵另按已授权实验任务与冻结候选执行，不因目录整理自动启动。

## 9. 确认与交接

| 日期 | 确认方 | 主题 | 结论 |
| --- | --- | --- | --- |
| 2026-11-17 | 用户 | 方法、数据、Harness分离的组织方向 | 已同意；尚未确认本文具体组合字段与实施方案 |
| 2026-11-17 | /root/local_alignment | 组合与冻结、V1兼容的只读设计检视 | 提出V2 composition必须冻结mode及方法；已补充返回结构、摘要及resume规则，待复查 |
| 2026-11-17 | /root/algorithm_plan | 方法覆盖与迁移的只读设计检视 | 提出来源方法身份、覆盖顺序、Jiuwen完整差异与fixture父本迁移；已补充，待复查 |
| 2026-11-17 | /root/worker_resource_design | 参数维护位置及用户入口的只读设计检视 | 38份计数和入口结构成立；算法差异应同方法文件集中、需补预算合并例；已修订，待复查 |
| 2026-11-17 | /root/local_alignment | 模式冻结与恢复修订复查 | 原问题闭环，未发现新增实施阻断；仅设计复查 |
| 2026-11-17 | /root/algorithm_plan | 方法身份与覆盖规则修订复查 | 原P2关闭，无新增P1/P2；补方法变体字段白名单，已纳入 |
| 2026-11-17 | /root/worker_resource_design | 单一维护位置与预算例修订复查 | 原阻断关闭，38份目标与两种数据方式复用方法成立；仅设计复查 |
| 2026-11-17 | 用户 | 设计实施确认与方法参数条件 | 确认实施；methods须保留此前已核对的FlashRSI主表MiniAgent参数，整理后核验有效配置不漂移 |
| 2026-11-17 | 用户 | 删除Jiuwen旧参数并检查Harness配置 | 明确“不需要留下，就按照MiniAgent已对齐的配置”；后续要求同时检查_base中的methods。局部替代保留算法变体的原决定，统一公共参数；必要Worker、权限及执行接线继续归Harness |

实施范围已确认：schema 2入口、baseline按所选方法生成匹配条件、统一公共方法参数及旧公开路径清理。用户后续指令已局部替代原保留Harness算法变体的决定；Worker权限与既有编排继续保持，MiniAgent仍以既定FlashRSI参考条件作为验收依据，不重复发起参数方案研究。

本方案仅局部替代既有设计的公开YAML布局与组合方式；FlashRSI参数、已批准最小A兼容例外、候选／选择／数据隔离与Jiuwen接线继续以原设计和当前spec为准。不存在将整个旧设计判为失效的依据。

参考：S_11_recipe-assembly.md、S_12_unified-cli.md、S_15_agent-components.md；关联设计见frontmatter。实际实施与验证归[特性记录](../../../features/F_20261117_1647_corsi-experiment-composition.md)，本文不回填执行结果。
