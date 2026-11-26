---
id: B_20261117_1747_jiuwenswarm-output-envelope
title: JiuwenSwarm 长推理事件信封触发输出硬限
type: B
author: longyongliu
author_email: longyongliu@huawei.com
created: '2026-11-17'
updated: '2026-11-17'
modules:
- src/corsi/adapters/targets
files:
- tests/agents/jiuwenswarm/test_jiuwenswarm_output.py
- tests/integration/harness/test_jiuwenswarm_output.py
designs: [D-20261117-1055-corsi-jiuwenswarm-benchmarks]
---

# JiuwenSwarm 长推理事件信封触发输出硬限

## 现象与影响

用户授权使用当前 schema_version:2 配置及小批量抽样进行六项正式基线。16:50批次先运行AIME与SearchQA；AIME的aime2026:11在原生进程输出达到4MiB时抛出AgentOutputLimitExceeded，未产生原生终态。该次原生运行约77.17秒，Task整体约84.87秒，未触达300秒Task期限；不是HTTP超时。保留stdout含9129个事件，其中9126个chat.reasoning事件的文本仅32566个UTF-8字节，事件信封占满输出空间。

为避免继续付费触发同类问题，仅取消本批所属AIME控制器。冻结报告计划20、有效4、失败计分16（1错误、1取消、14未开始），不能作为完整AIME基线。AIME实际观察6次SSE HTTP 200：4次完整账单共14961 Token，另2次分别为未结算与取消审计中的真实请求，用量未知，不能记零。SearchQA独立完成32/32且计量完整；其余四项尚未开始付费评测。

全部38个执行范围的114项Task/gateway/network资源均GET 404。旧终态report和逐题状态由现有恢复机制复用，不能通过resume补齐14题，也不改写旧结果。脱敏原始收据位于本地 `CO-RSI/v1_mvp/local_runs/20261117-1650-jiuwenswarm-sampled/evidence/aime-incomplete-broker.json`；该忽略目录并非所有检出都有。

## 关联设计与当前契约

本修复维持已批准接入设计及[S_15](../../specs/corsi/S_15_agent-components.md)的C侧桥职责、固定源、真实SSE、外部计量、统一deadline及有限输出契约，不新增执行或演进循环。A/B内核、ProcessRun、Target参数、源锁与依赖锁不在修复范围。

## 根因与修复决策

固定上游Process CLI为每个极短reasoning/delta片段写完整JSONL信封，没有机器事件过滤选项；show-reasoning只影响人类渲染。C侧4MiB限制按实际字节正确终止进程，但小文本长流在正常模型输出范围内也能耗尽信封空间。

仅在现有C bootstrap替换固定版本OneShotWriter绑定：相邻chat.reasoning/chat.delta按最多8192个UTF-8字节合并，按类型、执行阶段及其余语义元数据隔离；遇工具、错误、usage或其他非文本事件先冲刷。保留文本字节、顺序、原生工具/最终答案/终态；合并片段的timestamp/output_order取首片段。原Runtime、summary和limits仍观察每个原事件，原事件对象不修改；JSONL序号由原writer连续生成。

原生终态之前增加显式 `corsi.output_projection` 观测，标记origin=corsi，记录输入/输出事件与文本/信封字节计数，明确不含自身及终态字节；它不进入原生summary/limits，也不是账单。无合法session的启动失败不构造会话或终态。stdout/stderr均维持4MiB硬限，工具、非文本洪流仍按原规则失败。正常、原生失败/超时/取消终态可冲刷尾片段；硬杀、管道断开和输出超限仍可能只有前缀，不能宣称终态或账单完整。

没有提高输出硬限、关闭上游重复保护、删掉推理文本、改变reasoning预算、伪造SSE或采用原生summary补账。后续固定镜像必须采用新身份、新实验目录；旧运行的身份与原始事实保留。

## 回归证据与适用范围

修复候选由16:49冻结源码复制，只叠加上述两个C生产文件及两个测试文件，避免混入另一窗口继续变化的代码。最终单元13项通过（0.897秒，output-unit-final.xml）；固定后端/安装wheel/本地真实SSE全组7项通过（141.590秒，output-local-all-fixed.xml），覆盖原生事件超过4MiB后完成、小流不同分片的文本/usage/终态同义、实际read_file工具与末轮答案分界、原生timed_out尾冲刷、外层取消未知语义，以及stdout/stderr各4MiB超限仍终止进程组。验证不使用真实模型密钥，不代表付费模型复验。

首轮5通过2失败原XML保留：长流fixture重复同一片段被固定core重复输出保护正确拒绝；工具fixture在trusted工作区外而被原生权限正确拒绝。只修测试文本与公开文件位置，未关闭保护、扩大权限或修改生产候选以迎合测试。早先小流单独1项通过（53.43秒）不与全组重复相加。

量化长流收据output-local-large-summary.json：12000个reasoning片段合并为20块，156000个UTF-8文本字节精确保留；固定上游codec计算的未投影事件信封5643321字节降为181767字节，含C观测/终态的实际protocol为182916字节，不声称持久化了超过4MiB的原始stdout。原生completed、1次本地模型请求、usage12006且序号连续。既有NativeClient真实本地SSE/取消结算2项另通过（output-native-client.xml，95.115秒），未改变候选。独立只读检视output-review-final.md无确认P0–P3，限定本次修复范围。上述证据不保证真实服务在原HTTP90/首包80/空闲60秒或Task期限内完成。

## 防错模式与资料同步

将“原生JSONL事件信封也消耗有限输出；只在固定C观测边界进行有界无损文本投影，并保留原Runtime限额及独立外部账单”写入S_15。本记录保存单次实际故障依据，不推导所有后端均有相同问题。回归须覆盖超过原4MiB的实际原生事件、工具阶段/答案/usage不变，以及stdout/stderr硬限仍生效。

## 遗留与后续

固定后端回归、独立检视及新镜像六项零调用预检均已通过。续跑保留旧有效Search32，只用新身份补AIME20及其它四项各32，共148题；旧Search不能宣称与新镜像有相同Target身份。真实演进和迁移仍未付费执行。

修复版实际aime2026:11不再触发4MiB信封超限，但模型达到配置的16384输出Token仍未完成，原生真实failed/RUNTIME_ERROR由C如实保留；外层Task正常返回并清理，真实SSE账单2681输入+16384输出=19065完整。该结果不是成功答题。当前冻结failure_policy:score按S_05允许全题graded/error后完成处理，失败项采用固定failure_scores（correct/tokens均0），真实成本另外计入账本，不能用错误项tokens=0抹掉成本。保留失败、不扩大预算或追加重试；score模式验收依据保存在新批evidence/score-mode-review.md。

本轮修复版AIME最终20题全处理、17判对、3个上述完整计量的length失败，Accuracy=.85/coverage=.85，20HTTP/185627 Token，费用未知。显式独立验收重算原grader与包含失败零分的原aggregate，并核对完整外账；原生失败仍列为generation_failures。恢复前后usage/evaluation不可变文件及本run全部scope/账单一致，新增HTTP/执行0，60项资源GET404。结果与收据位于新批runs/aime/reports及evidence/aime-acceptance-before/after.json、aime-broker-before/after.json、aime-broker-resume-proof.json。其余抽样正式基线继续运行，不将AIME成功收尾推导为所有Benchmark完成或演进迁移验证。

后续六项正式抽样结果全部完成并独立验收：接受结果180次尝试/176正常判分/4模型length失败、180HTTP/826641 Token。MuSiQue另有1个同型完整计量length失败（4742输入+16384输出=21126），同样保留固定失败分、coverage及实际成本；原生失败不是C输出封装故障复发。仅新增显式Mu score-policy只读验收，原AIME收据不变；最终Broker以两份已通过收据分别绑定4个已知失败，其它错误/未知/清理异常仍拒绝。新148范围全部444资源GET404、账本逐项一致、恢复新增0，Broker和网络已关闭、状态卷保留。旧Search32单独保留旧镜像有效结果，不称同镜像180题。正式汇总在新批RESULTS.md/summary.json，详细复现续写C记录第88节。没有新增生产修复、模型预算调整、付费演进或迁移。
