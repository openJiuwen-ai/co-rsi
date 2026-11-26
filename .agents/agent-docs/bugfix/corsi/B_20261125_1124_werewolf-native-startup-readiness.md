---
id: B_20261125_1124_werewolf-native-startup-readiness
title: 六人原生启动预检：稳定会话超时与Codex环境
type: B
author: guoyork
author_email: yongkang_guo@pku.edu.cn
modules:
- examples/werewolf_arena
- src/corsi/agents/codex
files:
- examples/werewolf_arena/task/context/game/conversation.py
- examples/werewolf_arena/Dockerfile
- examples/werewolf_arena/rsi-lab-artifact.yaml
- examples/werewolf_arena/run-experiment.ps1
- src/corsi/agents/codex/runner.py
- tests/integration/test_werewolf_session_deadline.py
- tests/agents/codex/test_runner_failure.py
- tests/integration/test_werewolf_sessions.py
- examples/werewolf_arena/README.md
designs: []
design_note: 用户授权启动一轮后的必要预检缺陷修复，无独立设计；保持六人规则、会话隔离、共享4路和30分钟优化限时。
---

# 六人原生启动预检修复

## 现象和原因

启动前确认现有DeepSeek配置同时支持Responses与Chat Completions，Codex玩家两轮真实调用保留同一session及前轮口令。但是原生文件编辑没有写入目标：首次120秒超时，随后重试事件明确报No module named tree_sitter，工具输出aborted。不能把返回finished视为已修改产品。

共用corsi-tetris-continuous镜像没有完整安装pyproject的codex extra。新增狼人杀Dockerfile并生成独立corsi-werewolf-three-backends:local，不覆盖原镜像。安装并核实tree-sitter 0.25.2、tree-sitter-bash 0.25.1、httpx 0.28.1、pillow 13.0.0，Case manifest与脚本默认镜像改为该环境。

另发现两项边界：CodexAdapter使用str(TimeoutError())会返回空错误，易被当作成功；现返回非空异常类型并保留超时前有效原生事件。Jiuwen每轮传入JS准备后的剩余时间，微小差异会改变固定原生配置；现固定本局首轮原生timeout配置，各轮实际剩余时间仍由外层asyncio.timeout执行，不延长决策预算。

## 验证

Linux下稳定会话配置/不同轮次剩余期限/超时后不重建会话测试1项通过；Codex空超时错误与部分原生事件测试1项通过。Windows fcntl环境不适用的尝试未记为通过。

实网预检记录位于logs/werewolf-six-preflight-20261125。Codex玩家连续会话通过。修复镜像后的Codex优化器真实修改probe.json成功、无原生错误，实际2次模型请求，18731输入token、233输出token；不据此推断正式实验胜率或总费用。

早先直连重试实际12次请求，而非max_calls参数字面值：该参数只在Broker网关形成硬限制，直连预检由墙钟超时约束。以实测usage为准，首次超时用量不完整，不伪造费用或次数。正式优化继续按已授权1800秒，无token硬上限。

## 正式运行

用户授权的1轮在所有必要预检通过后启动：corsi-werewolf-six-shared-1r-20261125-1112。源码与任务冻结到独立runtime卷，资源8CPU/8GiB且无额外swap；6人各框架2席，共享4路rollout、6路优化，每候选6局，最多42局正式对局，另有优化期可选本地试跑。

Doctor必需检查全部通过，已进入run并派发4局，接管名werewolf-six-shared-1r-20261125-1112在RSI Lab可见。旧运行和原共享镜像未变，没有提交代码。

## 正式首轮故障与后续修复（2026-11-25）

原首轮运行完成6局基线后，33次玩家故障均来自Jiuwen：12次超时（2次明确为源码预检），随后21次为已失败会话禁止继续调用。部分原生run已正常回答，但after-query被120秒外层期限取消，无法确认历史检查点；禁止自动重建session是正确保护，不能通过清空failed恢复。

用户要求停止、修复并重开。旧容器已退出143，无OOM，归档保留且不用于新轮评分。修复聚焦任务Conversation：Jiuwen私有原生目录与workspace使用每玩家独立TemporaryDirectory，避开Windows归档挂载的高频小文件IO；每轮审计、原生回执与历史计数仍保存在正式证据目录，局终清理临时状态。未改变失败后禁止自动重建的契约，也未扩大120秒期限。源码校验继续每次执行，不通过跳过校验加速。

仅移到Linux目录的对照仍失败：实网第一次约75秒，第二次触及120秒；本地原生回归1失败5通过。运行镜像中两份源码共6000余Python文件没有字节码缓存，而原生执行-B禁止写缓存。独立镜像预编译运行包及其依赖后再次验证；Dockerfile明确收窄到jiuwenswarm/gateway/openjiuwen与venv/lib。最初全sources编译触及无关上游examples语法错误，未作为成功证据；收窄后的命令退出0。

实网同一session连续3次用时42.00、65.91、107.42秒；记忆口令正确，消息数7→14→21，无重置、无超时。第三次与并行回归同时运行，不能把这些数当成纯模型推理耗时或固定性能保证。修复镜像的相关回归7项通过（237.58秒），含8个Jiuwen玩家并发、各两次连续调用、历史和席位隔离、无工具、超时后不重置及增量观察。测试未调用其他游戏。

镜像corsi-werewolf-jiuwen-warm:local，身份sha256:b21d8de26764f806667b2b6b5c55886f1e856142ef9a2522b2253d0d18a3b278。证据logs/werewolf-jiuwen-repair-20261125/{probe.json,warm-tests.xml}。按用户授权以新目录corsi-werewolf-six-repaired-1r-20261125-1221重开1轮，三框架各2席、4路共享rollout、6路优化、8CPU/8GiB且无额外swap、每agent1800秒、不设token硬上限。旧八人及其他任务运行未改。

新轮Doctor及prepare成功，已进入run并通过Gateway adopt接入插件，容器0326d0d7a984e5f47543dcfc2968f2ee10a53b5a61afb6cef7fc4aa91f040a52。验证后将案例默认three-backends标签指向同一warm镜像，旧容器仍固定原镜像ID。

## 受管归档路径补测与最终重启

上述1221轮观察到1次Jiuwen首次调用超时，receipt.dispatched=false、lifecycle为空，随后立即停止，退出143。故前述独立会话7项通过只证明对应原生路径，不足以证明完整受管运行，1221轮同样不得用于结论。根因排查补充到CORSI_EXECUTION_SCOPES：源码检查和原生进程还会在正式归档中持久化准入锁、pending/PID身份与结束确认，原Windows挂载路径仍引入耗时。

修复没有关闭受管登记或源码验证，而是将正式/out/run挂载到独立Linux命名卷；主机/out其余目录保留启动、状态、资源和汇总。案例run-experiment.ps1同步挂载和archive_volume说明。归档必须通过所属容器或Linux卷读取，RSI Lab使用现有adopt读取，不直接改插件内部jobs。

存储对照20次正式durable_publish：Windows挂载0.681秒，Linux卷0.225秒，两者均成功。8路源码检查含受管登记：Windows挂载各21.49～25.31秒，Linux卷4.26～6.98秒，均成功；这是耗时证据，不冒称已经在该探针复现45秒超时。证据storage-probe.json/source-probe.json。此前受管运行的具体超时链仍以实际失败回执为准。

补充回归显式设置CORSI_EXECUTION_SCOPES到Linux卷，8个原生Jiuwen玩家各完成两次调用，所有PID登记confirmed_empty、无pending残留；保留同一session、历史隔离、无工具和失败不重置断言。相关7项通过，280.57秒，退出0，证据managed-tests.xml。此验证补足独立原生探针缺失的受管准入路径，未宣称跨平台或任意模型延迟均不会超时。

最终按同一授权新建corsi-werewolf-six-1r-20261125-1232，容器1447252ce82ec2b73a9c83276ff832e7d8502692513bc6456dd0ff639510b97f，归档卷corsi-werewolf-six-1r-20261125-1232-archive、冻结源码卷同名前缀-runtime。保留原来的4路rollout、6路优化、三框架各2席、1800秒、120秒总决策期限、8CPU/8GiB和无token硬上限。前两个中止目录均保留，不混用其基线。

最终1232轮Doctor/prepare通过并进入run，Gateway detail确认插件登记成功且execution.status=running（adopt首次客户端等待超时后先查询确认，没有重复写登记）。12:35已派发4局、完成0局；Jiuwen已有5次成功决策（32.4～72.1秒），无fault，尚不代表整轮已完成。实际/out/run挂载为对应archive命名卷，资源无OOM。没有运行其他任务测试、格式化或静态检查，没有提交代码。

最终实网一轮于2026-11-25 14:32完成，42局，2个候选按Gate晋升；保留3条Jiuwen玩家故障（解析、超时及拒绝失效会话）与不完整计量限制，不宣称无故障或统计显著。提交版保留远程通用连续驱动原有失败恢复策略，仅增补玩家所需接口；不将旧调试恢复策略覆盖到其他任务。临时手工探针及旧八席闲置产品已清理，正式pytest、离线模型替身与归档保留。
