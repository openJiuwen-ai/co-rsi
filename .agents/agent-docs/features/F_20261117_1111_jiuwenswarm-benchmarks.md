---
id: F_20261117_1111_jiuwenswarm-benchmarks
title: JiuwenSwarm 统一 Benchmark 接入实施
type: F
author: longyongliu
author_email: longyongliu@huawei.com
created: '2026-11-17'
updated: '2026-11-18'
modules:
- src/corsi/agents
- src/corsi/adapters
- src/corsi/run
- src/corsi/agents/jiuwenswarm
designs: [D-20261117-1055-corsi-jiuwenswarm-benchmarks]
files:
- src/corsi/agents/registry.py
- src/corsi/agents/jiuwenswarm/__init__.py
- src/corsi/adapters/targets/harness/broker.py
- src/corsi/substrate/sandbox/experiment_broker.py
- src/corsi/adapters/workers/native/client.py
- src/corsi/adapters/workers/native/streaming.py
- src/corsi/agents/miniagent/profiles/benchmark_runtime/model_gateway.py
- src/corsi/run/harness.py
- src/corsi/run/evolution.py
- src/corsi/run/experiment.py
- src/corsi/reports/reading.py
- src/corsi/run/jiuwenswarm_methods.py
- src/corsi/doctor.py
- compose.yaml
- config/broker.yaml
- tests/agents/jiuwenswarm/test_jiuwenswarm_output.py
- tests/integration/harness/test_jiuwenswarm_output.py
- tests/adapters/broker/test_jiuwenswarm_broker.py
- tests/substrate/sandbox/test_jiuwenswarm_gateway_stream.py
- tests/run/test_jiuwenswarm_experiment.py
- tests/run/test_jiuwenswarm_methods.py
- tests/integration/harness/test_jiuwenswarm_client.py
- tests/integration/harness/test_jiuwenswarm_ahe_boundary.py
- tests/integration/sandbox/test_jiuwenswarm_broker_native.py
- tests/integration/experiments/test_jiuwenswarm_experiment.py
- tests/integration/experiments/test_jiuwenswarm_methods.py
- tests/integration/experiments/test_jiuwenswarm_transfer.py
- tests/support/benchmark_sources.py
- tests/support/jiuwenswarm_broker.py
- tests/support/jiuwenswarm_methods.py
- README.md
---

# JiuwenSwarm 统一 Benchmark 接入实施

## 2026-11-18：当前版本真实指令演进与冻结迁移小闭环

用户明确确认基于4e2ab72、沿用MODEL_NAME/WORKER_MODEL_NAME的最小真实范围：SearchQA 4/2/4、一个component候选，NQ基线/迁移各4题Test，Target16384/Worker32768、无重试，累计200000 Token为停止后续阶段的软限额。使用独立新镜像/项目/输出，既有受锁环境不变；不将后续多资源实现混入本批镜像。

| 阶段 | 实际评测 | 主指标 / F1 | Token |
| --- | --- | --- | ---: |
| SearchQA同条件基线 | Test 4题 | Hard 1 / 1 | 7246 |
| SearchQA单候选演进及最终Test | Validation根/父/候选各2、Train4、最终Test4；Worker2次 | 最终Hard 1 / 1 | 82581 |
| NQ同条件基线 | Test 4题，零Worker | EM 0 / .5575 | 4511 |
| NQ冻结迁移 | Test 4题，零Worker | EM 0 / .5529545454545455 | 4493 |

候选通过资源修改及过滤，但根、父本和候选Validation正确率均为1；按原严格提升Gate合法rejected_gate，retention=1、token_ratio_ok=True，最终选择初始快照。冻结迁入的是被选中的初始资源，不能声称迁移了已晋级修改或取得收益；NQ两次小样本差异不作资源收益归因。

正式合计28次模型调用、98831 Token，其中26次Target、2次Worker。四阶段账本完整，逐阶段resume零新增；26个Task范围的Task/Gateway/网络均独立GET404。最终无网络重算26个原评分并核对源/目标配对通过，source_selected_initial=true。批次Broker/Compose网络已关闭，状态/auth两卷保留，其他窗口实验未动；价格缺失、费用未知。

本批离线97项通过，三个组件doctor/prepare通过且模型调用0；新镜像安装字节及固定环境检查通过。NQ sampled契约要求准备Train/Validation各1题，实际只运行4题Test、零Worker；没有修改生产计数约束。原V2冗余重试override及零计数配置预检失败收据保留。运行有observation sink unavailable过程观测警告，正式事实、独立评分、计量与恢复验收通过；该警告未修复，不将其省略或称为全观测验收。

实际命令、原始收据及完整精度见local_runs/20261118-jiuwen-evolution-01与本地C记录第94节。后续qa_skill_v1资源开放由独立D-20261118-1156-jiuwenswarm-prompt-skill承接，不借本批真实性能或旧单指令验收自动放行；其付费范围尚未授权。

后续用户授权的六项小批量正式基线已完成，使用重新整理后的V2配置，区别于下文历史单题冒烟。接受结果共180题处理、176题正常判分、4个完整计量的模型length失败计零，180HTTP/826641 Token；全部原评分器重算、真实账单、恢复零新增和资源清理验收通过。保留旧Search32题有效结果，其余148题使用修复版新镜像，报告分别标注版本，不称统一镜像对照。初次AIME4MiB中断另发生6次真实HTTP、14961已知Token及2次用量未知，原样单列，不记零或混入新成绩。C入口修复通过13单元/7固定后端集成/2 NativeClient回归及独立检视；原因与证据见[B_20261117_1747_jiuwenswarm-output-envelope](../bugfix/corsi/B_20261117_1747_jiuwenswarm-output-envelope.md)。价格缺失、费用未知；未执行付费演进或迁移。

## 后续正式抽样结果（V2配置）

六项沿用当前sampled数据、component方法和MODEL_NAME，baseline模式；仅Sealed，Worker/Train/Gate执行及评测重试均0。max_tokens16384、max_turns3、max_calls10、Target300秒与reasoning high不变，未用失败结果提高预算或补做题目。

| Benchmark | 正常判分／计划 | 主指标 | F1 | 失败计分 | 实际Token |
| --- | ---: | ---: | ---: | ---: | ---: |
| AIME | 17/20 | Accuracy .85 | — | 3 | 185627 |
| SearchQA | 32/32 | Hard .5625 | .7077318948 | 0 | 115860 |
| HotpotQA | 32/32 | EM .53125 | .6856866057 | 0 | 135727 |
| NQ | 32/32 | EM .40625 | .7544278908 | 0 | 87633 |
| TriviaQA | 32/32 | EM .65625 | .7833874459 | 0 | 114677 |
| MuSiQue | 31/32 | EM .5625 | .7094494048 | 1 | 187117 |

模型失败采用冻结failure_policy:score的固定失败分与分母，3个AIME及1个MuSiQue均达到16384输出Token，真实失败和外部消耗保留。显式验收分别绑定冻结benchmark、原生failed、完整length账单、run/execution/task及网关记录摘要；其余错误、缺账或清理问题没有一概放行。新项目148个范围逐项与五份归档及账单交叉一致，444资源GET404，Broker及网络关闭、state/auth两卷保留；旧Search32的恢复及资源检查独立通过。

正式结果为local_runs/20261117-1747-jiuwenswarm-output-fixed/RESULTS.md及summary.json，由只读汇总器从已通过收据生成；完整原始精度、两镜像身份及额外中断账单单列。旧Search镜像b551ddf8，其它五项d2c93924；625文件冻结源与实际安装来源逐字节匹配。详细命令、原始失败及收尾证据见本地C开发记录第88节。local_runs不入Git，其他检出不能假定这些证据仍存在。共享工作区其它会话的A/B、FlashRSI和配置改动未被回退，也不包含在本轮代码检视全绿声明中。未提交或推送。

## 范围与依据

用户已确认 [D-20261117-1055-corsi-jiuwenswarm-benchmarks](../designs/archive/D-20261117-1055-corsi-jiuwenswarm-benchmarks/design.md)。本记录承接独立的新 Benchmark/Broker 接入决定，复用既有 Agent 接入与多资源演进记录的未替代部分；不复制其历史验证。本轮从基线开始，按设计 I-01→I-04 推进，验收定义唯一来源为设计 V 项。

## 开发单元与当前进展

| 单元 | 依赖与范围 | 状态与证据 |
| --- | --- | --- |
| I-01 基线 | C网关SSE、Jiuwen Task桥/固定环境、归一化与六基线配置联合验收 | 六基线联合验收通过；检视P2已修复、屏障及Client/网关67项通过，独立复核闭合 |
| I-02 指令演进 | I-01联合验收后接通可信编辑面及既有四方法 | 81项配置/兼容回归及五个实际源运行全部通过；GEPA/AHE只修测试假设后用相同生产候选复验通过 |
| I-03 冻结迁移 | 复用已选中修改源及完整身份检查 | 三路线均通过本地HTTP/真实Jiuwen Task/目标原grader验收；不推导四方法×三路线全部执行 |
| I-04 真实冒烟 | 离线通过后按小规模授权与实际参数执行 | 六基准各1题真实流程均完成（前次AIME、本批其余5项）；本批5次SSE/20054 Token，恢复零新增、资源清理确认。NQ EM0/F1=0.6属有效评分。真实演进/迁移未执行 |

## 决策与拒绝的方案

已开始的工作采用现有独立环境和公共Broker，C层补协议桥，不重写A/B。原生LLM四字段与网关策略分离，物理请求限额覆盖初始化探测。Worker的取消账单须来自网关审计；不回退原生summary。细节与取舍引用设计，不把旧镜像/旧实物作为当前版本通过证据。

拒绝直接翻转model_api布尔值、缓冲后伪造SSE进度、开放原生edit读取宿主、修改公共内核或删减迁移身份字段。日常入口只在README，详细执行命令和故障过程续写本地C记录。

## 验证与遗留

I-01已取得六Benchmark真实Broker Task/本地HTTP/原grader公共链路6项通过、真实Native Client成功/取消及网关/选项66项通过、原生7项通过与真实Task OS隔离/取消2项通过。各组适用代码轮次不同，不合并成一个全绿总数；原生7项在text禁无关图片probe前执行，当前默认另有Client2项与6基线链路证据。上述I-01测试模型均为本地替身，不证明真实服务或优化收益。

实际当前实现：C独立SSE桥、物理max_calls、镜像内环境核验和统一deadline已接通；text/no-tool模式显式关闭上游支持的图片能力探测，仍保留实际探测协议窄兼容和所有请求计量。六基线只运行Sealed，Worker/Gate/Train零调用；resume不增加请求。详细命令、失败过程、镜像身份和XML见本地C记录第83节及local_runs/20261117-jiuwenswarm-integration/evidence/。

Worker网关closing检查后到HTTP发送前的auto_open竞态（P2）已修复：连接构造即禁用auto_open，再显式connect。屏障复现最终guard后暂停、settle关闭再放行，证明provider新增POST为0、audit冻结、线程结束；连同真实Client2及相关网关回归67项通过，发现者独立只读复核闭合。详见dispatch-race-fix.xml与C记录。

方法装配由可信Harness能力准入，Jiuwen的Editable精确为prompts/system.md、Observable为空；非零演进要求显式policy。GEPA/ACE/OPRO和component_rca使用无工具Jiuwen ask；AHE诊断/编辑整体为内置MiniAgent Worker，拒绝worker.type及外部editor。为与同工作区另一会话的MiniAgent FlashRSI升级共存，增加C侧jiuwenswarm_methods配置绑定模块，复用原population/ace/batch/ahe与现有C算子，不新增执行或演进循环。受管环境metadata先解析再生成/完整比较Target，保留所有身份字段。

三条冻结路线分别复用实际选中修改的SearchQA OPRO源→NQ/TriviaQA、HotpotQA component_rca源→MuSiQue；验证完整来源摘要、固定文件/执行位、目标原数据及grader、仅Sealed、零Worker/候选、pair audit与重复resume请求/账本不增加。目标成绩不作为收益证明；源合成grader用于私有反馈哨兵，保留其unmetered告警，未扩大生产确定性评分白名单。

正式方法测试使用独立冻结源码及module origin/SHA清单，防止活动工作区其他会话引起身份漂移。三个首轮清单649文件完全相同；后续只修测试响应/终态预期，不修改生产或旧run。另已通过实际AHE文件工具绝对路径、../和符号链接读取拒绝、合法编辑及7次HTTP账单/收尾证据；安装wheel的组件检查和正式CLI离线prepare通过，模型调用0。

最终方法/迁移证据：methods-opro-transfer.xml的OPRO及NQ/Trivia冻结3项通过，methods-gepa-ace.xml中ACE通过，methods-ahe-component-transfer.xml中Hotpot通用及MuSiQue冻结2项通过；原两组中的GEPA/AHE失败收据保留，分别由gepa-terminal-fix.xml（1 passed，383.30秒）及ahe-original-helper-fix.xml（1 passed，261.87秒）补齐。前者修正population合法admitted终态预期，后者修正测试provider对MiniAgent末轮移除tools schema的识别；生产文件对原冻结候选差异均为空，未改预算/内核/旧run。五源均实际选中修改、完成合法最终Sealed、Worker私有哨兵拒入、HTTP计量及resume零新增调用；全部所属Task/gateway/network清理确认。

最终可复现候选和650文件清单保存在本次本地evidence/final-candidate，production_differences=[]，只覆盖修订测试及新增AHE文件边界测试。详细命令、原始失败、镜像身份、覆盖和复验条件见本地C记录第83节。local_runs不进入Git，其他检出不存在时不得假设证据仍可用。

用户随后明确确认沿用现有MODEL_NAME及单题范围，I-04在固定wheel/Broker/Task镜像和冻结实验YAML上执行。独立Compose项目corsi-jw-smoke-20261117-1418，Task/Broker许可均收紧为max_calls=2/max_tokens=16384，max_turns=1、token_limit=20000软预算、无评测重试。doctor组件预检及离线prepare通过且准备模型调用0；正式evaluate仅Sealed，任务aime2026:22判对1/1，实际模型deepseek-flash，1次真实SSE请求，input2638/output2005/total4643 Token，其中provider reasoning1607已包含在output中，不重复相加。模型usage完整；缺价格，费用未知，不把known_cost=0当免费。

real-evaluate.json、real-resume.json及两组real-archive/real-broker-receipts证明：仅一个执行、零Worker/Train/Gate/候选；Task固定镜像摘要与已验收版本相同；所有所属Task/gateway/network均404；resume不新增HTTP/执行、2条usage和7条evaluation文件字节及Recipe摘要不变。raw unmetered/unknown各1归确定性grading_usage，解释后的模型不完整计数为0。独立只读复核通过，临时Broker和项目网络已关闭，状态/auth卷保留用于复查。详细参数、命令与收据续写本地C记录第85节。

用户继续授权按既定思路先补其余五项各1题真实Sealed，沿用单题上限。本批real-five-20261117-1447使用独立Compose项目corsi-jw-five-20261117-1447，同一固定镜像和冻结数据/评分协议；五个doctor及离线prepare均exit0、准备模型调用0，再串行evaluate与逐项收据/恢复核验。每项仍准备Train/Gate/Sealed各1，执行仅Sealed，Worker/Train/Gate执行和候选尝试均0，无评测重试。既有模板原数据协议保留，未混入另一会话的MiniAgent fixed_v1条件。

本批SearchQA Hard/F1=1/1、3577 Token；HotpotQA EM/F1=1/1、4133；NQ EM/F1=0/0.6、3877；TriviaQA EM/F1=1/1、3492；MuSiQue EM/F1=1/1、4975。五项均是graded、有效/分母/计划1、失败计分0；NQ未达到精确匹配，保留原始评分，没有改prompt或追加调用。模型均deepseek-flash，合计5次SSE请求，输入19739+输出315=20054 Token；物理请求在本批上限10内，各项低于其20000软限，模型计量完整，费用仍未知。

每项before/after归档与Broker收据相同，45个不可变usage/evaluation文件的实际SHA与检查点一致，prepared/实际Recipe摘要一致；最终Broker证据仅5个执行/5次HTTP，所有Task/gateway/network均404。15:12独立Broker与项目网络关闭，保留state/auth卷复查。两个独立只读核验均通过。批次README和summary.json在本地real-five目录，链接五份正式CLI自动报告并保留原始指标/费用/事实；前次AIME单独列出，不并入本批预算。详细命令及边界续写C记录第85节后续小节。未扩大到180题模板规模或付费演进/迁移。

代码检视未发现剩余必要生产问题；Worker网关P2和README派生配置P2均已修复并独立复核。本次真实证据只覆盖该固定版本/模型的单题基线；真实服务演进和迁移未运行，不证明优化收益或长期稳定性；一轮OPRO未验证跨轮历史回放隔离。共享工作区其他会话的FlashRSI、数据与A/B改动不归本特性，不被回退，也不冒称本轮整工作区全绿。未提交或推送，不运行格式化或静态检查。设计保持active，未将开发确认冒充交付验收或归档。
