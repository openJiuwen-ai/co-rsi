---
id: B_20261118_1646_execution-cleanup-windows
title: 执行收尾共享截止时间耗尽导致零次进程观测
type: B
author: longyongliu
author_email: longyongliu@huawei.com
created: '2026-11-18'
updated: '2026-11-18'
designs: []
design_note: 用户明确允许此处最小公共执行层缺陷修复；不新增接口或持久化格式，不改变归属、两次空观测和恢复失败关闭契约。
modules:
- src/corsi/kernel
files:
- src/corsi/kernel/execution/supervisor.py
- tests/kernel/test_cleanup_windows.py
---

# 执行收尾共享截止时间耗尽导致零次进程观测

固定集批次的SearchQA组件演进与GEPA均停止于确定性评分收尾。两份termination-error.json在同一秒记录Process range cleanup deadline expired、observations=0、direct_children_reaped=true，没有finished.json或result.json；GEPA最终评分进度为265/300。四条对应迁移被正常依赖守卫阻断。非模型答错或分数不提高；评分的none/unmetered记录不能当作丢失模型账单。另有HotpotQA GEPA HTTP502导致的未知Token属独立问题，不以本修复声称补账。

已确认的机制：旧_supervise在关闭接纳前创建唯一5秒截止时间，关闭登记持久化、kill/wait和读取登记共用它，confirm_empty可能第一次观测前即超时。物理环境当时为什么出现延迟尚无证据，不归因为休眠、OOM或磁盘故障。用模拟6秒的接纳/登记读取重现零观测，并验证独立窗口后两次空观测完成。

用户已明确授权execution.py/process_scope.py此处最小修复。实际仅execution.py提取私有_close_process_scope，关闭接纳、直接子进程wait、读取登记后的confirm_empty各有独立5秒等待窗口。不是授予业务执行更多答题时间；登记I/O不被描述为可硬抢占。保留PID启动身份、接纳关闭、直接子进程回收、两次完整空观测和Sandbox审计。process_scope.py及recover未改变；旧结束证明缺失仍ExecutionUncertain，不制造finished或补做持久化终态中的漏题。

验证：生命周期/恢复28 passed（8.15秒）；执行边界、日志、恢复和真实并发36 passed、15 subtests passed、1 Windows junction条件skip（118.47秒）；定点5 passed（0.15秒，其中4项与前组重复）。收据在v1_mvp/.cache/validation/cleanup-windows-rerun-20261118.xml、cleanup-compatibility-20261118.xml、cleanup-reproduction-20261118.xml。首轮直接绑定Windows源码，3秒冷启动尚未进入算子，已有用例因pids夹具不存在失败（27 pass/1 fail）；改为Linux临时源码目录后原用例通过，未放宽生产超时或删除断言。

新控制镜像corsi-miniagent-cleanup:20261118-1604，ID sha256:2beb909e98a97a183dd91e1a031ef14ac06d15f15a294f924a679a77dea4a338，从原冻结快照只叠加本修复及component batch20，保留原pyproject/uv.lock及Task/Worker镜像。两源正式doctor/prepare、输入配对通过；独立合成Train题经过真实答题、独立评分、收尾与计量，1 HTTP/951 Token，模型用量完整，价格未知。首次合成Sealed请求被终选守卫提前拒绝，无模型请求；保留失败收据，改用合成Train显式eval，不绕过守卫。

补跑目录local_runs/20261118-miniagent-fixed-recovery，6条基线只读引用原测量，2个源与4条迁移为新目录。12项配置检查通过。旧控制器仍占有队列时不启动补跑；两次核验原控制器已停止且精确run标签资源为空后，才取得唯一启动收据，最多3并发。若旧批出现其他未覆盖失败或未完成项，停止准入并重新核验，不能把这12项完成当作全批完成。原失败、账单、锁和终态保留，不提交或推送。实际记录与复现入口续C记录第98节。
## 2026-11-19：整批审计与 ACE 后续故障

用户要求检查整批并处理失败项。本轮只读审计33项正式状态、Sealed覆盖、执行收据及非none模型用量。8项已完成基线均无模型用量缺失，继续复用。HotpotQA ACE与SearchQA OPRO审计时仍运行，无终止错误或已归档不完整模型用量；不因其他作业失败而取消它们。

SearchQA ACE最终Sealed停在216/300，下一题result为TimeoutError: timed out，随后旧镜像监督器复现共享5秒窗口耗尽、observations0/empty_observations0，未产生finished.json。CLI最终returncode1。现有recover先要求finished.json，因此当前空进程观察不能替代历史证明或允许原目录直接恢复。本轮没有补造收据、删除锁或改评分分母。

另发现独立计量问题：SearchQA ACE在attempt-52-curate有一条external Worker用量complete=false，已知15556 Token，Worker返回model returned no final answer text；其原因与终止错误分别保留。HotpotQA GEPA完整Sealed300/300，但attempt-2训练probe有一条HTTP502/transport用量未知，现有可信网关证据无法补全；不从输出反推Token，不放宽验收。

对SearchQA/HotpotQA组件、两项GEPA、SearchQA ACE共5个失败/取消源作业做两次只读进程组及精确run标签容器/网络观测，当前残留为空；诊断证据不等于历史终止证明。将HotpotQA GEPA、SearchQA ACE及3条对应迁移纳入未启动的修复队列，计划由16扩为21项（8基线引用、5源、8迁移），不改变算法参数、模型、数据或公共A/B。具体阶段/准备结果见local_runs/20261118-miniagent-fixed-recovery/evidence；只有离线准备与配对全部通过才恢复preparation_passed。正式补跑仍等待原控制器释放队列，避免双重派发；没有新增真实模型调用。

本轮收尾核验：新增HotpotQA GEPA与SearchQA ACE均已doctor、offline prepare和input-pair通过；安装镜像内run_batch.py --check通过，jobs21/max_parallel3/model_calls0/launch_authorized=true，收据evidence/plan-check-20261119.json。preparation_passed已恢复true。安全监督已手动检查一次，原控制器仍运行，准入Deferred，没有正式补跑或新增模型调用。补跑自动首页文案已同步全部5源范围，监督提示已更新21项依赖，避免后续遗漏及误将旧失败当成功。旧SearchQA ACE总表running来自summarize子进程（模型run进程已退出），不手工改原状态。当前仍运行的HotpotQA ACE/OPRO继续，无整批终止操作。

