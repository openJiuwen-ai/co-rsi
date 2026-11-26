---
id: B_20261125_1743_shared-context-probe-validation
title: 共享只读任务文件导致Agent不可读与探针提前拒绝
type: B
author: guoyork
author_email: yongkang_guo@pku.edu.cn
created: '2026-11-25'
updated: '2026-11-25'
designs:
- D-20261125-1157-tree-parallel-exploration
modules:
- src/corsi/adapters/workers
- src/corsi/adapters/benchmarks/cannbench
files:
- src/corsi/adapters/workers/agentic/workspace.py
- src/corsi/adapters/benchmarks/cannbench/operator_probe.py
- tests/substrate/test_snapshot_projection.py
- tests/adapters/benchmarks/cannbench/test_public_validation.py
---

# 现象与正式证据

4GB IRN实验cann-irn-tree-20261125-163837于17:33:47正常退出，无OOM，无有效候选。四个实现Agent实际都提交了探针：分支0共4次（2次全量）、分支1共11次（7次全量）、分支2共2次（1次全量）、分支3共3次（2次全量）。17次返回invalid_request_or_measurement_unavailable，3次因重试耗尽调用预算。主要拒绝耗时约1至3毫秒，未执行服务器编译或正确性。Agent日志明确记录context符号链接不可读及平台回执失败；分支1因此回退原源码，其余三分支无匹配最终源码的通过回执。

证据位于原卷对应executions/<id>/artifacts/profiling-probe-*.json及agentic-session.json。分支0执行616346f289e20b07341f211715369e10c2182569b0157b7e9e5b7cf803a0d321；分支1执行645457fa605807984e88a19f11eec351a81976390de9bf63f49b7f88b8ada55f；分支2执行92cdeb75c8ec60ac00d2a597972a28f5bc53956466a0330096fd9001dbf8c0c8；分支3执行2d25a401909904ad234feeecc48bbb17e3adb3cf1fa6f5b22a27130b2de8d9f5。

# 根因

共享文件修复遗漏组合路径：缓存mkdir(mode=0755)被生产umask077收紧为0700，原检查只验证root归属与不可写，没有确认隔离UID能读取。原卷只读核查/work、/work/tmp权限均0711，缓存目录0700，归属root。此前测试只检查不可写及链接匹配，未测Agent实际可读与严格umask。

同时CANNProbeSession.query调用scan(workspace,max_bytes)未传共享链接表；只有最终delivery扫描传表，因此探针在扫描context链接时触发InvalidOperatorOutput。该异常名不以Error/Exception结尾，被公开错误白名单过滤成空日志，Agent无法定位平台失败。此前共享测试直接传表，探针测试使用普通文件，两者均未覆盖组合路径。

# 修复与范围

在缓存归属/安全检查后显式chmod0755，文件仍root拥有0444。scan缺省从本进程staging登记表取得该工作区的可信链接，探针与交付使用同一精确目标及字节校验；未登记链接仍拒绝。平台异常经过脱敏后以PlatformError前缀送入公共日志过滤器，额外提供error_type，保留错误而不放开任意输出。保留完整公开正确性准入，不为历史失败伪造通过。

# 验证

Linux512MB受限容器26项定向回归通过（6.23秒），包含快照投影、共享、完整正确性和探针。补强真实前置条件（已有0700缓存、umask077、隔离UID实际读取）与staging到完整探针/匹配交付回执路径，2项通过（2.75秒）。恶意未登记链接被拒绝且回执包含错误，未调用真实模型/NPU或重跑完整实验。旧运行归档不改写，当前源码挂载的新运行可使用修复；未重建镜像，未提交代码。
