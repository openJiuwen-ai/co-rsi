---
id: F_20261125_1031_shared-rollouts-incremental-context
title: 候选共享rollout容量与狼人杀连续会话增量观察
type: F
author: guoyork
author_email: yongkang_guo@pku.edu.cn
modules:
- library/orchestrators
- src/corsi/kernel
- src/corsi/orchestration
- src/corsi/substrate
- examples/werewolf_arena
files:
- src/corsi/agents/codex/conversation.py
- src/corsi/agents/codex/text_gateway.py
- library/orchestrators/artifact_group.py
- src/corsi/kernel/runtime.py
- src/corsi/orchestration/runtime.py
- src/corsi/substrate/evaluation/evaluator.py
- examples/werewolf_arena/task/context/game/context.py
- examples/werewolf_arena/task/context/game/players.py
- examples/werewolf_arena/task/context/game/harness.py
- examples/werewolf_arena/task/context/PLAYER.md
- tests/integration/test_werewolf_context.py
- tests/integration/pipelines/test_werewolf_group.py
- tests/integration/pipelines/test_werewolf_rollout_failure.py
- tests/support/werewolf_batch.py
- tests/support/werewolf_failure.py
- tests/integration/test_werewolf_arena.py
- examples/werewolf_arena/README.md
- examples/werewolf_arena/task/context/API.md
- docs/support.md
designs:
- D-20261123-1607-werewolf-harness
design_note: 旧设计作为场景来源；用户已明确选择全候选共享4路和减少无效/重复上下文，并在本任务中授权直接开发。本次不伪造新的设计批准。
---

# 候选共享rollout容量与增量观察

## 行为变化

此前每个候选独自跑6局、4路并行，尾部仅剩两局时空出的槽位不能给下个候选。现在通用artifact_group先完成候选验证和Filter，将独立请求交给OrchestrationRuntime.evaluate_many。Kernel展平各Evaluator.iterate的题目工厂，仍由原Coordinator.run_calls派发，整个候选集合共享4路。没有新增线程池或领域调度器。基线仍在优化前完成，优化并发仍为6，每候选6局，原评分与Gate不变。

各候选保留原评估ID、任务/快照身份、条件、截止时间、题目和报告；返回报告按输入顺序分组。重复ID、非法并发在派发前拒绝。不可恢复失败共享停止信号，并由已有执行器清理在途进程。报告完整性校验仍检查task/repetition/snapshot。总限时仍是含排队的墙钟预算，不自动延长。rollout_workers=1沿用原逐角色阶段顺序。

候选报告提交后、Gate之前增加group:candidate-evaluations-recorded检查点。两候选各自的Gate和最终组合晋升保持独立，恢复可以复用已提交报告，不因为共享调度丢失权威记录。

## 玩家输入

新增ContextDelivery，每位Player单独持有游标和已送达静态字段。prepare仍可读取当前状态、历史窗口、全部未送达可见事件与私有查验，防止窗口截断漏掉新事实。只有能与裁判原始事件seq及内容对应的标准事件才去重；自定义摘要/改写schema走full_custom，保持候选输出。

后续新增用户消息只含新增事件、当前动态动作字段和确需更新的信息；未变身份、阵容、规则不重复，上一回复memory与当前输出一致时也不重复。游标在成功接收后提交，失败不确认。协议放在会话系统指令，不再塞入每条用户消息。非发言阶段要求target与简短memory，发言软建议80字，合法600字上限及客户端无token硬限额不变。

原生会话仍保留历史；这是去掉新增消息内部的重复，而不是丢掉对话历史、保证API请求只传delta或宣称真实token账单同比下降。

## 验证与修正

候选为当前未提交工作区，源码冻结到现有Linux验证卷，避免运行期间读取变动的工作树。验证限1CPU/2GiB且不额外提供swap，不启动其他任务实验，不调用远程模型。

初次回归31项通过、1项失败：旧模型测试夹具每次独立解释观察，不能重建连续session中的静态字段；更新夹具模拟已送达历史，并另用真实Mini HTTP请求验证wire delta。随后9项通过、1项失败：Windows共享目录并发追加观测JSONL少两行，正式逐局归档实际18条且并发为4；改用已有独立summary归档作证据，不放宽并发或复用断言。

最终冻结实现34项全部通过，79.08秒。证据：logs/werewolf-shared-rollout-validation-20261125/final-results.xml与proof.json。

- 18局真实裁判preview：6局父本+2候选各6局，两个候选确有时间重叠，Target峰值恰为4；保留父子同计划与严格晋升结果。
- 评分后、Gate前主动中断，恢复后完成裁决；所有summary字节不变，Optimize仍只有6次，完成后再恢复也无新调用。
- 一候选致命失败，其他候选的慢调用提前停止，Coordinator调用/执行列表均清空，没有等待慢调用自然结束。
- 本地Mini模型原生连续调用2次：第二条新增消息只含1条新事件，旧事件及角色在同一session历史中。第二条新增用户消息308字符，全量对照2366字符，减少约87%；该值不是整体HTTP请求、token、成本或实网时延降幅。
- 纯上下文测试覆盖未送达事件超过历史窗口、私有查验、失败未确认、自定义schema及玩家游标隔离。

proof中的7个实现/协议文件SHA256与当前工作区一致。修改后没有运行格式化或静态检查，没有提交或推送，没有重开正式实验。

## 兼容和边界

同步S_05评估、S_08通用算子、S_23狼人杀规格及案例说明。新context.py由已存在的案例目录打包规则覆盖，不引入任务专用框架注册名。新代码改变实现身份，旧运行必须使用其冻结实现，不能强行套新源码恢复；原八人正式运行仍停止且未修改。

尚未测量真实模型服务的总耗时、胜率或峰值内存。简洁输出是提示约束，不是游戏判定规则；实网收益需要后续授权试跑验证。跨候选共享容量只控制rollout，未增加优化并发或放宽文件Scope。

## 2026-11-25 develop 集成交付

用户确认端到端链路已跑通并要求提交、合入GitCode develop。以远程最新develop为集成基线，在独立工作区按函数迁移共享rollout和连续会话，保留远程既有代码整理、论文通用方法及Worker失败恢复，不把本地树搜索、CANN或论文未提交修改带入。

已清理旧八席未激活的四个产品及目标文件、手工smoke脚本和日志目录中的临时探针；正式pytest、模型替身、实验归档保留。模型可见API同步为六人守卫night_guard，去掉女巫动作说明。通用NativeEdit默认32000不变，仅狼人杀worker.json声明max_tokens:null；新增缺省、null及显式数值的文件配置行为测试。

集成验证：1CPU/2GiB离线模型容器84项通过（162.04秒），包括18局真实任务preview、跨候选共享4路、评分后恢复、致命失败清理、连续玩家历史隔离、三个后端中间产物保留、任务文件额度及插件预览。Node前端14项通过，含Harness文件配方独立并发参数提交。首次回归80通过1失败源于旧用例把complete误作致命故障标志，已按当前评分协议改断言为fatal事实、非graded项及在途清理，未放宽生产准入。源码包与wheel构建通过；仓外验证按实际结果续记。

此前实网一轮42局、2个候选晋升是链路运行证据，每候选仅6局，且有3条Jiuwen故障和用量统计缺失，不宣称统计显著或完全稳定。本次提交验证没有调用外部付费模型，也没有重开实网实验。未运行格式化或静态检查。

仓外安装验证：从site-packages加载狼人杀案例，6局preview完成，恢复无重复执行；官方test_agent_package.py两项通过（93.62秒），未跳过。仍观察到既有可选观测sink告警与无模型调用的noop Worker计量缺失，正式事实与恢复断言通过。新远程官方Harness合并随后出现，需继续核对Codex兼容性；本节证据仅对应其前的集成基线，不外推到尚未验证的官方Codex版本。

## 官方Codex上游合并兼容

远程develop随后合入e43b35d9，正式移除旧Python-core快照并固定官方openai-codex 0.172.0。保留远程全部官方Harness和Source能力，不恢复旧kernel，改用官方AsyncCodex独立原生thread；游戏与优化器仍是两个会话。文本玩家通过平台ResponsesGateway的专用文本策略移除工具声明、禁止模型工具事件，保留原生SDK循环、凭据路由、SSE核验、关闭和审计能力，没有增加rollout调度器。Jiuwen与Codex活跃状态放在每玩家本地临时目录。

运行条件升级为official-codex-v3。旧42局实网仍对应旧冻结版本，不据此宣称新版官方SDK实网通过。新版本连续thread、私有历史、无模型工具、意外工具调用阻断、取消后进程/网络关闭均用真实官方SDK和本地HTTP替身验证；优化Worker按官方exec_command协议实际写出文件。

首次新版完整回归86通过1失败，失败是旧apply_patch custom工具替身不符合新版协议；改用官方已有exec_command工具后该项定向通过（5.82秒）。后续最终冻结版回归与打包结果以交付记录补充。

最终官方Codex兼容版：1CPU/2GiB完整定向回归87项通过（101.13秒），前端14项通过；wheel及sdist构建成功。仓外site-packages版完成狼人杀6局preview并恢复无重跑，官方安装回归2项通过（71.02秒）。本轮验证无外部模型调用。沿用用户要求移除实验列表CTR标记。已按jw-review范围复查共享调度、恢复、会话/工具边界、入口和打包资源，无新增阻塞项；已知观测/计量告警和旧版本实网故障仍按前述范围保留。
