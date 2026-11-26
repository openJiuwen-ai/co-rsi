---
id: B_20261119_1951_evaluation-deadline-broker-recovery
title: 评分外围计时误判、进程退出观测与 Broker 清理审计恢复
type: B
author: longyongliu
author_email: longyongliu@huawei.com
created: '2026-11-19'
updated: '2026-11-20'
designs: []
design_note: 用户明确要求修复已定位的两处公共路径；局部修复既有时限与恢复语义，不新增协议或持久化格式，无独立 D。
modules:
- src/corsi/kernel
- src/corsi/substrate
files:
- src/corsi/kernel/execution/supervisor.py
- src/corsi/kernel/evaluation/managed.py
- src/corsi/kernel/execution/process_scope.py
- src/corsi/substrate/evaluation/evaluator.py
- src/corsi/substrate/sandbox/client.py
- tests/kernel/test_evaluation_timeout_boundary.py
- tests/kernel/test_process_scope.py
- tests/support/evaluation.py
---

# 评分超时与清理审计恢复

## 故障与依据

冻结批次 20261119-miniagent-fixed-restart：HotpotQA GEPA 的 Sealed 第 248 项和 HotpotQA ACE 的 attempt-15-reflection-0 Train 都在 grade 阶段触发设施失败。评分 Worker 分别约 1.20、5.54 秒返回，均早于执行截止时间，且 finished.json 有完整终止证明；Evaluator 的外围耗时却为 11.47、15.31 秒，超过配置的 grading_timeout=10。外围计时包含调用事实落盘、进程启动、恢复和收尾，第二次限时检查覆盖了已取得的有效结果。GEPA 保留 300 分母：247 有效、1 错误、52 未开始，不是完成的最终成绩。

SearchQA ACE 的 attempt-4-reflection-0 diagnose Worker 失败原因为 Broker delete HTTP408，ProcessExecutor 终止已确认，本地 scope 的 cleanup_confirmed=false 且无 audit_saved。Broker 后续已自动清理，原 task/gateway/network 均不存在；持久 interrupted_audit 保存 2 次调用、24492 Token、完整用量且无违规。此处是清理通信与审计恢复未完成，不是同一评分故障。408 的具体 Docker 操作无足够历史日志，不能断言；服务把 TimeoutError 统一映射为 408，Docker API socket 原限时为 5 秒。

诊断摘要及引用哈希：local_runs/20261119-miniagent-fixed-restart/evidence/failure-diagnosis-20261119.json。原始失败、评分、用量和终态未修改。

## 修复决策

ManagedEvaluation 声明由 ProcessExecutor 实施截止时间。Evaluator 对该桥接不再执行外围重复限时判定，仍记录实际 elapsed；直接调用适配器保留原外围时限。ProcessExecutor 在恢复成功结果时校验有限的 Worker ended_at 不晚于持久请求 deadline，阻止监督观察延迟导致逾期结果漏过；不重写 result.json。真实 grade timeout 仍为 fatal、不可重试，并保留进程终止检查。

BrokerClient 只对幂等 delete/logs 的暂时 HTTP408/429/500/502/503/504、连接或 HTTP 传输故障最多尝试三次，沿用每次 15 秒 socket 超时，退避 0.2/0.4 秒。create/start/wait、鉴权/所有权错误、非法 JSON 和响应超限不重试。重试耗尽恢复原 SandboxError 分类；cleanup_confirmed 与 audit_saved 分别落盘，缺任一证明仍失败关闭；不重发模型任务，不补造或重复账单。

候选为 HEAD 2ab8b2f 上本文件列出的工作区差异；保留其他窗口的 Harness 组织及中性命名改动。对应规约 S_05、S_10 仅澄清现有限时与恢复边界。

## 验证与部署边界

首轮 Linux 离线回归 102 passed；补充清理/审计回归 18 passed。最终候选核心回归 103 passed（timeout-cleanup-final-20261119.xml），公共 CLI、冷恢复、Worker 与流式用量回归 82 passed（timeout-cleanup-public-flow-20261119.xml），合计 185 passed，零失败与跳过；不重复累计前两轮。收据在 .cache/validation/。用例使用真实受管进程及本地 HTTP Broker/模型替身，不调用付费模型。

回归验证：方法截止前返回、调用方延迟记账时保留有效评分；直接调用的限时仍生效；真实 grade timeout 仍 fatal；监督延迟下的逾期完成结果仍拒绝；恢复不重写原结果。真实本地 HTTP 重现 Docker 删除已执行但响应超时，确认重复 delete 不重发任务；暂时 logs 失败可恢复，连续清理或审计失败仍保留阻断，后续同身份恢复仅保留一份用量；HTTP403 不重试。自检范围限定本次四个生产文件及三项测试文件；未执行格式化、静态检查或付费模型实验。

首次修复验证阶段未热替换或重跑旧批次。随后用户明确确认受控停止、准备新镜像并逐项判断恢复；旧失败记录不会因源码修复自动变为成功，不修改原运行的冻结身份或绕过旧终态与恢复守卫。

## 受控停止与补充退出竞态修复

SearchQA AHE 的 attempt-2 candidate-train 在 grade 返回后、生成结束证明时失败；原 result.json 的 started/ended 为 1795085894.291/1795085894.381，termination-error.json 记录 Process observation failed (ProcessLookupError)。procfs 枚举得到 PID 后，进程恰好退出时 read_text('/proc/<pid>/stat') 除 FileNotFoundError 外还可能抛 ESRCH/ProcessLookupError。原读取器只处理前者，因而把正常消失误作观测能力失败。修复仅在该 stat 读取点将两者同等视为进程不存在，权限和其他异常仍向上抛出；其他活跃成员仍保留，结束确认仍须两次完整空观测和直接子进程回收。44 项针对性回归通过，包括强制复现退出竞态、存活成员不得丢失、权限错误仍阻断。

先禁用并停止原十分钟监督任务，再向已核验 PID 的控制器发 SIGINT，取消尚未派发项。模型/受管子任务退出后，旧 CLI 持续读取报告，随后仅对原控制器有界 Docker stop；其 --rm 容器已消失。按 10 个源 run_id 和 5983 个精确沙箱身份做两次独立观测，专属容器和网络均为空。Broker 的已知用量汇总为 6288 次调用/18672841 Token，7 条缺审计或不完整记录继续未知，不推断为零。核验完成后停止本批独立旧 Broker，持久审计与镜像保留；未向 Jiuwen 服务发送停止或清理请求。证据 controlled-stop-confirmation.json、controlled-stop-scopes.json；这些只证明当前资源已停止，不能替代历史 finished.json。原 batch-status 的未完成 running 投影不手工改终态，README 增加停止收据说明。

冻结当前项目 808 个明确文件，未读取或复制 .env。首轮构建在冻结准备尚未完成时被提前触发，未产出镜像；首次实际构建又被安装包回归发现 COPY 叠加保留旧源码的问题（199 passed/1 failed）。保留失败候选，清理仅派生镜像内的 /opt/corsi-build 项目目录后重新 COPY，未删除宿主文件。r2 新标签 corsi-miniagent-fixed:20261119-2010-r2；运行镜像与同 wheel 验证镜像均核对 232 个安装文件，旧入口遗留为零，MiniAgent agent check ready=true；安装包离线回归 200 passed，零失败/跳过。收据 installed-runtime-regression-r2.xml 和 runtime-wheel-check-r2.json；未使用源码 PYTHONPATH 替代 wheel。

部署副本仅在 miniagent Harness YAML 中替换 3 处 Task/Worker 镜像引用；10 种源实验配置解析通过，排除镜像引用后与冻结配置完全一致，仍为固定 Train/Validation/Test=100/50/300、组件 batch20，其余方法预算未变。新 Compose 使用独立名称和 state/auth 卷，默认 --help，config --quiet 通过，未启动新 Broker 或模型实验。旧 8 项基线与 3 项源结果保留；6 个未完成源需在冒烟及配对检查后用新目录，HotpotQA GEPA 保留已完成且选中初始版本的选择，不默认重跑搜索；旧来源和新 AgentTarget 的身份差异仍须通过严格兼容检查，不能强行迁移或引用基线。

操作资产位于 local_runs/20261119-miniagent-fixed-restart/.maintenance/fixed-runtime-20261119-2010/，准入清单为 evidence/next-run-readiness.json。当前无新付费运行、无提交推送；准备完成与真实模型冒烟通过分别记录。

## 2026-11-20 本地交付复查

全量回归发现旧迁移器的 mutate 回调请求没有 deadline，直接读取新字段会破坏历史恢复。现仅对旧请求与结果的精确字段集合保留原语义，先验证身份及完整终止证明；不改写旧文件、不补造时间。当前请求缺 deadline、None、NaN 或布尔值均拒绝，正常当前结果仍校验 ended_at。最终安装包的截止时间及旧迁移两文件20项全部通过，收据local_runs/20261120-local-delivery/final-delta-regression.xml（该轮其余失败仅为随后修正的配置路径断言）。首次新增测试的夹具错误已更正，初次失败收据保留。
