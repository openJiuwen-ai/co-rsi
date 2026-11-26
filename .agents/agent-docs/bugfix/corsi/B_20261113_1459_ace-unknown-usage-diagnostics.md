---
id: B_20261113_1459_ace-unknown-usage-diagnostics
title: ACE 未知用量停止归因与安全诊断
type: B
author: longyongliu
author_email: longyongliu@huawei.com
created: '2026-11-13'
updated: '2026-11-13'
modules:
- src/corsi/agents
- src/corsi/run
- src/corsi/reports
- src/corsi/adapters
files:
- tests/run/test_native_baseline.py
- tests/run/test_native_methods.py
- src/corsi/run/native_methods.py
- src/corsi/substrate/sandbox/experiment_broker.py
- src/corsi/adapters/targets/harness/broker.py
- src/corsi/reports/usage.py
- config/broker.yaml
- compose.yaml
- src/corsi/reports/evolution_details.py
- tests/adapters/broker/test_experiment_broker.py
- tests/integration/sandbox/test_experiment_broker.py
- tests/support/broker_scene.py
- tests/integration/experiments/test_component_evolution.py
- tests/integration/experiments/test_yaml_resources.py
- src/corsi/adapters/workers/native/streaming.py
- src/corsi/adapters/workers/native/client.py
- src/corsi/adapters/targets/harness/legacy.py
- src/corsi/agents/registry.py
- src/corsi/agents/miniagent/_container.py
- tests/adapters/workers/native/test_streaming_transport.py
- tests/integration/sandbox/test_task_container.py
- tests/integration/experiments/test_native_methods.py
- src/corsi/agents/miniagent/profiles/benchmark_runtime/model_gateway.py
- src/corsi/reports/reading.py
- tests/substrate/sandbox/test_model_gateway.py
- tests/reports/test_experiment_reading.py
designs: [D-20261112-1950-corsi-yaml-native-methods, D-20261111-1538-corsi-readable-artifacts]
---

# ACE 未知用量停止归因

## 后续修复：已确认 HTTP 502 与流式传输

新 ace-retry 及 AHE 的安全诊断确认上游 HTTP 502，部分响应非JSON；无法据此断言服务端内部原因。修复网关先识别HTTP失败、再解析成功正文，避免502被笼统归成JSON协议错误。为减少长响应等待期间的连接风险，C层新增上游SSE传输，Task可信代理与Worker回环代理共享聚合器，保留完整响应接口、工具调用和最终usage。未加入自动付费重试，不绕过A/B未知用量保护，旧失败及未知成本保留。

真实ACE 2/1/1冒烟完整结束：10次调用、36626已知Token、incomplete_usage=0、unknown_call_counts=0；实际Task和Worker均走SSE，并完成资源修改及最终评分。该结果验证传输与链路，不代表效果提升或彻底消除上游502。新共享基线先行，正常且无未知用量后恢复ACE/OPRO/AHE 32/16/32；恢复目录local_runs/20261113-stream-recovery。详细命令和回归见C第69节。

## 已确认事实与限制

ace-fixed在初始Gate的一道题执行期间出现TrustedModelGateway: Model transport/protocol failure；可信网关record为usage=null、无HTTP状态/finish_reason、violations=[]，没有候选越权或已记录模型过滤的证据；冻结预算未设Token/金额上限，不是数值上限耗尽。对应题目执行约74.5秒；该时长不等于网关请求精确耗时，也不足以确认超时。旧网关吞并了底层异常细节，无法区分连接中断、超时、非JSON或其他协议错误，不推测为某一种。

缺失记录call_id=baseline:2933df89dd6146c791eac1a85f0d02c8:0:1，purpose=target_usage。Gate15/16正常、1题失败计分。随后原始Train8题正常完成，第一次diagnose执行在发出Worker模型请求前由A现有BoundExternalAgent拒绝：BudgetExhausted: Unknown external usage blocks further Agent calls。运行meter包含所有既有Target/Worker事实，故先前Gate的未知用量也会阻止Worker；这不是新反思重答的身份问题。known_calls25、known_tokens46265、incomplete_usage1，实际未知Token不能写成0。

## 本次修复范围

不修改A/B保护策略、不填造用量、不重跑或删除失败题。C可信网关补充固定枚举error_kind/error_stage、已收到的status_code、响应字节数和elapsed_ms；不保存异常正文、响应正文、URL、凭据或请求内容。旧泛化error字段保持兼容，未知usage仍未知，后续请求仍阻断。新增超时、连接异常、非JSON、HTTP部分读取四类离线测试，确认密钥与异常正文不出现在记录。

C结果页不再被最终报告生成时的started阶段覆盖已提交终态；budget_exhausted且incomplete_usage>0明确显示“用量记录不完整，保护停止”，区分数值预算耗尽。新增回归覆盖该时序。原始ACE失败与用量事实不改，只刷新派生阅读页。

## 验证与后续

59 passed / 1参考源码未挂载条件跳过（119.21s），收据.cache/validation/usage-diagnostics.xml。独立正式Linux镜像构建通过，原ACE阅读页零模型离线刷新。当前OPRO/AHE沿用已冻结镜像，不热替换；本轮无付费调用。旧请求缺少足够观测，不能靠估算补成完整记录或安全resume；后续若重跑须新目录，并继续保留旧成本。进一步确定旧请求网络根因需要服务端证据，不将诊断改进声称为已修复外部服务故障。复现命令见C第67节。

## 2026-11-16：恢复批次 ACE 结算竞态及 OPRO 总期限

此节续写同一故障记录，区分先前502与本次证据，不替代旧失败事实。stream-recovery/ace 的失败题执行311.86秒，Task配置300秒；可信代理前三次SSE调用正常（24.90/57.12/2.71秒），第四次仅留下incomplete model request预留，无HTTP状态或终止用量。因此已确认Task退出时请求仍未结算，不能将它再次断言为502或模型过滤。控制器此前在Task退出后立即读取审计、继而清理代理，既可能过早冻结未知用量，也会用泛化网关错误覆盖原Task失败原因。

修复C控制器：Task退出后仅对已发出的请求最多等待30秒结算，不增加题目执行预算、不发新请求、不接受迟到答案；超期或取消返回error_kind=unsettled/error_stage=target_exit，未知用量保留，A保护不变。网关收到HTTP状态/响应模式即安全保存；SSE只有出现finish_reason之后的合法provider usage才保存，中途累计Token不作为最终账单；缺DONE/截断仍失败，即使已有终止用量也不能把失败答案视为成功。原Task错误不再被网关错误覆盖。此修复减少可避免的未知用量，不能凭空恢复原第四次调用，也不能保证上游在30秒内结算。

OPRO身份started_at=1794558416.9242227，deadline=1794580016.9242227，相差21600秒；finished事件2026-11-13T14:27:07.482890Z。第一批约3小时，第二批候选验证时整轮6小时截止，确认是run total_timeout，不是费用或单题预算。仅SearchQA OPRO YAML调整为86400秒，为原4批各4候选留时间；Train32/Gate16/Sealed32、模型、资源、算法步数、Worker与单题预算不变。阅读页补充deadline中文解释。旧冻结输入和分数不改，不自动重跑。

Linux锁定依赖回归98 passed/1参考源码条件跳过；终止用量边界加固后受影响28项全通过。真实Docker隔离Task＋本地HTTP假模型复现客户端超时：迟到用量被收回、失败答案不计分、容器清理正常，1 passed；另标准SSE隔离Task用例通过。无真实模型调用、未改A/B、依赖或根.env、未提交。命令和收据见C第70节。

## 2026-11-16：新 Broker 的 C 侧兼容修复

此前合并将 MiniAgent 的容器入口移至公共 Broker，导致旧 C 流式网关和退出后结算不再覆盖正式路径；新底座还将确定性评分记为 metering=none，使旧阅读层误报模型用量不完整。用户明确只改 C、保持 A/B 原样，随后授权完成上述适配直到验收，不再停留于前一轮“暂不扩展”的状态。

C 新增 adapters/broker_service.py 和 broker_target.py：复用原 Broker、DockerAPI、HTTP handler、鉴权、作用域收据和原清理/归属检查。通过既有 engine 注入选择原 C 可信网关代码，Task 以相同字段协议提交冻结资源与公开题目；服务许可在 config/broker.yaml 中配置，按每题 max_tokens/max_turns 降低生效预算，超许可、错模型或错 reasoning 在创建 Task 前拒绝。并发请求通过 ContextVar 隔离临时网关配置，未修改公共网关或 Broker 实现。

Task 停止后的账单轮询由 C Broker 持久化 settlement_deadline；每次 HTTP 操作保持短请求，C 客户端复用原 execute 的鉴权与 finally 清理，内部轮询处理原客户端 15 秒请求上限与最多 30 秒结算的差异。恢复沿用原作用域、原绝对结算期限和冻结的 Task 退出码/日志。只刷新可信 audit，不重跑模型、任务或答案。取消仍走原清理；到期缺用量明确 unsettled/target_exit，不补零。清理确认前不能报告成功；父执行器超时继续由原 scope reconciliation 对账。

Compose 主服务自动依赖 C Broker 健康状态，只由 Broker 挂载 Docker socket。模型服务凭据在运行时通过既有 secret 与 uv env-file 读取，不读写或输出根 .env 内容、不复制真实凭据 JSON。Broker 从 config/broker.yaml 读取非敏感许可；自动生成的鉴权密钥放入专用卷，调度客户端只读挂载，候选容器没有该卷。修正验收发现的 secret 目标名不一致。原有 sandbox/native 服务别名保留兼容，日常只用 corsi。

C 阅读层新增 experiment_usage.py，仅对明确白名单内置确定性评分器及已验证 ACE 包装器解释 metering=none。报告保留原始账本全部字段，CLI/首页另附 usage_context，将无模型评分与真实模型漏账区分；第三方未声明评分器及 Task/Worker 未知用量仍警告，不改变底座预算和保护。模型身份列表只显示实际 Task/Worker 模型，不把空评分模型当作 Worker。既有 Docker 用例切到 Broker 测试夹具，清理只核验本次作用域，避免依赖 daemon 上其他用户容器数量。

验收边界：所有新调用使用本地 HTTP 模型替身，真实后端为 Linux Docker；不代表重新完成 DeepSeek 付费模型验收或算法收益实验。未改 A/B、pyproject.toml、uv.lock、总体设计或 figures，未格式化、静态检查、提交或推送。原有运行镜像标签不替换。
验证结果：综合离线 288 passed、最终容器及边界 30 passed；最终独立安装包 Compose 实际命令也已通过，1 次合成模型调用、6 Token，真实 Task 镜像及无挂载/清理事实可核验。精确收据、失败后补验边界见 F_20261110_1655_corsi-multi-resource-evolution 的 C Broker 收尾，复现命令见本地 C 第75节。未增加付费模型调用。

## 2026-11-16：旧 Task 镜像的 Broker 启动兼容

用户要求以新代码运行 HotpotQA AHE 剩余冻结迁移。源已结束且实际演进 Prompt/Skill，迁移必须保留源 Task 模型、预算与镜像，不能通过替换镜像绕过严格输入配对。C 的 broker_target 增加固定受信启动桥：将 Broker payload 从 /tmp/task/corsi-task-request.json 原子移动到旧版 /tmp/corsi-task-request.json，再设置同一 CORSI_TASK_REQUEST 并调用镜像内原 main。仅调整传输路径，不改变镜像、源资源或候选权限；A/B 不变。

用 corsi-native-methods:live 作为实际 Task 镜像完成 Linux Docker 本地模型回归，公共基线/GEPA/恢复/冻结迁移及预算保护共11 passed，89.31秒，收据 .cache/validation/old-task-broker-20261116.xml。独立新控制端镜像 corsi-ahe-transfer-broker:20261116 构建通过，未替换旧运行镜像标签。新建正式迁移目录，先离线配对，再1题真实冒烟，通过后32题基线与32题选中版本Sealed，不运行Train/Gate或Worker。Windows挂载发布准备目录出现权限失败且重试遇身份检查，保留原失败目录，不伪造完成；新实验改在全新Linux卷中执行，并同步可读产物至本批results。源运行只读缓存到Linux卷并核对Archive SHA，源主目录未改动。
## 提交前复查：deadline交接与阅读前缀（2026-11-16）

新增发现并修复：接近Task deadline的running回复不能交给公共客户端先行终止，否则会丢失Broker本来可以结算的终态用量。C客户端在原生命周期内持续短HTTP轮询，原Task deadline不变，取消与有限结算有护栏；调用结束清除临时回调/期限。并限制C阅读解释与成本分组只读主报告sequence内usage事件，避免并发新评分掩盖旧模型漏账。详细触发、回归与范围见F_20261110_1655_corsi-multi-resource-evolution的提交前复查。旧直连Docker/结算代码及只测它的测试已删除，当前main/Broker路径的用量、取消、清理与迟到答案检查全部保留。