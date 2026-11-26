---
id: D-20261117-2059-corsi-jiuwenswarm-text-profile
title: JiuwenSwarm 文本基准配置对齐与有效提示守卫
slug: corsi-jiuwenswarm-text-profile
status: superseded
stage: archive
author: longyongliu
author_email: longyongliu@huawei.com
created: '2026-11-17'
updated: '2026-11-23'
approved-date: '2026-11-17'
reviewers:
- qa_profile_review
domain: harness
modules:
- src/corsi/agents/jiuwenswarm
- src/corsi/adapters/targets
related:
- D-20261117-1055-corsi-jiuwenswarm-benchmarks
- D-20261117-1528-corsi-experiment-composition
- D-20261106-1015-corsi-agent-integration
scope: C侧对齐公共基线预算和评分，原生可信文本profile及最终模型输入守卫/审计；复用既有Runtime与Broker
type: D
files: []
archived-date: '2026-11-23'
superseded-by: D-20261106-1015-corsi-agent-integration
---

# JiuwenSwarm 文本基准配置对齐与有效提示守卫

> 2026-11-23 维护位置调整。整理前阶段为 active，状态为 in-development。归档保留原方案和当时的评审依据。

- 文本 profile、可信 rail、提示词审计。[后端专有能力](../../active/D-20261106-1015-corsi-agent-integration/design.md#后端专有能力)

## 1. 授权、定位与历史边界

用户在已审计的C可信文本profile方向后明确要求：“可以再检查一下基础的配置是否对齐了呢……另外解决一下你以上提到的问题，如果你觉得没问题了，再开启新的运行”。本记录承接这项修复及验后运行授权；不声称用户逐字评审过后来形成的本文。技术细节按授权范围选择并交独立检视，不重复询问已经明确的修复/运行意愿。

这是对既有Benchmark接入的局部后续设计，不替代原设计的权限、独立评分、计量和冻结迁移约束，不修改总体规划。历史180题结果及原始失败账单保留，不重解释、不覆盖。当前Mini配置已比历史汇报改变预算，新旧成绩变化不能只归因本次profile。

## 2. 已核实问题与目标

两份当前base的公共预算未对齐：Mini Target10轮/11物理调用，Jiuwen3/10；Mini Hotpot/Mu及GEPA使用32768输出Token、600秒、execution720，Jiuwen仍16384/300/420；Jiuwen Worker未显式high。当前Mini sampled Search走text_em_f1，而Jiuwen覆盖为历史skillopt_hard_f1。

固定原生Task实际HTTP显示Jiuwen system10332字符、Mini760；同一自定义system资源只占228字符。无工具能力同时携带文件/shell/SVG/Skill读取/上下文回载等规则。原生llm_call_start的2175字符system在最终build之前记录，漏掉8157字符后置section。未发现公开输入截断、最终答案提取改变、high或16384输出失效；提示影响准确率仍待新条件下验证。

目标是使公共实验条件明确一致，使模型可见的文本profile与无工具能力一致，并在真正模型调用前核验且独立审计最终消息。保留原生执行与动态消息信封，保留Safety/敏感记忆约束、隔离、计量、失败计分和评分原文。

## 3. 约束与决策

- 不修改A/B内核、upstream源码/pin、pyproject/uv.lock，不建立新的执行或演进循环，不在Gateway剥除/改写messages。
- 固定profile代码来自C可信包，部署run-local数据目录，不从Worker可编辑candidate加载；Editable仍为prompts/system.md，Worker仍只读Train。
- 基线Task显式选择qa_text_v1；默认native兼容已有直接调用，Worker ask不因tools=[]自动启用QA规则。
- 当前可比预算以两份当前base为准：Target10/11；通用16384/300/execution420；Hotpot/Mu和GEPA32768/600/execution720；通用Worker32768/600/high，相关演进Worker65536/900。不复制Mini专属Worker实现、工具或未支持的model_api/llm_max_retries字段。
- sampled Search统一历史Hard：给Mini补source=skillopt2000的Hard覆盖，Jiuwen保持；固定数据不受影响。数据、评分保持独立于资源演进。
- profile为格式无关的文本任务策略，不用Sealed逐题反馈编写规则，不硬编码Benchmark/任务ID/参考答案，不承诺质量提升。

## 4. C侧方案

### 4.1 可信UserRail

Adapter接受显式prompt_profile=qa_text_v1。准备独立运行目录后，部署固定rail.py shim及extensions_config.json，通过既有RailManager/register_rail加载。manifest冻结profile版本、可信扩展/代码摘要、自定义instructions摘要及原始公开输入摘要。入口预检manifest和固定文件，保持统一deadline。

UserRail在最后的before_model_call阶段使用公开SystemPromptBuilder接口按明确清单构造有效sections：保留Jiuwen身份、可编辑Agent Instructions一次、原Safety、memory_forbidden；清理通用Task Execution Strategy、产品IO/SVG、Skills/文件工具、offload和与纯文本不符的runtime规则。使用通用语言/无工具/服从题面格式政策，不强制所有任务最短答案。保留原生user动态提醒及JSON信封。

采用低callback_priority（原生越大越先执行），以实际HTTP验收最终顺序。设置受支持enable_reload=false避免无read_file时的回载依赖，不任意关闭整个ContextEngine。

qa_text_v1显式启用原生memory.forbidden_memory_definition.enabled以产生敏感记忆禁存section；主memory engine仍为none，task_memory和agent memory仍关闭，不增加记忆或模型调用。

### 4.2 独立SDK输入守卫

入口在upstream_main前独立通过公开Runner.callback_framework.on注册LLM_INVOKE_INPUT和LLM_STREAM_INPUT普通回调。该接点在输入transform、ReAct最终builder/context_window之后，真实ModelClient调用之前；不依赖UserRail加载成功。

固定Rail将profile版本、agent身份、递增调用序号、最终system与section摘要写入同一C模块的一次性内存状态。守卫消耗该状态，核对最终system摘要、空工具能力、角色、原始公开输入在user信封中的逐字完整性；候选提示文本不能伪造Python内存状态。不能直接比较早期整条messages，因为原生会在其后更新动态上下文；以最终system及解码公开输入为不变量。

任何profile缺失/关闭/损坏/版本错误、无attestation、后续section污染、工具重新出现或公开内容改变均以AbortError传播，在第一次实际HTTP前拒绝。普通callback异常会被SDK吞掉，不能用普通RuntimeError代替AbortError。原生日志可能先记一次调用attempt；负向验收以provider接收0及Gateway记录为空证明零物理调用，不修改既有失败计量口径。

### 4.3 最终提示审计

守卫保存无正文的受信run-local审计，并由Adapter附effective_prompt_audit C trace：profile/version/call-index、system和消息摘要、roles/字符数、section清单/摘要、公开输入摘要及守卫状态。不得记录Key、URL、原始题面、参考答案或完整system正文。

C Gateway在可信请求body最后完成后、正式dispatch之前独立保存request_audit元数据，使用相同role/content规范化算法，覆盖system/messages SHA、角色、字符数、tool数量及策略参数。审计只观察，不改messages或计量。可把SDK最终输入与实际Gateway出站请求交叉核对；旧llm_call_start不再充当最终完整消息依据。

Gateway是独立上传的stdlib脚本，保持不依赖corsi；其摘要算法用小段本地实现，并由Unicode及消息形态的跨实现一致性用例约束。

## 5. 配置、兼容与职责

新增Target字段经C normalizer、Harness adapter_options、Broker C payload及Jiuwen Task入口完整传递；Worker配置不得误接受/继承该Target字段。缺省不启用，保留旧payload读取兼容，新profile必须新镜像/新run。

归一化Target同时写入prompt_profile_identity，冻结profile/version及两个可信helper源码SHA；恢复与执行前再次比对，Broker透传后由Task镜像在环境或模型执行前核验，避免同一配置名静默切换实现。

模块分工：_jiuwenswarm_profile.py负责固定定义/部署/Rail；_jiuwenswarm_prompt_guard.py负责一次性状态、标准SDK守卫及摘要；既有entry安装守卫，adapter收集审计；C gateway仅添加独立摘要；C agent/broker/task桥透传已归一化profile。所有Core imports延迟到真实独立Native环境，避免Framework同名包遮蔽。

## 6. 验收设计

| 场景 | 通过标准 |
| --- | --- |
| 配置展开 | 两Harness六component baseline及GEPA预算/评分一致；保留工具、Worker及权限差异；所有新基线mode=baseline/0候选 |
| profile正向 | 实际固定Native Task→本地服务，短/长中性输入逐字完整，Safety/敏感记忆保留，identity/instructions各一次，空tools，无不可能能力规则；真实最终HTTP与守卫/Gateway摘要一致 |
| profile负向 | 扩展缺失/损坏/关闭/错版本、晚到污染、伪造文字marker、上下文改变、工具出现均在provider收到0请求时失败；受管进程清理完成 |
| 最终审计 | 只包含摘要与计数，无正文/秘密；原生early trace与有效system明确区分；不改正式账单来源 |
| 基线集成 | 六Benchmark既有Runner/Broker/原grader真实链路、本地provider，Sealed执行/Worker和TrainGate0、评分/预算/计量/清理/resume闭合 |
| 回归 | 现有13输出投影单元、7固定后端用例、NativeClient及关键gateway/contracts按受影响范围复验；不跑格式/静态检查 |

## 7. 新运行范围与预算来源

用户已授权修复、判断无问题后新运行。先完成离线验收和独立检视，再在新固定镜像/新Compose项目核实际MODEL_NAME与预算；不触另一窗口Mini固定集正在运行的项目。读取root.env仅由现有uv运行时秘密注入，不打印/修改/提交。

新正式基线为Jiuwen六项当前sampled：AIME Sealed20、Search/Hotpot/NQ/Trivia/Mu各32，共180；仅Sealed、repetitions1、retries0、Worker/Train/Gate/候选0。由当前V2入口独立派生baseline，不沿当前前三个evolution入口启动。对齐后Hotpot/Mu输出32768/600，其它16384/300，物理max_calls11、turns10；总Token/费用沿当前null，价格未知不承诺费用上限。预期每题1HTTP，上界1980并非预计费用。

在授权范围内先取低/高预算各1题独立真实冒烟（AIME、Hotpot），通过后再执行180题正式测量；两次冒烟费用与成绩单列。模型长度失败保留原分母/真实外账，设施、未知计量或清理异常先停止后续任务。所有输出为新run、新身份，旧成绩不改写；正式报告公开预算与profile同时变化，不能把分数变化全部归因profile。

## 8. 取舍与评审交接

不采用Gateway剥messages、删除Safety的prompt_mode=none、修改公共Core、仅凭editable marker认证profile、只看enabled配置或吞异常后继续。复用UserRail与独立标准SDK输入回调，既保持原Runtime，也让缺profile无法静默付费。

前置方案已由配置、原生profile和SDK守卫三个实际协作代理分别核实接口/排序/异常传播；本文成稿后进行独立范围检视。实际测试、运行结果与实现偏差归关联feature/bugfix和本地开发记录，不写入本设计。

### 2026-11-17 方案评审

参与者：qa_profile_review（独立AI检视代理）。主题：C侧公开Rail/SDK回调方案、Safety及默认Worker兼容、可信实现身份冻结、无正文最终请求审计与验收边界。结论：局部方案与用户修复/验后运行授权一致；保持本文的独立prepared文件核验要求，normalizer返回或执行前补值不能替代配置哈希前持久化。代码检视覆盖及复查结论、实际偏差与验证归关联F/B；本记录不代表用户逐字评审本文或已确认最终交付。
