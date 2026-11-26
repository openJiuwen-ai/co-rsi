---
id: F_20261110_1655_corsi-multi-resource-evolution
title: Benchmark 多资源演进接入实施
type: F
author: longyongliu
author_email: longyongliu@huawei.com
created: '2026-11-10'
updated: '2026-11-17'
modules:
- src/corsi/run
- src/corsi/reports
- library/operators
- src/corsi/agents
files:
- tests/adapters/benchmarks/context_qa/test_context_qa.py
- .gitattributes
- tests/run/test_native_baseline.py
- src/corsi/substrate/sandbox/experiment_broker.py
- src/corsi/adapters/targets/harness/broker.py
- src/corsi/reports/usage.py
- config/broker.yaml
- compose.yaml
- tests/adapters/broker/test_experiment_broker.py
- tests/integration/sandbox/test_experiment_broker.py
- tests/support/broker_scene.py
- tests/adapters/benchmarks/ace_reflection/test_ace_reflection_grading.py
- src/corsi/adapters/benchmarks/ace_reflection.py
- tests/library/operators/optimize/test_ahe_miniagent.py
- src/corsi/adapters/workers/miniagent/ahe_client.py
- tests/support/native_methods.py
- tests/integration/experiments/test_native_methods.py
- tests/run/test_native_methods.py
- src/corsi/run/native_methods.py
- src/corsi/run/evolution.py
- src/corsi/run/resource_transfer.py
- src/corsi/reports/evolution_details.py
- src/corsi/run/experiment.py
- library/operators/rollout/epoch_batch.py
- src/corsi/run/harness.py
- src/corsi/reports/publication.py
- src/corsi/reports/progress.py
- src/corsi/run/experiment_run.py
- tests/reports/test_experiment_progress.py
- src/corsi/reports/reading.py
- src/corsi/reports/catalog.py
- src/corsi/reports/comparison.py
- tests/reports/test_experiment_reading.py
- tests/run/test_experiment_config.py
- tests/reports/test_experiment_output.py
- pyproject.toml
- library/operators/optimize/skill_patch.py
- src/corsi/agents/registry.py
- src/corsi/agents/miniagent/__init__.py
- src/corsi/agents/components.py
- src/corsi/agents/miniagent/_container.py
- src/corsi/agents/miniagent/profiles/benchmark_runtime/model_gateway.py
- src/corsi/adapters/workers/native/client.py
- library/operators/filter/resource_guard.py
- src/corsi/adapters/workers/native/response.py
- tests/fixtures/evolution
- tools/verify_experiment_pair.py
- tests/reports/test_experiment_pair.py
- experiments
- src/corsi/adapters/benchmarks/registry.py
- tests/experiments/harness_method_comparison/test_benchmark_pairs.py
- tests/fixtures/legacy-config
- tests/integration/experiments/test_resource_evolution.py
- tests/integration/sandbox/test_task_container.py
- tests/run/test_yaml_resources.py
- tests/substrate/sandbox/test_model_gateway.py
- tests/integration/experiments/test_yaml_resources.py
- tests/integration/experiments/test_component_evolution.py
designs:
  - D-20261112-1950-corsi-yaml-native-methods
  - D-20261110-1623-corsi-multi-resource-evolution
  - D-20261109-1053-corsi-readable-experiments
---

# Benchmark 多资源演进接入实施

多资源演进把可编辑对象从单一 Prompt 扩展到 YAML 声明的 Prompt、Skill、工具、代码和配置，并交付同一套候选生成、正式评估、冻结迁移和恢复链路。离线验证覆盖可执行资源与受限编辑。真实试跑实际修改了 Prompt、Skill，并验收了被选中非初始版本的整组资源迁移。

## 交付范围与最终结果

实施从 `ad1e033` 开始。Experiment 将组件和具体模块编译为 Recipe 的文件权限及算子绑定，Task 从候选快照加载所选资源，Worker 依据当前父本的公开 Train 反馈生成修改。框架校验真实 Diff，评估并决定候选能否晋升；迁移从最终选中快照复制显式指定的完整组件，目标运行保存来源及快照字节，恢复沿用冻结输入。完整迁移包含实际增删和可执行位。

保留现有 Runner、CandidateWorkspace、Gateway 计量和严格 Gate，使一次新增资源类型仍沿原提交与恢复流程。最初使用无工具 ask 和受限文本补丁，沿用旧原生 edit 的范围；接入现有组件诊断与定向修改时，用暂存代理预校验整批操作后写回，避免半份补丁落盘。与 FlashRSI 的方法、模型和评分条件只在对应批次中比较。现行装配、策略与资源契约分别见 [S_11](../specs/corsi/S_11_recipe-assembly.md)、[S_08](../specs/corsi/S_08_basic-operators.md) 和 [S_15](../specs/corsi/S_15_agent-components.md)。

<details>
<summary>初版 Prompt/Skill 的范围、实现、取舍、偏差及历史遗留</summary>

### 背景与范围

本阶段以 ad1e033 为基线，将已有的 Prompt 单资源接入扩展到多资源目标，完成了实现和离线验证。

本记录是新的资源接入实施决定，局部扩展旧C接入的Prompt-only范围；旧NativeDiagnose/NativeMutate、编辑桥、基线配置和核心契约保留。当时设计状态为 `active/in-development`。

### 实际实现与事实归属

实验evolution配置编译到已有Recipe的Surface和算子绑定。可信资源映射只开放miniagent的prompts/system.md及skills/**；策略切换替换参数，显式算子冲突在准备前拒绝。新演进资源profile复用初始native装配，不复制另一份harness。

SkillFastDiagnose只读Train投影，将成功/失败分别反思；SkillFastMutate合并、按条数裁剪并经CandidateWorkspace写回。BoundedPatchMutate用通用文本文件协议实现Prompt/Skill单类或联合候选。所有ask仍经现有绑定计量；阶段有多个请求时使用唯一产物名，策略不自动重试整个阶段。候选、Diff、评分、Gate和最终选择仍由A保存，不存在第二个演进循环。

显式transfer_resources整体迁移选中资源，保留增改删、可执行位、源身份和摘要；固定harness、Task配置引用/预算及Target适配器需兼容。缺省Prompt-only不再静默遗漏已演进Skill。报告从Archive投影资源变化及Worker/Train/Gate/Sealed分项消耗，未知用量和缺价仍未知。

### 决策及未采用方案

- 保留旧原生edit协议，新增策略只使用无工具ask；避免把Prototype的已有Prompt编辑限制扩成任意文件Agent。
- 采用Skill快更新子集和通用联合补丁两种明确名称；未移植FlashRSI外循环，也不宣称完整SkillOpt。
- 保留A严格AgentGate，不以开发便利取消完整性、保持率或Token比率约束。
- 不开放工具、定义、Agent配置或runtime；当前Task隔离不证明任意候选运行代码都能安全开放。
- 不提供完整epoch、慢更新、meta或动态Surface，不用max_attempts模拟epoch。为满足Worker只读Train，不引入参考最近五个拒绝补丁/dev分数反馈，报告明确算法差异。

### 实施修正与设计偏差

初次原生闭环发现Skill-only的Guardrail可见视图不含受保护Prompt，旧必需Prompt检查会误拒全部候选。修正的是实验装配的必需入口，公共SyntaxCheck和Surface权限保持原样；保留其他显式必需入口，Skill可见时要求main存在。

实际Runner会分别重评父本与候选Gate，因此4/4/8的一轮最多24次逻辑任务，而非设计估算20次。保留 Runner 的父本重评行为，README 已按实测值修正；原软预算不扩大，未据此启动付费。完整API请求数另受Task轮数和重试影响。

### 遗留与交接

真实付费冒烟、质量改善及统计稳定性均未验证。当前渠道价格缺失，人民币20元目标仍需硬限额或明确软限额越界风险确认；500000Token/1小时只是软停止。保持Task替代模型差异及Worker模型差异，不能据此宣称主表复现。后续扩大、工具/配置/runtime和完整慢更新按已确认设计边界单独推进。

本轮不提交或推送。受影响当前契约为S_08、S_12、S_15。

</details>

## 同一特性的后续修订

| 修订 | 实际决定与生效范围 |
| --- | --- |
| 从 Prompt/Skill 白名单到冻结声明 | 两层 YAML 声明组件和具体模块，准备时生成受保护的 `components.yaml`。可执行资源的 Task 使用候选容器外可信网关，真实用量以网关回执为准。 |
| 从独立资源策略到正式组件演进默认值 | 主入口选择现有结构化诊断和定向修改，训练可见域、候选校验和严格 Gate 继续生效。Skill 快更新和联合补丁能力继续用于手工或回归条件。 |
| 从隐式复制 system Prompt 到完整组件迁移 | 旧 Prompt-only 迁移只在无额外资源差异时继续使用；有变化的其他 Prompt 文件或组件必须显式选择。目标快照按字节及执行权限验证，源、目标快照 ID 可因血缘不同。 |
| 正式与实验配置分流 | 减少公开入口和公共配置层级，必要旧样例移入 fixture。现行官方案例、方法比较和冻结目标各自维护，已冻结的配置与历史镜像保留。 |

<details>
<summary>YAML 与可执行资源、组件算法、配置收敛的实施细节</summary>

### 2026-11-10后续修订：YAML组件和可执行资源

用户确认两层YAML及多资源范围后继续jw-coding-flow/jw-dev，设计确认续写同一D。以下局部替代早期“只开放Prompt/Skill”的实现状态，原阶段验证仍只适用于当时版本。

新增agents.components统一读取/校验声明，agent.components_file展开为冻结映射及来源SHA，组件和modules继承整体替换；准备时以稳定顺序写入受保护components.yaml。evolution不再持有Python资源白名单，编译为已有Surface；可自定义组件，模块列表可限制具体文件，省略允许组件内新增资源。默认路径沿用本地FlashRSI五组件布局。模块组织不等于实现ModularRSI算法。

工具实现、JSON定义、runtime/middleware/sub_agents及受限agent.yaml由bounded_patch复用CandidateWorkspace修改。配置整批写前校验，ResourceGuard复用原Python语法检查并解析配置/定义，不导入候选。Task加载仍通过原MiniAgentAdapter；候选选择、评测和恢复未改A内核、frozen或公共六阶段接口。迁移及选中Diff报告使用根快照冻结声明，保留增删和权限兼容检查。

开放可执行资源后原自报日志不足以独立证明计费，因此新增候选容器外的可信模型网关。网关固定模型/请求输出预算/reasoning/单响应，限制每题max_turns次模型请求并在调用前预留记录；真实凭据只放独立网关容器环境，候选只持有占位key。审计通过控制器Docker API读取，覆盖候选自报用量；拒绝/过滤/未知不会被伪造completed掩盖。网关无CONNECT、任意上游或审计HTTP入口。Task、网关和内部网络按现有生命周期清理。旧native基线/Prompt-Skill配置默认保留原出口；新对比使用同网关的配对基线。

离线验证暴露并修复：Docker只读根层/tmpfs不支持所需archive上传/读取，改为独立网关环境传入配置及私有可写层审计，任务没有共享挂载；首次迁移时YAML键顺序造成组件文件字节不同，改为稳定序列化，随后公共Runner多资源晋升/Sealed/迁移/恢复完整通过。修复属于内部实现，不放松权限或Gate。候选自报用量测试证明实际账本来自网关，不是“源码中有计量函数”。

安装包113份Python文件与当前源码逐字节一致；真实Task验证同时加载代码、工具实现、定义、配置，并测试伪造用量/模型/预算、额外调用、过滤和缺失用量。验证范围限于已运行测试所覆盖的行为；middleware/sub-agent的自由组合和完整ModularRSI算法没有真实效果验证。

最终检视另发现旧隐式迁移仅复制system Prompt，但新Prompt组件包含extract.md等文件；补充对其他Prompt差异的拒绝，要求显式迁移整个组件。回归与配置组38项通过；最终安装镜像9cdd4a4...仅此兼容分支不同于真实实验固定ea3bf7...，不更换已运行实验身份。最终镜像对已完成五组件实验无凭据/无socket/无网络恢复通过，用量未增加。

真实SearchQA 2/2/4配对共三项：零候选基线；五组件开放后Worker只改Skill、Gate拒绝；仅工具/代码/配置可写时Worker空补丁no_change。三项最终均初始快照、4题Sealed Hard/F1均100%，没有可归因于演进的提升，也没有真实代码/工具候选。28次请求、108803 Token，26次Task独立FlashRSI重评分及网关账本一致，Worker无Gate/Sealed题面或ID泄漏；价格缺失仍未知。

### 2026-11-10后续修订：直接复用A的组件演进

用户明确保持小数据，要求使用A已有多资源算法，确认4/4/4、最多3次候选后进入开发。同一D续写确认边界，不以完整ModularRSI移植为前置。新增component_rca场景策略，由薄适配直接调用A的StructuredRCADiagnoser与TargetedComponentMutator；A库、kernel/frozen、pyproject/uv.lock未改。

YAML仍管理组件权限、modules具体文件组、编辑条数和证据上限。诊断与修改按同一父本展开具体映射并归档；modules可显式声明新文件，省略时展开已有文件。原生聚合模型响应先经现有计量和错误/完整性检查，再转换content给A；A的组件、引用和operations解析保持原样。Train输出投影含有界题面/答案/错误/执行轨迹，不含私有评分产物；修改history置空，不提供Gate理由。空组件诊断记no_change，不额外调用修改模型。

补丁使用受限内存候选代理预应用A的operations，校验全部路径、条数、配置后写回真实CandidateWorkspace；非法后续操作不留下写入前缀。其他Select/Rollout/ResourceGuard/AgentGate沿用现有配置，未整体套用advanced.yaml的Pareto、TrainProbe或额外成本指标策略。与FlashRSI比较时应标识A原生算法，而不是同算法复现。

离线验证包括原生Worker协议/失败/引用、预算、权限、配置原子性及A算子库回归。公共YAML/Runner真实Docker任务验证了3次候选：代码修改晋升、同分候选拒绝、空诊断no_change；仅选中代码版本Sealed，恢复无新增调用，代码冻结迁移一致。初次测试fixture的LF old_text与资源CRLF不一致，按原规则失败，修正fixture为不含换行的唯一子串后通过，没有修改A匹配规则。正式安装镜像114份Python及A库关键文件与源码一致。

真实4/4/4、最多3次候选已完成：1次Prompt/Skill合法候选Gate75%→75%拒绝，另2次空operations/no_change；最终仍初始版本，与零演进基线均为4题Sealed100%。三轮各有一次A诊断和修改，总共43次请求/232134 Token（两项合计），无不完整用量；36次Task独立评分及网关账本一致，Worker无Gate/Sealed输入、修改history为空，仅选中版本Sealed。已完成无凭据/无socket/无网络恢复，用量未增加。当前证据证明A组件算法接线及多轮链路，未证明真实工具/代码优化或收益；结果入口local_runs/20261110-a-component-rca/README.md。

### 2026-11-11 正式路径与调试资产收敛

用户在只读检查后明确同意整理：正式路径以YAML+A component_rca为中心，保留旧能力与历史证据，不扩大付费实验。此次不改变A公共契约、算子算法、六文件权限或Gate策略；是已确认能力的配置/依赖/核验与说明收敛，不另建演进或实验编排内核。

新增_base/component-rca.yaml直接继承FlashRSI公共条件；SearchQA/HotpotQA场景独立继承它，Train池入口不再经过skill/joint/resources替代策略。整理前后16份既有配置（含六基准compare-flashrsi）展开参数一致；配置来源路径及SHA随结构变化而更新，历史冻结配置与原镜像不改。worker_response抽出公共原生响应校验，A适配器不再导入旧resource_evolution/skill_patch；旧模块仍重导出函数并支持原策略，避免借整理删除已支持能力。

新增通用开发工具verify_experiment_pair.py，读取正式目录完成普通配对或指定源的冻结迁移内容/权限/身份核验，可复用本地FlashRSI grader重评分；仅写candidate/reports/pair-audit.json，失败也明确报告，不调用模型/生成配置/改run。Sealed分母/失败、现有分项成本和源历史用量写入报告，复用已有summarize/index，不继续按批次复制prepare/audit/results脚本。历史local_runs/_debug、冻结输入及账本不搬动、不删改；这是退出日常依赖，不是删除复现证据。

README按正式A配置、资源权限、冻结迁移、通用核验和兼容入口组织；保留 FlashRSI 的对照依据、差异及验收范围。旧SkillOpt fast/bounded YAML加兼容说明并保留路径；通用资源profile历史名字和旧运行目录不重命名，以免破坏恢复。

无付费模型调用、未改根.env、锁文件、A库/kernel/frozen、总体规划或figures，未运行格式化/静态检查，未暂存/提交/推送。

### 2026-11-11 用户入口实际删除与README去日志

此前保留了旧配置入口，README 仍难以导航。本次实际将experiments/evolution的11个文件替换为4个：searchqa.yaml、searchqa-baseline.yaml、hotpotqa.yaml、hotpotqa-baseline.yaml；组件声明移至_base/components.yaml。删除所有旧smoke/trainpool、skill/joint/resources入口，不留路径别名；当前SearchQA Train池与HotpotQA参数除name外保持一致，固定4题等规模由派生YAML调整，不再另占入口。此次更新结束旧示例路径兼容，不删除三种算法实现或历史冻结运行。

三份替代策略样例是回归测试真实需要，转为tests/fixtures/evolution/{skill,joint,resources}.yaml；更新测试引用，未搬到另一个公开实验目录。六个compare-flashrsi基线保持不变；源原始快照与原镜像保留，旧C/F路径按历史事实不重写。README从366行缩至141行，仅保留操作步骤及必要约束；移除逐轮成绩、验收状态和开发整理流水。

正式Linux镜像核对4个保留入口的运行参数等价（name除外）、6个未演进基线不变、3个测试fixture展开等价，0模型调用。93项离线/本地HTTP回归及2项真实Docker/本地模型替身流程通过，合计95项，无skip；覆盖新入口与fixture实际加载、晋升/拒绝/no_change、迁移及失败/过滤/未知用量/预算终态。按jw-review完成作者只读收尾，非第三方评审。本轮无生产Python、算法、权限、评分或A公共契约修改，无付费实验、根.env读写、格式化/静态检查、提交或推送。

### 2026-11-11 六项benchmark成对配置整理

按用户明确要求整理现有YAML和README，复用已有单父extends、counts和rollout.sample_size，不新增schema、规模CLI或A公共契约，因此按jw-coding-flow的明确开发任务接入jw-dev，无独立新D。六项各仅baseline/evolution两个入口；baseline继承对应evolution，仅覆盖名称和零候选。默认12/4/16、seed42、每轮4、演进3候选；公共配对预算在_base/paired.yaml，算法仍直接继承component-rca。自定义规模用一个演进派生YAML承载，配对基线再继承它，避免benchmark×条件×规模的组合文件膨胀。

移除旧miniagent-smoke/pilot/full/evaluate/text-em及evolution入口，无别名；实验YAML从37减为23（12配对入口、6原FlashRSI参考入口、5公共文件）。旧Prompt-only、后端注册及合成报告的必要样例移至tests/fixtures/legacy-config，显式与正式默认解耦，原断言未放宽；新的六项配对、注册默认及规模继承单独验证。新默认不继承旧HotpotQA扩大实验的32/16/32；原结果及冻结配置不改，README给出相同规模派生方法。参考FlashRSI六配置保持原字节，不拿它直接配对新演进。

Compose两服务默认均为HotpotQA baseline的run --audit-final，控制器挂载Docker socket，复用已有任务隔离、secret入口；未访问或修改根.env。正式默认注册路径同步，README重新组织为运行、选择、数据量、资源、结果及扩展，不写进度/成绩日志。受影响S_12/S_15同步。安装包镜像corsi-config-pairs:validation构建成功，六项12份输入在network=none、只读原缓存且无凭据条件下prepare，公共配对核验全部通过，模型调用0。首组86通过/8跳过；补充组119通过/2条件不适用跳过，已覆盖FlashRSI八项参考协议。两组有重叠不累计；按jw-review只读核对本次YAML/注册/Compose/README及测试消费者，范围内未见待修复项，未扩展为整个已有特性的全量检视。未启动付费实验、不运行格式化/静态检查、不提交或推送。

### 2026-11-11 公共配置层级与README可读性整理

用户明确要求重新组织_base、README不使用“A算法”及component_rca术语。本次合并paired.yaml与component-rca.yaml为_base/evolution.yaml，六项演进入口直接继承它，_base从5份减为4份：miniagent、flashrsi、evolution与components。保留通用执行→参考条件→演进设置的复用关系，组件路径声明单独读取；不为取消全部继承而复制整套Task参数，也不保留空转兼容别名。算法选择、权限及所有最终运行设置不变，属于已授权配置整理，按jw-coding-flow/jw-dev复用已有设计，不新建D或改变A契约。

README改用“训练表现诊断、相关资源修改、候选验证”解释流程，集中讲运行、benchmark、数据量、可修改资源及结果；去掉内部算法命名和历史迁移日志。内部YAML的strategy仍保留有效配置值，不做无意义算法改名。记录原始输入语义后对28份正式/fixture配置逐一比较，结果完全一致，模型调用0。本轮不运行付费实验、格式化、静态检查或提交推送。

### 2026-11-12 默认规模与README主线

用户要求将README按源任务演进→冻结目标→基线比较重写，并采用已完成实验的数据规模。正式默认调整为常规32/16/32、NQ16/10/32、AIME30/10/20，每轮Train抽8；3候选、1 repetition与原模型预算/权限/评分不变。新增三份experiments/transfer/入口，继承目标baseline，源路径对应README输出，保持零候选及五类资源完整迁移。目标基线与冻结目标统一示例experiment evaluate，仅Sealed；源自身仍run --audit-final。历史配置/身份/记录未改写，不启动新付费评测。

27项配置回归通过，六项新规模断网只读缓存准备通过、初始资源一致、0模型调用；新安装包三条plan入口均planned/model_calls=0，正式镜像构建agent check通过。README保留日常运行、恢复、缓存与扩展，详细验证集中C，S_12/S_15同步新默认与正式迁移入口。按jw-review完成本轮范围只读自检，未发现未修复问题；不代表第三方或整个已有未提交工作区的全量检视。未提交/推送，未修改生产Python、A契约、总体规划、figures或根.env。

README补充独立数据准备节：说明默认自动准备、固定发布池缓存与本地抽样、input/raw复现副本、prepare零模型、offline及已有目录resume，并标清宿主/容器路径和源迁移准备前提。按当前fetch_sources/harness/experiment_run及Compose挂载核对；正式CLI断网prepare --resume --offline通过、model_calls=0。只补已有行为文档，未改代码/配置或重跑评测。

</details>

## 验证与证据

| 候选或实际条件 | 验证结果 | 可据此判断的范围 |
| --- | --- | --- |
| 初版 Prompt/Skill，本地替身与安装包 | 本地替身测试检查了 Train 反馈的只读范围、补丁可修改的文件、Prompt 与 Skill 联合编辑，以及阶段失败后的恢复。 | 验证初版接入链路。 |
| YAML 可执行资源与 `component_rca`，受管 Docker 和本地替身 | 代码修改晋升、同分拒绝、空诊断无修改，选中代码版本完成 Sealed、迁移及恢复。 | 验证工具、代码、配置的执行与权限路径。 |
| HotpotQA 32/16/32，真实模型，同一 seed | 三次均修改 Prompt+Skill，晋升两次，第三次 Gate 拒绝。最终 Sealed EM 从 18/32 到 21/32。 | 一次配对观察，失败保留分母；不外推为稳定收益。 |
| SearchQA Train 池 12，每轮抽 4，Gate/Sealed 各 4，真实模型 | Prompt+Skill 修改晋升，源选中版本 `6530e4d…` 不同于根版本。完整五组件 19 文件迁入 TriviaQA，目标零次演进。 | 验证非初始选中版本迁移和恢复。更早 seed 43 三次均无修改，未触发目标迁移。 [批次条件与证据](#2026-11-11-train池真实晋升与冻结迁移) |
| 2026-11-12 三条真实冻结迁移，目标各 32 道 Sealed | SearchQA→NQ、SearchQA→TriviaQA、HotpotQA→MuSiQue 完成来源、配对及独立评分核验。源版本实际只修改了 Prompt 和 Skill。相对各自基线，冻结迁移后的 EM 在 NQ 从 56.25% 降至 53.125%，在 TriviaQA 从 68.75% 升至 84.375%，在 MuSiQue 从 59.375% 升至 75%。 | 每个目标集单次评估 32 题，执行失败的题计零分并保留在分母中。真实工具、代码和配置的优化收益仍待验证。 [三条路线及用量](#2026-11-12-三条冻结迁移路线) |

后续真实模型试跑记录了 Worker 输出格式错误。三份通过编辑校验的候选均被严格 Gate 拒绝。 [11 月 10 日真实模型试跑](#2026-11-10-真实验证续进)

表下保留原批次参数、镜像、失败、计量与产物位置。原记录标注为 Git 忽略目录的证据不随本次文档交付分发。当前配方与复现入口见 [方法比较](../../../experiments/harness-method-comparison/README.md) 和 [冻结迁移](../../../experiments/transfer/README.md)。

<details>
<summary>原始验证与真实试跑条件</summary>

### 验证与自查

正式验证环境为现有锁的Linux/Docker、Python3.12.12、openjiuwen0.1.20.post1及qa extra。定向离线测试91项及2个subtests通过；原生生命周期使用本地HTTP、合成数据和替换Task容器传输，公共YAML、Worker原生进程、候选、评分、Gate、审计及恢复真实执行。Task真实容器另有6项隔离回归通过，覆盖演进Skill的实际请求、无挂载、模型专用网络和清理。本地固定输出仅用于验证执行行为。

真实SearchQA缓存prepare为零模型；新资源/Sealed成员/评分摘要与native-aligned历史批次一致。最终wheel镜像中110个Python文件与源码逐字节一致，两份新YAML从安装包可加载。未执行格式化或静态检查。

按jw-review核对基线到工作区的配置→资源→模型输入→候选→Gate→Sealed及迁移/报告消费者。自查修正了Guardrail视图和任务预算估算，未改kernel/frozen公共接口或总体规划。检视是作者自查，不冒充独立审阅；结果依赖当前工作区及锁，后续变更需按影响重验。

### 2026-11-10 真实验证续进

用户随后取消费用预算前提，并授权对照原始目标自行决定继续；前述“尚无付费授权/验证”为首次交付阶段的状态。

实际完成Skill、Prompt+Skill及多批反思合并验证。三份合法候选均被严格Gate拒绝，另有两次Worker协议失败，全部保留；最终均选初始父本。运行完成不等于演进改善，没有以Sealed重评波动宣称收益，也没有挑选被拒候选做盲测。

原始联合响应多出JSON闭合符号，首轮Train8反思返回append.target=null。只增强Worker的结构、字段类型说明和示例，不放宽解析、自动截取响应或强转null。对应负向回归和原生HTTP闭环验证后，以独立目录/镜像复验；最后实际完成4次反思、3次合并和合法Skill候选。不存在阶段内隐藏纠错重试。

真实Task固定历史镜像，初始资源、Sealed成员、Task预算和评分均核对；112份任务输出经独立FlashRSI评分一致，Worker输入边界、模型身份、容器清理及代表性无凭据恢复通过。完整计量包含失败并区分演进与最终评测。当前Runner安装包与110个源码文件一致，定向回归证据在本批次_debug，未以源码导入替代安装包证明。

后续限制更新为：真实有限规模链路已验证，质量提升和统计稳定性仍未验证；没有源晋升版本，未扩大到下游付费迁移或全量六项。工具/配置/runtime、完整SkillOpt及动态阶段继续保留原边界。设计保持active，未自行记录用户交付验收或自动提交。

### 2026-11-11收尾：最终对齐与范围验收

用户明确要求完成最终对齐表/验收清单、决定文件范围，再选择一次不增题量的小实验。本轮沿用已确认D与jw-dev，仅新增HotpotQA配对YAML和验收资料，没有新增内核/公共契约或重写算法，不再增加独立设计文件。

最终表统一维护在项目README第6节，区分FlashRSI主表可确认内容、SearchQA专用SkillOpt实验和ModularRSI示例，明确模型、算法、预算单位、Worker反馈、评分及网关差异。验收清单分已实现、已验证和缺失证据。

范围决定保留六个默认文件：已经覆盖五类资源，新增权限不能替代诊断依据。扩展仍可在派生YAML中显式声明，保留模型/计量/评分等外部边界。唯一新增实验选择HotpotQA context 2/2/4、一次component_rca候选和相同条件零演进基线，验收跨基准装配、真实Worker输入边界、独立评分/计量/选择，而不要求提升或特定资源修改。正式安装114份Python与当前源码一致，零模型prepare及配对资源/成员核对通过。

HotpotQA工程验收已通过：真实生成通用Prompt/Skill候选，父子Gate100%→100%拒绝；两项最终仍同一初始版本，4题Sealed答案EM75%/F1约92.65%。18次Task独立重评分、实际Worker留出边界、网关账本及仅选中Sealed核验通过，无凭据/无socket/无网络恢复未新增请求。合计20次请求/93220 Token，无不完整用量。结果在local_runs/20261111-hotpotqa-closeout/README.md；它不是冻结迁移、收益或真实工具/代码优化验收，剩余缺口继续公开保留。

### 2026-11-11 HotpotQA扩大数据量真实演进

用户明确要求不再用2/2/4。本次直接将现有hotpotqa.yaml扩大为Train池32/每轮8、Gate16、Sealed32、3次尝试，baseline继承相同参数、0尝试；不增加入口文件，README只改规模表。沿用component_rca、五类资源/六文件、原Task/Worker模型和单题预算、严格Gate；max_evidence_chars=120000适配批次8，外层阶段/总超时放宽，API Token/金额总限额仍按既有授权为null。

离线配对通过后完成真实运行，三次候选均改Prompt+Skill，终态promoted/promoted/rejected_gate；第二次选中7a4d6ccd…，最终Sealed同32题EM从18/32=56.25%到21/32=65.625%，F1从70.5208%到76.4246%。逐题新增答对3、原答对转错0。两次晋升各自父子重评都是13/16→14/16，不能称历史Gate单调上升；单次seed/32题观察不构成稳定收益或主表复现。

baseline1次过滤；evolution同题过滤和1次网关请求预算边界拒绝，全部原分母计零、不补跑。216次Task中213成功评分与本地FlashRSI独立grader一致、3失败核验零分；Worker6次只Train/无留出消息/空history，24次Train实际覆盖20个成员且采样与内核seed一致，Diff权限、仅选中Sealed、零挂载/仅模型出口及网关计量均核对通过。源演进无凭据离线恢复保持终态和用量。

baseline53请求/138,257Token，evolution190请求/778,326Token，合计243请求/916,583Token；用量完整，金额未知，失败Token仍纳入成本。未增加付费尝试或换seed，未改A公共契约/生产代码/依赖/规划，未运行格式化或静态检查、未提交或推送；根.env只读加载、不打印或修改。

</details>

<details>
<summary>冻结迁移的失败尝试、根版本试跑和真实非初始版本验收</summary>

### 2026-11-11 非初始选中源尝试补充

按预声明完成一次SearchQA seed43、4/4/4、3尝试，A component_rca及六文件/严格Gate不变。三次Train各4题全对，三次no_change，无候选/晋升，源最终仍初始版本；未启动TriviaQA迁移，**非初始版本迁移缺口仍未完成**。两组Sealed Hard/F1均100%不代表演进提升。独立核验28次Task评分、5次Worker仅Train/空history、网关账本与仅选中Sealed通过；共33请求/177,870Token，用量完整，金额未配置。无凭据离线恢复保持原终态与调用数。

依据当前全成功Train缺少改进信号，准备现有A FullOrRandomSampler的YAML用法：新增searchqa-component-rca-trainpool-smoke/baseline，Train池12，每轮抽4，3次尝试，Gate/Sealed各4；没有新算法/难例选择或权限放宽。只完成正式离线prepare、配对及代表性seed采样检查，尚未真实运行，不承诺抽到失败或收益。本轮不追加源搜索或反复换seed。日常用法见 README；实际证据在Git忽略的local_runs/20261111-selected-transfer，目录缺失须重验。

本轮无生产Python/公共契约/依赖变更；新增实验YAML已在files所列目录范围内。作者按jw-review只读收尾核对，非第三方评审；未提交或推送。

### 2026-11-11 小规模真实冻结迁移验收补充

按现有S_12的`transfer_from`/`transfer_resources`执行HotpotQA→MuSiQue，未改生产代码、公共契约或默认六文件编辑范围。源为同日HotpotQA实验最终选中快照，仍是初始root；五类组件整体迁移19文件、受保护组件声明校验一致。目标配对baseline/transfer均0候选，无Train评测或Worker，Gate/Sealed=2/4，Task模型、预算、20份初始文件及题目成员一致。正式安装包114个Python文件与当前源码一致。

两组Sealed EM均50%，F1分别57.14%/62.50%；资源相同，差值不能算迁移或演进收益。12次Task中11次成功评分经本地FlashRSI MuSiQue grader独立核对；迁移组1道Gate题模型传输/协议失败，保留原分母计零，无补跑。该调用用量不完整，合计12请求/40,442已知Token为下界；源历史演进成本单列、不重复计入本次目标评测。8次Sealed均完成，选中版本/零目标训练/网关账本/容器隔离清理及两组无凭据离线恢复通过。

工程迁移链路验收通过，不能替代被选中非初始版本的真实迁移收益或全组合稳定性证明。证据在`CO-RSI/v1_mvp/local_runs/20261111-frozen-transfer`（Git忽略，缺失须重验）；正式自动报告、完整YAML、来源清单和独立audit均保留。日常说明见 README。按jw-review完成作者只读收尾检查，非第三方评审；未自动提交或推送。

### 2026-11-11 Train池真实晋升与冻结迁移

用户同意Train池12/每轮抽4、3尝试、Gate/Sealed各4后完成真实实验：成员与A内核真实seed采样逐项核对，三批共12题次、10个不同Train。首轮3/4提供答案附加别名的失败证据；A组件诊断/定向修改产生通用最小答案规则，仅改变system Prompt/main Skill，无题目ID或答案硬编码。父子Gate从3/4到4/4、全部保留原答对题、Token比约1.051，严格Gate晋升；后两次no_change。最终source selected为6530e4d…，不同于初始root d9299877…；源Sealed baseline/selected均100%。

已将最终选中资源冻结迁移到TriviaQA：五组件19文件整体迁入，初始baseline对应源root，transfer对应源selected完整FileState，Task模型/预算/成员/评分一致。目标没有Train评测/Worker/候选，各Gate2/Sealed4；Sealed EM/F1 baseline=75%/87.5%、transfer=100%/100%。源后继与目标新根的快照ID因血缘不同，按字节/执行权限及重建新根ID一致核验，来源ID保留provenance。补齐单组“真实非初始选中版本迁移”工程缺口，不声称小样本稳定因果收益或FlashRSI主表复现，工具/代码/配置真实优化仍无新证据。

源配对42请求/220,226Token，目标配对12请求/23,708Token，合计54请求/243,934Token，金额未配置；48次Task独立评分一致、6次Worker只Train/空history、可信网关用量及隔离、仅选中Sealed检查通过，无失败或未知用量。源和目标已完成无凭据离线恢复，不产生新调用。正式自动报告、完整YAML、candidate.diff、源/目标配对及audit证据在Git忽略的local_runs/20261111-trainpool-real，缺失须重验；日常说明见 README。

本轮复用已实现能力，无生产Python/公共契约/spec/依赖修改。按jw-review作者只读收尾，非第三方评审；不扩题量/搜索，不格式化/静态检查，不提交或推送。

### 2026-11-12 三条冻结迁移路线

用户授权SearchQA→NQ、SearchQA→TriviaQA、HotpotQA→MuSiQue，复用20261111-six-benchmarks-scaled源选中版本及三个目标的32题基线Sealed。三份批次YAML继承原目标冻结配置，完整导出五类资源并保留源来源、固定harness/执行权限/Task预算/模型；离线准备与配对均通过、0模型调用。源选中版本均非初始，实际变化为Prompt和Skill；不声称其余资源已实际修改。新目标使用公共experiment evaluate，仅Sealed，不接触目标训练或继续演进；源历史用量不因两个目标复用SearchQA而重复累计。

本轮仅修复开发核验工具final_report拒绝公共独立评测正常终态evaluation_only的问题，保留attempt_limit支持及完整、唯一、选中Sealed要求；新增4项回归覆盖两种正常终态、预算/取消终态及错快照，4 passed。没有修改A公共契约或评分；README、S_12同步独立冻结评测用法。原批次在准备/运行/核验容器中只读挂载，原镜像和全部旧记录保留。

三条真实冻结迁移均完成并通过正式来源/配对/本地FlashRSI独立复算。目标各32题、仅Sealed、无Worker/Train/Gate；基线EM→冻结EM：NQ 56.25%→53.125%，TriviaQA 68.75%→84.375%，MuSiQue 59.375%→75%。新96题次中1题execution计零分，分母保留；106请求/323903 Token，价格缺失为未知。源历史成本单列，SearchQA共享不重复累计；基线TriviaQA未知用量保留。232个成功计分条目逐项复算一致、2个失败零分（包含既有基线），不混作新增模型答题数。规范化源Train/目标Gate与Sealed题目文本交集均0，不推断语义完全无重叠。

两源实际3批×8题=24题次、覆盖20题，4题跨批重复一次；没有全量epoch或额外独立重复采样。结果一降两升，只是单次观察，不证明稳定收益或主表完整复现。按jw-review完成本轮范围只读自检；未发现未修复问题，不代表第三方或整个既有未提交工作区检视。原批次/模型凭据/总体设计/figures保持原位，不提交或推送。

</details>

## 关联变更与历史依据

| 主题 | 当前查阅位置与本特性交接 |
| --- | --- |
| 阅读层、比较和发布 | [实验目录与阅读层设计](../designs/active/D-20261109-1053-corsi-readable-experiments/design.md)和 [S_12 报告发布](../specs/corsi/S_12_unified-cli.md#312-报告发布与完成标记)维护归属。 [最终报告发布故障](../bugfix/corsi/B_20261113_1101_final-report-publication.md)维护修复证据。此处保留阅读层原始验收与独立核验工具记录。 |
| Compose 和网关 | [运行入口交付](F_20261119_1028_release-run-layout.md)维护后续发行入口，[Broker 沙箱实施](F_20261114_1737_broker-sandbox.md)和 [S_10](../specs/corsi/S_10_managed-execution.md#experiment-broker-传输与收尾)维护隔离执行与传输边界。服务 403、旧镜像、协议与用量诊断按各自历史批次保留。 |
| Train epoch | [S_08 采样](../specs/corsi/S_08_basic-operators.md#321-train-epoch-采样)和 [S_11 训练装配](../specs/corsi/S_11_recipe-assembly.md#38-train-epoch-训练装配)维护契约。早期随机抽样结果继续使用各自的成员和分母。 |
| 方法或数据条件 | [方法与数据配置分离](F_20261117_1647_corsi-experiment-composition.md)与 [固定集适配](F_20261117_1252_corsi-flashrsi-miniagent-alignment.md)记录后续交付。 [ACE 派生评分](../bugfix/corsi/B_20261113_1423_ace-reflection-grading.md)和 [未知用量诊断](../bugfix/corsi/B_20261113_1459_ace-unknown-usage-diagnostics.md)维护故障证据。 |

<details>
<summary>阅读层与开发工具的独有历史证据</summary>

### 2026-11-11 实验产物导航、资源差异和可比性整理

用户确认前述具体方案并要求开始修改，按 D-20261111-1538-corsi-readable-artifacts 实施（[原方案与批准记录已归档](../designs/archive/D-20261111-1538-corsi-readable-artifacts/design.md)，当前方案由[实验目录与阅读层设计](../designs/active/D-20261109-1053-corsi-readable-experiments/design.md)承接；frontmatter 指向当前维护设计）。沿用原managed layout与input/run/logs及冻结配置身份；只扩展C阅读层，未改A内核、资源权限、Worker可见域或评分。experiment_output保留事实读取和导出，新增experiment_reading负责首页与真实快照diff，experiment_catalog负责有限深度发现和导航/配对，experiment_comparison提取现有配对工具输入检查供工具和导航复用；未新建演进循环。

首页直接显示分数、失败分母、候选数及分项用量，changes.md明确最终修改与拒绝候选；差异从SnapshotStore读取，限制单文件内联尺寸并脱敏，无法读取显式说明。index可从local_runs根生成总入口和批次页，并刷新正式实验阅读页；手工首页保留，批次/单实验分别使用EXPERIMENTS.md/EXPERIMENT.md。未知目录仅链接，现存XML标作开发报告不移动；pytest默认JUnit写.cache/validation/pytest.xml。

比较只在同批次同benchmark下基线/演进各唯一时尝试，核验真实成员、模型/预算配置、初始资源/归档快照、最终所选完整Sealed、实际Task模型与执行模式；不满足则列出原因，无差值。支持失败计零分的固定分母，差值明确是单次观察。冻结迁移仍需源身份显式核验，不自动混入常规演进收益。历史源、镜像与恢复输入原位保留，README 集中说明日常用法。定向回归45通过，Docker及目录范围2通过，实际默认JUnit子进程1通过（有重叠不累计）；现有49实验重建，无读取错误，6组配对中5通过、1因未运行不可比。18,785个input/run文件前后SHA256一致，6手工页和12根XML保留，111生成页470本地链接有效。正式镜像CLI index确认0模型调用；按jw-review核对本次写入/权限/选择边界未见未修复项，未冒称全仓检视或用户验收。

### 2026-11-12 评分口径与阅读层修正

用户要求指标对齐落实到代码。核对本地FlashRSI的QABenchmark、HotpotQA和MuSiQue构造器，以及verify_flashrsi_baseline.native_benchmark实际采用的模式：context继承exact_match；HotpotQA仅fullwiki改joint_f1，MuSiQue仅answer_support改answer_f1。因此此前按README概览将主表MuSiQue数字直接当作Answer F1、将HotpotQA主表直接视作Joint F1的口头比较依据不足，撤回该推断。主表逐格具体模式仍未确认，不以示例/默认模式替代完整主表证据。

experiment_reading.score_protocol集中解释冻结评分协议，读取注册primary_metric作为报告取值，标注Accuracy/Hard/EM及答案F1；experiment_catalog.compare复用同一指标键并在机器结果中声明primary_metric/primary_label。正常完成仅表示可评分执行数；首页和批次页明确区别于答对数，context明确不含支持事实。没有切换评分协议、Gate选择指标或A公共契约，也没有重新运行付费评测；历史input/run、分母、失败、原评分及所选版本均保留。README/S_12同步实际使用口径。

本轮离线回归初次49 passed/1 failed（旧AIME标签断言），更新预期后四项协议展示复验4 passed；集合重叠，不累计为53项。六项本地FlashRSI真实类主指标核验均通过，无跳过。正式镜像corsi-metric-alignment:20261112按原锁构建并安装wheel，agent check为ready=true/model_calls=0；其真实CLI对已完成AIME基线summarize成功，report_error=null/model_calls=0，不借助源码覆盖运行。按jw-review对本轮两处生成代码、配对消费者、旧档案兼容和S_12逐项只读自检，未发现本轮范围内未修复问题；不是第三方检视或全工作区检视。

最终12份实验阅读页及批次页已刷新，model_calls=0/unreadable=[]；五组有效配对核验仍通过，AIME未完成保持不可比。17,531个input/run文件前后SHA256完全一致。未重跑模型、未提交或推送。

### 2026-11-12：日志与阅读入口修订实施

延续同一 D-20261111-1538-corsi-readable-artifacts，经用户明确同意后实施。参考 FlashRSI runner/_run_summary 的 finally 汇总及 RSIHub run_summary/report/agent_launcher 的终态／详情分层；复用现有 Archive、SnapshotStore 和 runtime.log，不增加 A 内核循环或 Worker 可见反馈。

新增 experiment_progress 作为只读诊断观察器：阶段和评测提示走 stderr 及原阶段文件，纯 JSON stdout 不变；续跑和多次采样不伪造完成比例。输出失败、损坏日志和线程启动失败不改变执行。SecretStream 与可信进度分别加锁写入，避免插入文字拆断流式凭据。HTTP 原因按当前调用及失败评测／任务过滤，白名单披露，不输出服务正文；历史 403 不覆盖新配置错误。

README／EXPERIMENT.md 是唯一完整正文，reports/summary.md 保留为短兼容入口；按基线、演进、迁移分别显示。纯基线不新建空修改页，候选／失败 CSV 有记录才新建；旧路径保留并刷新表头，不删除历史档案。提前停止明确无最终成绩，pending 候选标为运行已停止；分母、未开始和失败不混淆。迁移页显示来源与源实际修改。公共返回字段和原始运行归档不变。

初次完整回归 56 通过、1 个测试辅助阶段名兼容失败；修复后相关 32 项全部通过，新增旧诊断误归因与候选原因可读性回归。公共 CLI 的 mock HTTP 正常／失败、恢复、Sealed-only、JSON 和文本结果卡集成验证通过；已安装 wheel 的离线准备／刷新通过，模型调用 0。正式构建为独立 corsi-readable-output:validation，不替换默认镜像；本轮不付费、不提交、不运行格式化／静态检查。不把历史测试通过替代新版验证。

阅读层补充回归 12 项通过，与 32 项专项共 44 项后续验证。五个实际旧实验（完成基线、完成演进、两种提前停止和冻结迁移）的派生页已离线刷新，5943 个 input/run 文件的路径集合及逐文件 SHA256 前后一致，模型调用为 0。README、原始成绩和恢复档案分工已核对；手工首页兼容由既有已通过回归覆盖。本次限定范围自检没有未解决阻断项，不等于全仓检视或用户最终验收；设计保持 active，未提交。

### 阅读层离线核验工具与开发产物

以下整理既有工具的实现边界；历史测试结果仍以各日期记录为准，本次文档迁移没有重新执行这些测试。

tools/verify_experiment_pair.py不是新Runner或corsi子命令。以--baseline/--candidate读取正式实验目录，校验初始资源、模型/预算/算子/评分配置及逐集合成员；--source-run复用既有selected_resources和SnapshotStore校验baseline对应源初始、target对应源selected完整文件/执行权限、来源及Task身份。源后继与目标新根可有不同快照ID。--require-complete接受attempt_limit和独立评测evaluation_only两种正常终态，要求一次完整的所选版本Sealed；冻结目标不允许Train或候选/Worker。仅最终评测的冻结迁移使用experiment evaluate，不运行目标Gate；同条件既有目标基线的Sealed可复用，来源演进历史用量与目标评测分别保留，不因迁移多次重复累计源成本。

可选--flashrsi读取明确本地checkout，复用verify_flashrsi_baseline的任务/参考grader转换，逐次复算已保存答案，失败保留零分。不调用模型、不下载数据、不写input/run；CLI只发布candidate/reports/pair-audit.json，成功/失败均显式报告并返回0/1。报告包含Sealed分母/失败、现有分组成本及源历史用量（与目标评测分开），不推断稳定收益。该工具替代逐批复制的配对/迁移/重评分脚本，不自动生成配置或修改候选。

pytest默认JUnit输出为.cache/validation/pytest.xml，显式--junitxml仍可覆盖。既有local_runs XML只在导航标为开发测试报告，不自动移动历史证据。日常命令与用途集中README。

</details>

<details>
<summary>Compose、服务与训练调度的历史证据</summary>

### 2026-11-11 模型名统一从根.env读取

用户明确要求模型名写在.env，不在命令行重复。本次只对白名单MODEL_NAME/WORKER_MODEL_NAME更新为现有实验已批准的DeepSeek-V4.1-Flash-1017，非模型字段逐行比较保持不变，不打印文件或凭据；这是本轮明确授权的局部修改，不扩展为任意修改根.env。根.env仍被Git忽略、未暂存或提交。

移除corsi-native的MODEL_NAME硬编码覆盖，README三个命令去掉--env模型参数，短段说明Task/Worker角色及统一配置位置。复用既有uv --env-file只读secret入口，不新增.env解析代码或改变YAML协议。corsi-dev中实测uv能加载两个批准模型，Compose native profile展开确认两服务均无模型覆盖；实际Compose agent check返回ready=true、model_calls=0。S_15 同步更新。

### 2026-11-12 Compose实际入口兼容修复

用户按README运行报Unknown or invalid experiment fields。核对实际服务后发现corsi-corsi:latest仍是11月10日旧安装包，未支持evolution字段；此前只更新验证镜像未同步默认Compose镜像。断网只读当前YAML在旧安装包复现。执行docker compose build corsi更新默认镜像后，同一Compose/uv入口plan和offline prepare均通过，32/16/32、零候选、model_calls=0；不占用用户正式输出目录、未重新付费运行，未放宽配置验证或改A。

README补充本机直接运行、镜像/服务/容器名、交互进入/退出与docker exec、/work持久化、build不更新现有容器、旧镜像错误排查等使用约定。原独立固定实验镜像和常驻corsi-dev、历史记录保留；旧默认标签已替换，其旧manifest不再能按原ID inspect，未执行镜像清理。根.env只由既有入口只读加载；未修改生产代码、依赖或YAML，未格式化/静态检查/提交推送。

### 2026-11-12 用户真实基线服务拒绝定位

用户首次实际基线遇Shared evaluation facility failed。底层首题错误为TrustedModelGateway: Model HTTP 403，configuration；实际账本模型DeepSeek-V4.1-Flash，与已验证DeepSeek-V4.1-Flash-1017不同。Gate16题中1失败、15未启动、0正常评分，未运行Sealed/Worker，未完成不记最终0分。1已知请求、0已知Token且incomplete_usage=1保留，不伪装完整或免费。

只读定位未追加模型请求，未修改用户禁止编辑的根.env。要求用户核对模型名与服务授权；更换实际模型用新基线目录，保留当前失败记录。403具体服务策略未知，不把名字差异推断成已证明的唯一拒绝原因。README 说明 plan/prepare 的零模型调用检查无法验证上游权限；未改代码/YAML、放宽保护或提交推送。

随后用户授权双模型实测：2026-11-12 11:46（UTC+08）在同一进程、相同当前地址/凭据/短文本参数下各请求一次，DeepSeek-V4.1-Flash-1017返回200/有效choices/stop/36 Token，DeepSeek-V4.1-Flash返回403。无benchmark题目、重试或.env修改；证明仅限当前服务授权下两个名称的可调用性，不声称全局下线。该次核验的用量与原实验分开统计。

### 2026-11-12 纯基线使用说明修正

用户指出源任务基线run --audit-final会多跑Gate。本轮将README两条源baseline改用既有experiment evaluate，演进仍run --audit-final；Compose默认HotpotQA基线也改evaluate，corsi-native删除重复command并继承。实际Compose启用native profile展开核验两服务均evaluate、无audit-final。既有基线Sealed有效不重跑，旧目录保留原模式，未执行模型或修改运行事实。

独立配对工具已支持正常evaluation_only/attempt_limit终态，源对比用该工具；导航自动比较仍要求相同模式，README明示限制，没有擅自改C比较契约或A内核。S_15 同步更新。此轮只改使用说明和Compose默认命令，未改实验参数/Python/镜像/.env，不格式化/静态检查或提交推送。

### 2026-11-12：Train按epoch完整遍历

用户要求正式六项 YAML 改为完整 Train epoch 遍历，以替代独立随机采样。实施使用原 attempt 身份与 RolloutPlan，保留 A 内核、接口和已提交阶段恢复机制；配对核验与阅读层随训练计划同步。当前字段、默认值、派生公式与恢复契约统一见 [S_11 §3.8](../specs/corsi/S_11_recipe-assembly.md#38-train-epoch-训练装配)，完成统计见[阅读层设计](../designs/active/D-20261109-1053-corsi-readable-experiments/design.md#34-指标用量与训练覆盖)。本次未修改此前用户暂缓的重复配置布局。

首轮50项通过；最终参数防错及正式配置回归51项通过（4.54s）。公共Runner及相关回归69 passed / 8 skipped（208.35s），其中实际5题、2epoch、batch2运行6批，每轮2/2/1且Train互异无Gate/Sealed混入，最终只audit所选版本，resume无新增评测／用量。8项参考协议测试未设置FLASHRSI_SOURCE，不计通过。无源码覆盖的正式wheel离线准备32/16/32及恢复通过，model_calls=0。独立镜像corsi-epoch-training:validation构建，默认镜像及运行中的用户实验未替换。只有训练组织与FlashRSI epoch逻辑对齐，非SkillOpt算法／主表复现；没有新付费模型收益结论。

限定范围自检覆盖配置冻结重载、尾批、跨epoch、负参数、提前停止、恢复及基线／迁移禁用，没有未解决阻断项；不是全仓检视或用户最终验收。README和S_12/S_15已同步；不提交／推送、不运行格式化／静态检查。

</details>

<details>
<summary>方法接线、后续研究配置与独立验证</summary>

### 2026-11-13：现有方法的 C YAML 适配

依据 D-20261112-1950-corsi-yaml-native-methods，C 新增 native_methods 配置装配与能力适配，直接使用 A/B 已有 GEPA、ACE、OPRO、AHE 算子及搜索流程。没有修改 kernel、frozen、substrate、library、依赖文件或根 .env；默认组件演进入口保留。

SearchQA methods 目录提供四组演进/基线 YAML，search 控制各自预算，training:null 禁用原组件训练日程。前三种方法只开放 prompts/system.md；AHE 复用现有多资源 Surface、ResourceGuard、编辑预算与 manifest 检查。OPRO 历史接口只接受可比 Train proposals，拒绝 evaluation 等其他查询；诊断必须来自当前父版本 Train。外部 AHE 缺少可执行文件时在模型调用前失败并生成可读报告，未知外部用量仍显示不完整。

完成终态识别、最终审计、比较页及冻结导出适配，算法正常结束与通用预算耗尽分开处理。Linux Docker 离线回归 168 passed / 9 skipped（177 collected），端到端 5 passed，覆盖三种方法的文件修改/基线配对/恢复、GEPA 冻结迁移、AHE 外部编辑和缺依赖失败；没有付费模型调用。真实外部 Agent 服务尚未验收。
#### 2026-11-13：Target 指令文件声明

用户明确要求参考 FlashRSI 的 Target 声明方式，修正 C 的指令路径硬编码。本次局部替代上节“前三种方法固定 system.md”的实现方式，实际 MiniAgent 默认范围不变。Harness 注册声明 instruction_file；最终配置合并后才核验 GEPA/ACE/OPRO 模块唯一文件与声明一致、且属于 prompt 组件。Recipe 的 Surface、诊断/修改对象、OPRO 历史路径和所需入口由声明生成。AHE 搜索及 A/B 公共契约不改。

准备阶段要求声明文件存在、非空 UTF-8，并与 MiniAgent agent.yaml 实际选择一致。执行适配器改为校验实际选择的系统指令，不固定要求 system.md。没有开放多文件/Skill/工具权限，也没有为路径新增模型参数。旧冻结 Recipe 的对象路径不重写；当前付费实验及后续队列继续使用已构建的 live 镜像，未替换其标签或输入。

验收使用替代文件 prompts/alternate.md 且彻底移除 system.md，通过公共实验入口验证生成修改、选择、Sealed、恢复和 GEPA 冻结迁移；配置和历史边界另有测试。未运行格式化、静态检查或新增付费调用，未提交/推送。
验证结果：首组105 passed / 8因参考源码缺失跳过；最终复核54 passed / 38 subtests passed，包含5项端到端流程。最终独立安装包离线prepare及resume均为零模型调用成功。自检覆盖上述C调用链，无阻断发现，不代表全仓检视。

#### 2026-11-13：跨方法共用基线

用户明确授权共用SearchQA baseline并取消重复评测。删除methods下四个*-baseline.yaml，只保留四方法演进配置，README统一使用searchqa/baseline.yaml。局部替代此前“一方法一基线”的配置组织，旧结果和历史验证事实不删除。配对检查保留Task/评分/初始资源/成员/种子一致性，允许Worker、搜索策略/算子、训练计划和演进预算不同；比较页允许独立零演进基线配完整演进，并将同组唯一基线逐个与多个方法比较，不在多份基线中自动择优。

本批复用既有gepa-baseline作为公共基线，停止进行中的ace-baseline，不启动opro-baseline。中断结果保留以核算已消耗用量，不能充当有效最终成绩。本地队列改为只运行ACE/OPRO演进，用同一公共基线核验；不重跑GEPA，不更改Task镜像与原始结果。
共享基线验证：主回归87 passed / 1 skipped，最终比较页24 passed / 1 skipped（均因参考源码未挂载跳过）；独立安装包prepare及配对零模型调用通过。旧队列停止，新队列仅运行ACE/OPRO演进。自检覆盖配置、配对检查、比较页及批次调用关系，无A/B改动、无阻断发现，不代表全仓检视。

#### 2026-11-13：AHE 内置 MiniAgent 编辑 Worker

用户明确选择参考FlashRSI的内置MiniAgent作为编辑Worker。本次在C适配已有AHE和原生Agent编辑接口，不修改A/B内核、AHE算子/协议或依赖；局部替代此前AHE默认workswarm的配置选择。YAML默认backend=miniagent、max_turns=30、agent_timeout=1200；沿用agent.worker的模型/凭据/单次输出配置，编辑独立轮数预算，诊断仍单轮。外部后端显式选择仍保留，切换后端时原子替换后端配置。

C新增AHEMiniAgentClient以保持诊断预算并放宽编辑轮数；MiniAgentHarnessMutate复用A的交付规则和manifest解析，通过已有ModelCalls计量，原生Worker工作区文件工具完成实际编辑。NativeAgentClient移除仅system.md的edit限制，接受精确现有文件列表，并返回原生编辑终态文字；暂存层继续拒绝越权、增加/删除文件。所有返回文件/manifest/编辑预算检查完成后才导入CandidateWorkspace，不执行候选代码、任意shell或向Worker开放Gate/Sealed。JSON日志不复制二进制文件字节，实际差异由快照留证。没有额外agentic-usage收据，避免对已计量ModelCalls重复计数。

模型/计量不完整明确失败；无变化或无效manifest沿用AHE的declined记录，不把无效改动导入。README集中说明配置、能力及边界。首轮测试暴露记录文件bytes不适用于JSON artifact，改为文件走候选工作区、日志仅记录调用与用量后重跑通过。没有启动新的付费实验、改已有批次或提交/推送。
AHE内置编辑验证：主回归87 passed / 1旧外部测试夹具失败，修正夹具的command必需参数后单项补验1 passed；保留原始失败收据，生产代码不因该夹具补验改变。客户端/权限复核69 passed / 2 subtests passed，独立安装包离线prepare零模型调用通过。真实服务工具调用效果尚未验收，未启动新付费实验。

#### 2026-11-13：ACE 多轮反思评分适配

用户要求补齐已授权ACE链路的适配与回归。原单轮离线场景遗漏反思重答，真实Train首次重答在C评分器因派生content_id被拒绝；修复详见B_20261113_1423_ace-reflection-grading。C新增私有原题映射和严格派生验证的评分包装，不改A/B或原评分实现。三轮反思的公共入口验证4次真实派生重答正常评分，完成更新、Sealed、配对与恢复；六项正式评分协议在派生前后保持一致，非法派生和私有篡改fatal，Worker哨兵隔离有效。

原ace归档及成本保留，不能改写冻结评分器/失败事实后伪装恢复；新ace-fixed保持32/16/32、原Task镜像与模型配置、同评分及共享基线。新队列先核验已完成GEPA，再运行ace-fixed，核验通过后才OPRO，不重跑基线。未格式化、静态检查、提交或推送。
ACE反思验证：三轮端到端及边界首轮重跑14 passed；扩展79 passed / 1配置夹具失败，补齐夹具benchmark后最终46 passed。安装包真实缓存80题准备/初始化零调用通过。保留失败收据；未修改A/B或历史失败事实。

### 上游流式传输修复

Task 与 Worker 复用 C 可信网关聚合 SSE，保留完整响应接口及严格用量验证，不修改 A/B。公共 YAML 默认启用 upstream_stream，Task 要求可信网关。修复与验证续写 B_20261113_1459_ace-unknown-usage-diagnostics；真实 ACE 冒烟已完成资源修改与最终评分，正式恢复采用一份同传输配置共享基线。


2026-11-16收尾：恢复批次ACE暴露Task退出时可信请求尚未结算的竞态，OPRO确认达到整轮6小时期限。C增加30秒只收账不收答案的有界结算，原错误与未知计量保护保留；仅OPRO总期限改24小时，原题量与搜索步数不变。修复记录见 B_20261113_1459_ace-unknown-usage-diagnostics；无A/B变更或真实模型重跑。

### HotpotQA 方法实验扩展（2026-11-16）

用户授权沿用SearchQA的方法实验思路验证HotpotQA。仅新增experiments/hotpotqa/methods/下GEPA、ACE、OPRO、AHE四个YAML，逐项继承本任务evolution.yaml，方法参数与SearchQA对应项一致，避免继承SearchQA题库或新增方法专用baseline。仍32/16/32、seed42、hotpot_answer_em_f1，不包含支持事实Joint评分。无算法内核、A/B、依赖或公共契约变更；不需要新增设计，沿已有D-20261112-1950-corsi-yaml-native-methods适配。

原HotpotQA基线使用旧传输配置且有未知用量，本批需一份同条件新共享基线，只评初始资源Sealed，四方法复用；不为每个方法重复基线。GEPA/ACE/OPRO仍仅Target声明的指令文件，AHE沿用六文件范围及内置MiniAgent编辑Worker，Worker仅Train，最终只评选中版本Sealed。

扩展tests/test_native_methods.py的公开YAML装配与OPRO预算用例至两个benchmark；Linux锁定依赖回归81 passed（1.66s），收据.cache/validation/hotpot-methods-20261116.xml。所有方法输入与共享基线在付费运行前完成离线配对，model_calls=0。只读缓存准备，无数据下载。

本批目录local_runs/20261116-hotpotqa-native-methods，控制器复用corsi-settlement-fix:live，Task固定corsi-native-methods:live。顺序为离线准备/输入核验→真实ACE 2/1/1冒烟→共享基线→最多两项并发的方法→选中版本Sealed及完整配对。既有SearchQA OPRO不受影响；失败及未知用量保留，不自动重试或跳题，不以分数提升为验收条件。本文记录配置接入与启动，不宣称方法效果，真实终态以各项报告和批次状态为准。README集中使用说明，未提交。

### 新方法冻结迁移配置与分批执行（2026-11-16）

用户授权补齐成果汇报的三条方法迁移路线，并明确未结束源、仍选中初始版本的源只生成配置不执行。新增四方法×三路线12个公共YAML，继承已有迁移模板；GEPA/ACE/OPRO声明prompt迁移，AHE声明全部五类资源，均零演进、仅目标Sealed32。新增MuSiQue模板显式保持与当前HotpotQA源默认Task镜像一致，不继承旧MuSiQue镜像。扩展test_experiment_config.py核对目标评分、成员规模、零搜索、资源范围及源Task预算配置，无A/B或公共契约修改。

本批local_runs/20261116-method-transfers在离线规划时捕获资格：SearchQA ACE/AHE→NQ/TriviaQA四项可运行；GEPA三项和HotpotQA ACE→MuSiQue四项因初始版本不重复运行；OPRO三项和HotpotQA AHE→MuSiQue四项只配置、不因前置后来结束自动启动。冻结源路径和Task配置完整保存，旧GEPA缺省流式字段不被新默认覆盖。初始资源相同的ACE/AHE共用NQ与TriviaQA各一份匹配目标基线；MuSiQue无就绪源，不启动新基线。

现有CLI及配对工具完成离线资源/Task/成员/来源核验，1题真实NQ冒烟通过后顺序执行就绪任务，减少与既有源实验争用。结果健康且配对通过后自动更新本批状态/README、用户移至local_runs的阶段成果汇报和开发记录；未运行项明确区分“同基线†”与“待源实验”，不伪填迁移测量。汇报统一初始Harness参照与严格匹配基线配对变化分别记录，源历史演进成本不重复计入。

Linux锁定依赖回归74 passed/8参考源码条件跳过，164.90s；补充源Task一致性后12模板用例通过，0.78s。收据.cache/validation/method-transfer-20261116.xml、method-transfer-configs-20261116.xml。README 补充方法迁移入口。不改算法、依赖、根.env、总体设计或figures，未提交。

</details>

<details>
<summary>清理、合并及仓外验证的原始记录</summary>

### 2026-11-12 冗余清理

用户授权删除冗余。按当前调用/注册/测试盘点后，删除旧六项批次的两个临时prepare.py/run.py调度脚本（正式CLI/YAML复现不依赖它们），移除报告模块两个未用导入，旧Prompt迁移复用selected_resources校验/导出而不二次读取报告和快照；批次阅读页与比较复用同一次公开报告读取，公开summarize/index形状和Archive权威不变。仍有历史恢复、公开策略/fixture用途的SkillOpt/bounded/native兼容分支和独立参考评分工具保留；不删除正式配置、数据缓存或实验结果，不改变A契约。

49项针对性回归通过（260.35秒），含读取次数、同一事实前缀、输入不变、旧provenance及拒绝边界，证据.cache/validation/code-cleanup.xml。独立清理安装包构建及断网index通过，model_calls=0；用户已有评测在运行，默认corsi-corsi:latest及其容器未更新，不在同一实验中途更换Task镜像。用户整组实验后build默认镜像才应用源码清理。S_12 同步更新。本轮只读自检通过，不代表整个既有未提交工作区全量审查；未改.env/依赖/总体规划/figures，未付费调用、格式化/静态检查、提交或推送。

### 2026-11-12：提交前内部去重

迁移／报告直接复用component_for，移除透明resource包装；配对工具复用已有require，删除同义实现。仍在使用的旧算子／兼容策略及用户暂缓的配置布局保持。修正配对测试夹具的固定3次候选和sample_size旧预期，生产完整epoch限制不变。回归149项通过、1项旧断言失败；修复后整份配对12项补验通过，含原失败项。正式独立镜像构建／agent check通过，0模型调用。限定范围检视无未解决阻断项，不代表全仓审计；未暂存／提交／推送。

### 2026-11-12：远程整合验证

用户授权拉取检查并推送。整合远程通用算子／CANNBench更新与本地演进，保留qa+cannbench依赖并重建锁和52份文档索引。A核心／library／本地演进及远程方法集成回归784项通过；唯一失败为远程新增5条专用注册后遗留的3条旧测试预期，改为核验完整条目集合后registry31项补验通过。未改变生产注册或Worker边界。Windows的12个冒号结果路径仅本机稀疏不检出，索引blob与远程一致。未付费、未格式化／静态检查，不强推。

### 提交前冗余检视与小范围清理（2026-11-16）

用户要求检查冗余，准备向新远程提交。检视基准HEAD=da54c35、分支co-rsi-architecture，范围包含本轮C侧未提交代码、未跟踪适配/测试、实验YAML及关联README/D/F/B/S。未发现需要删去的第二套演进内核；scenarios/native_methods负责配置装配，adapters/operators/native_methods通过既有library算子执行，职责不同。ACE派生Train评分、AHE内置编辑Worker及流式结算均有真实调用链和回归依据，不按调试残留删除。四算法×任务/迁移的YAML保留独立入口，不再增加继承层级。

检视转jw-dev后清理：model_gateway.py的非200响应已在前面记录并返回，删除后续不可达HTTP错误返回和重复条件；SSE已得到解析对象，避免再反序列化自己生成的JSON；保留响应大小、终态、用量、安全错误回执及预算规则。独立参考评分测试改为沿用FLASHRSI_SOURCE（保留/flashrsi兼容默认），避免与其他参考测试使用不同目录而误跳过。两项新增Docker集成测试按自身trace中的容器名称检查Task、代理和网络GET均404，不再要求整个daemon前后集合静止，可与既有实验并行验证。其余旧专用隔离测试仍要求干净测试daemon，本轮未扩大重构范围。

正式Linux/uv.lock离线回归215 passed/1参考路径条件跳过，298.95秒，收据.cache/validation/prepublish-20261116.xml；修正参考目录后，真实CLI/四算法编辑与恢复/冻结迁移/报告发布/Docker隔离/独立参考评分共16 passed，497.19秒，收据prepublish-integration-20261116.xml。容器归属断言修改后的两项另行复核2 passed、9.38秒，收据prepublish-owned-cleanup-20261116.xml。所有模型为本地HTTP假服务，无真实模型费用；不安装新依赖或修改锁文件，不运行格式化/静态检查。

正式framework镜像构建corsi-prepublish:validation通过，预检model_calls=0、ready=true；独立标签不替换当前实验镜像。A/B（kernel、frozen、substrate、library）、pyproject.toml、uv.lock与根.env无本轮改动，正在运行的源与迁移批次不停止、不重启。

提交文件管理：用户明确两份手写文档不保留在本次提交，local_runs仍整体忽略，不增加例外；原项目根C_开发与验证记录.md删除纳入候选，本地移入local_runs的开发记录和成果汇报不提交，也不删除正在被调度器更新的本地文件。实验原始数据、缓存、运行脚本/回执、模型凭据、第三方检出仍不入Git。当前仅有旧origin，新远程地址待用户提供；无暂存、提交、推送或remote修改。

已知限制保留：10次可信模型调用预算与运行时第11次forced_answer收尾可能冲突，先前HotpotQA个别失败已归档；本轮不借冗余清理放宽预算或更改初始资源，以免改变正在比较的实验条件。建议提交按一版C侧功能、配置、测试、README和关联受管文档收束，目标远程与具体提交计划需用户确认。

### 2026-11-16：新远程整合与兼容边界

用户授权拉取 https://gitcode.com/Agent_RSI/CO-RSI，新增 corsi remote，保留原 origin。HEAD 从 da54c35 快进至 65faa3d（14 个提交），未创建新提交或推送。本地未提交改动备份在 pre-corsi-remote-integration-20261116 stash，恢复后保留备份。历史 Windows 冒号路径继续稀疏排除；对应 Git 命令仅临时关闭 protectNTFS，不改变持久配置。

experiment_run 同时保留远程单次 doctor/normalize/_open_run，以及本地 AHE 依赖预检、方法终态和最终报告发布顺序；F/S 保留两侧有效内容，索引重新生成。C 侧流式网关保留严格未知用量保护，并增加 stdout 审计。公共 substrate 网关不修改；测试分别覆盖其 usage_unknown 警告策略与 C 的严格策略。合成数据夹具显式声明生成 split、空源 manifest 和测试模型变量，继续经过正式自检。

尚未完成：远程 MiniAgentAdapter 的 container_image 路径改为 substrate.sandbox.miniagent.run_task，该 Broker 路径不传 upstream_stream，公共网关不支持 SSE 聚合，Task 结束后没有本地 30 秒结算。旧 _container.execute 中的修复无法覆盖新路径。算法离线回归不证明正式容器兼容。保持 Broker 权限边界，不回退直连 Docker、不修改 A/B；需用户确认公共网关与 Broker 的最小扩展，或交底座维护者完成。README 已标注限制，未启动新付费实验、替换运行镜像或修改根 .env。
验证收尾：Linux + uv.lock 离线定向检查 remote-merge-recheck-20261116.xml 为 149 passed / 5 failed；5 项失败定位到本地 Target 测试仍使用 Broker 占位地址。测试 LocalTarget 显式按本地模式读取模型配置后，remote-merge-native-final-20261116.xml 为 5 passed / 1 failed；剩余为 AHE 对新计量契约的旧断言。远程现在记录确定性评分 metering=none，其三条记录贡献 unmetered、incomplete_usage 和 unknown_call_counts；测试保留全部事实，明确真实 Task+Worker 的五次模型调用已知，remote-merge-ahe-recheck-20261116.xml 单项补验 1 passed。独立 remote-merge-upstream-20261116.xml 为 99 passed，覆盖远程执行、进程、期限、沙箱与计量。共覆盖 154 项 C 定向用例及 99 项远程用例，失败收据原样保留；不是一次全仓测试通过。未挂载模型凭据、未付费、未格式化或静态检查。

用户随后明确要求仅修改 C 进行适配、不要修改 A/B。后续方向因此替代前段“请求修改公共网关/Broker”的建议：利用 Broker 的 engine 注入和既有 HTTP handler/生命周期，在 C 侧装配流式网关及异步结算；公共客户端单请求上限 15 秒，不能在单次请求阻塞 30 秒。需要先确认 C 侧服务装配/恢复设计，不能静默回退旧容器执行器。另需在 C 阅读层区分确定性评分 metering=none 与真实模型未知计量，底层事实与保护不能删除或伪造。当前只提出方案、尚未实现该适配，README 的正式容器兼容提醒继续有效。分支已跟踪 corsi/co-rsi-architecture，原 origin 保留。

### 2026-11-16：C Broker 适配完成

用户重新授权解决合并遗留项直到完成适配，边界仍是 C 侧修改、A/B 原样。实际实现与取消/结算、配置许可、报告解释的决策续写 B_20261113_1459_ace-unknown-usage-diagnostics，替代此前“暂不扩展”的当前状态；历史失败收据与旧结论的发生事实保留。

本次新增 C Broker 服务装配、MiniAgent 传输桥、config/broker.yaml 与解释视图，主 Compose 自动接入 Broker 与只读鉴权卷；没有第二套演进循环。公共 Runner、候选、快照、权限、选择与 Sealed 机制不改。README 主线命令统一为 corsi，注明新的镜像需重新构建、Broker 需在无旧实验时重建、旧冻结 run 不原地迁移。

正式 Linux/uv.lock 综合离线回归 288 passed（891.01 秒，零跳过），broker-adapter-regression-20261116.xml；最终容器与边界补验 30 passed（312.62 秒），broker-adapter-boundaries-20261116.xml。覆盖流式、部分/最终 usage、过滤、超额调用、缺用量、取消、软超时与硬截止时间、父执行器清理、恢复结算期限、实际 Prompt/Skill/代码/工具定义/工具实现/Agent 配置加载，以及公共 baseline→GEPA→评分→恢复→冻结迁移。全部模型为本地 HTTP 替身。原有 Docker 测试由新 Broker 夹具接管，修复旧守护进程全局断言与来源前缀兼容；短时限在启动阶段耗尽且可信审计为空时确认零调用，不强行伪造未知用量。

保留首轮失败记录：broker-adapter-final-20261116.xml 中两项硬时限夹具设置短于容器启动，尚未发起模型调用；放宽测试启动窗口并让模型响应更晚后，最终真实 kill/结算路径补验通过。broker-existing-docker-20261116.xml 的旧零调用断言和错误来源前缀已修正，再跑全部相关用例通过，不以跳过失败代替验收。

最终独立安装包 corsi-broker-adapter:validation 构建成功，实际镜像身份 sha256:c1cb3babe7f69f6d1a4d35bccbc7225a74c6bc3e513ea35905a8770496b3a25b。独立 Compose 项目 corsi-bridge-acceptance-c30250d1 通过：主线 CLI 自动启动 Broker、生成鉴权密钥、实际 SearchQA 单题 Sealed 评分、已知 1 调用/6 Token、模型未知用量与未知调用数均 0；缺合成模型价格仍如实显示，未伪报免费。Task 归档记录真实 image_id、mounts=0、model_only_network=true、removed=true。验收项目及自身卷已清理，用户已有容器、镜像标签和旧实验记录不动。收据 .cache/validation/compose-broker-acceptance-c30250d1/receipt.json。

自检覆盖上述 C 接入、现有 A/B 约束回归和文档命令，无剩余阻断适配问题；不代表全仓检视或新的 DeepSeek 付费验收。kernel/frozen/substrate/library、pyproject.toml/uv.lock 与 HEAD 无额外差异，未修改根 .env、总体规划和 figures，未运行格式化或静态检查、未提交或推送。

### 2026-11-16：本地提交前复查与冗余清理

基准HEAD=65faa3d6b452a6c5d628d4091f7b7a61ae52502d，范围为本轮全部未提交C代码、YAML、README、测试及关联D/F/B/S；无暂存项。先按jw-review只读盘点，再转jw-dev处理明确局部问题，未扩大算法/资源契约。继续保持A/B、依赖锁、根.env及总体规划/figures不改。

实际清理：agents/miniagent/_container.py 只保留容器内main，删除正式路径已无调用的直连Docker请求、资源打包、旧Task/代理/网络启动、SIGTERM处理和旧结算/清理实现，相对HEAD减少约253行。原test_gateway_settlement.py只测旧路径，移除其重复测试；私有资源/凭据隔离验证改为捕获实际broker_target payload，清理、真实迟到计量与失败保留由现有Broker单元/真实Docker回归承接。model_proxy.py仍被独立FlashRSI对齐验证工具作为逐字节参考资产使用，保留其来源与许可证，不当作无用代码删除。scenarios/native_methods与adapters/operators/native_methods分别负责配置装配和算子适配，有不同消费者，不合并成另一演进内核；每任务/方法YAML保留独立入口，不增加继承层。

修复P1：ExperimentClient原先把接近deadline的running回复交回公共execute循环，客户端可能先检查到期而抛错，尚未取回Broker停止后的终态/用量。C改为在原execute的finally清理框架内本地轮询短HTTP请求直到终态，使用原deadline加有界结算的单调时钟护栏，取消持续检查，退出后清理每次调用临时状态；不改Task deadline，不接受迟到答案，不重试模型。回归重现running回复跨越时限的情况，并验证真实容器kill、已知/未知结算、固定deadline、清理。

修复P2：experiment_usage与evolution_output原先各自读取更新的Archive，可能把主报告序号之后的新评分记录扣到旧报告用量上，误消除真实模型未知计量或导致成本分组不一致。两者统一使用committed_facts，限制在主报告sequence内；回归证明新增评分记录不能掩盖旧报告中的模型漏账。原权威usage、价格、评分和预算事实不改。

配置防错：OPRO score_threshold拒绝NaN/正负无穷；Broker配置复用公共fields/integer/number/text校验，拒绝未知字段、空镜像许可、布尔/非正整型预算和非有限超时。测试覆盖公用broker.yaml的正常运行时引用与错误配置在读取凭据前被拒绝。

验证证据：precommit-review-20261116.xml为195 passed/3 failed（仅新增OPRO断言要求内部错误文字，而CLI有意统一为Invalid experiment YAML）；修正测试为分别验证公共配置拒绝与内部有限性检查，不改变CLI错误脱敏。precommit-docker-20261116.xml为74 passed/1 failed，揭示上述实际deadline竞态及冷启动时序；修复C客户端，并令硬时限测试在模型请求确已开始后推进独立Broker时钟，不改持久deadline、不再依赖镜像冷启动耗时。最终precommit-boundaries-20261116.xml为62 passed，116.32秒；最终生命周期收尾precommit-final-check-20261116.xml为21 passed，1.74秒，均无跳过，失败收据原样保留。独立Windows宿主挂载MuSiQue 32/16/32 prepare复核成功，model_calls=0；此前目录发布权限问题未在该复核中重现，失败旧目录不改写。独立最终镜像corsi-precommit-final:20261116构建/预检通过，ready=true、model_calls=0。

自检覆盖方法装配、Train可见域、资源权限/manifest、ACE派生评分、Task/Worker计量、终态/配对、Broker入口/旧镜像启动、报告前缀及提交文件管理；未发现剩余阻断本次提交的问题，不代表全仓检视。测试均为本地模型替身，不新开付费实验；已有真实迁移使用冻结镜像，不受源码清理影响。两份手写文档仍整体留在被忽略的local_runs中，不加入Git，保留此前根C记录删除决定；实验/缓存/回执/凭据/第三方检出均不纳入提交。建议一版本地提交收束C方法、配置、Broker、测试、README与关联受管资料，具体提交须用户确认，不自动提交或推送。

#### 2026-11-17：合并远程编排与记录迁移实现

用户要求拉取 GitCode Agent_RSI/CO-RSI 最新代码并合并验证。基线本地 f52b37d，远程 458f922，合并前工作区干净，保留 backup/co-rsi-before-sync-20261117。远程引入统一 orchestrator、Library 算子移动、显式运行记录格式迁移及测试调整；按远程 S_21/S_22 契约，在 C 接线适配，不重新实现编排或修改 A/B 算法行为。

处理 experiment/harness、合成测试夹具、配置配对测试的冲突；保留 Target 指令文件声明、AHE 内置 MiniAgent 编辑器、ACE 派生 Train 评分和 Broker 流式结算。C 方法配置从旧 population/ace/ahe/batch 顶层字段改为 orchestrator.use/config/operators，OPRO 的 score 使用远程 full_train_batch_scorer。Library 诊断、编辑、Guardrail 与 manifest 解析改为当前声明路径；方法终态读取按 orchestrator.use 判断。保持四方法既有 YAML 入口、预算、训练可见性和最终仅选中版本 Sealed。

Windows core.autocrlf 将新检出 Python 源转为 CRLF，导致远程 builtin_compatibility.json 的固定源码摘要不匹配。根 .gitattributes 仅为 CO-RSI/v1_mvp/**/*.py 声明 text eol=lf，现有受管 Python 文件恢复 LF；未运行格式化或静态检查，A/B 与 Library 内容相对远程无额外改动。未放宽迁移身份校验，未迁移或覆写任何用户历史实验。合并后历史旧格式正常恢复需要远程提供的显式迁移机制，不能把源码升级当作自动恢复授权。

验证环境沿用 pyproject.toml/uv.lock，Linux 测试必须安装项目本身，以提供新增 framework_version 所需 distribution metadata；仅 --no-install-project 的测试准备会卸载旧安装包，不能证明新代码失败。首次导入失败及适配过程失败收据保留在 local_runs/20261117-remote-merge-validation。offline-final.xml：278 passed、1 failed（仅报告假档案夹具遗漏 unknown 费用解释）、1 skipped（未挂参考检出）；修正夹具保留原始用量不补零后 final-check.xml：33 passed。docker.xml：28 passed，覆盖新编排经实际 Docker/Broker 的基线、组件演进、冻结迁移、超时结算、权限与资源清理。迁移回归全部通过，含已提交结果/用量/原截止保留、受支持旧记录恢复与篡改拒绝。独立安装包镜像 corsi-remote-merged:20261117（4d53a103f416）构建/零调用预检成功；41份打包 YAML、4条固定迁移摘要、6项 FlashRSI 指标协议独立核验通过，补足未挂参考检出的覆盖。

没有启动付费或完整 benchmark 实验。原模型凭据及历史 local_runs 不变，不复制或输出根 .env；新镜像独立命名，不覆盖原冻结 Task 镜像。测试容器自动删除，镜像保留。合并提交仅包含远程更新、本地已提交 C 功能、必要 C 适配/测试与资料，不推送。

#### 2026-11-17：README 命令与功能验收

用户要求验证 README 功能。生产实现基准为合并提交 2718633，安装包沿用同源码 corsi-remote-merged:20261117；上一节四方法/资源修改/冻结迁移/结算/记录迁移证据仍适用，不为相同版本重复完整实验。补验 doctor 静态/组件/严格/本地模型探测、CLI 输入/取消恢复、阶段期限与预算、计量/价格降级、缓存来源/评分/隐私，以及 README 的直接 Compose 运行链路。没有付费调用。

补充 contracts.xml 为162 passed、4 failed、2 skipped；四个 QA 配置准备夹具只替换了数据构造，却未将同一合成 source manifest 和缓存位置交给真实预检，也未配置假凭据。复用既有 tests.support.experiment_profiles.fixture_source_plan，显式传 dataset_cache=raw.parent 和假 Worker 模型引用，未跳过或弱化预检。qa-final.xml 为44 passed、2 skipped（HotpotQA 无独立 family key 的两项不适用），即补充集合去重后166项通过；sandbox.xml另有3项真实Docker隔离测试通过。首次不完整夹具的失败回执保留。

在独立 Compose 项目中用公开假凭据替换 model-env secret，只连接本地 HTTP/SSE 替身，根 .env 完全不读。21条实际命令通过：doctor、components、strict预期退出1、单次16-token probe；六项默认规模离线prepare；2/2/2基线evaluate、prepare后resume演进及audit、NQ冻结迁移与目标基线、源/迁移两类pair核验、重复resume、summarize与index。六项准备保持README默认counts，33个已有源缓存文件未变且准备零调用；后续14次HTTP全部为本地替身，不作为基准成绩。归档证明基线/迁移只有Sealed，演进使用Gate/Train且最终只评选中根版本；本次替身诊断故意返回无修改，实际资源编辑由前述同版本集成证据覆盖。恢复/阅读命令未新增模型请求。

发现README导航说明已过时：catalog已支持纯基线frozen_evaluation与evolution比较。更新该说明；doctor示例统一为已验证的Compose命令，注明可选--deep需要Linux宿主的Docker CLI，不适用于默认无socket/CLI的调度容器。没有更改生产功能或公共契约；本轮不实测真实上游可用性、不启动完整付费实验，也不安装Docker CLI去扩大默认客户端权限。

12个Broker执行范围全部确认清理，独立Compose服务/网络、本地替身容器和仅本次创建的auth/state卷均删除，原corsi-dev、镜像、历史卷与实验保持。仅README、旧QA测试夹具及受管记录/自动索引有未提交修改，不自动提交或推送。

</details>
