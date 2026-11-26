---
id: B_20261116_0939_continuous-session-recovery
title: 连续会话首轮初始化恢复与 ACE 组合修复
type: B
author: yumotu
author_email: 924602224@qq.com
modules:
- src/corsi/adapters/workers/continuous_session
- tests
files:
- src/corsi/adapters/workers/continuous_session/manager.py
- library/operators/optimize/continuous_session_mutator.py
- src/corsi/adapters/workers/continuous_session/drivers/jiuwenswarm.py
- tests/adapters/workers/continuous_session/test_continuous_session_manager.py
- tests/library/operators/optimize/test_continuous_session_mutator.py
- tests/adapters/workers/continuous_session/test_continuous_session_jiuwenswarm.py
- tests/integration/harness/test_continuous_session_recipe.py
designs: []
design_note: 用户授权修复连续会话审查中发现的问题并准备 PR；在既有算子和 Jiuwen Driver 内补齐恢复条件与 ACE 配套元数据，不修改通用调度或新增独立设计审批。
---

# 连续会话首轮初始化恢复与 ACE 组合修复

## 现象、根因与修复

本记录续接 [连续会话实施记录](../../features/F_20261115_1702_continuous-session-mutator.md)，
当前契约维护在 [S_15 连续会话与 Driver](../../specs/corsi/S_15_agent-components.md#显式连续会话与-driver)（原 S_19）。

1. 首轮创建 `native/data/config` 后，配置读取或父本复制中断，即使尚未派发模型也会留下初始化目录。
   旧回执只根据“未派发且无旧 session”返回 `safe_to_resume=true`，管理器保存 ready；
   下一新 attempt 却将遗留目录判为 unclaimed storage，持续失败。未知非空目录也会被错误标为可继续。
   现于检查目录为空并认领后记录设备号和 inode；仅在首轮同步失败且从未派发时，确认身份未变再删除本轮初始化目录。
   已不存在或未认领但仍为空的目录可继续初始化；未知非空目录、目录替换、symlink 或清理失败均保留现场并返回不安全回执。
   清理异常不会覆盖原始准备错误；派发后的目录及已有会话不进入该清理路径，失败 attempt 不重发。
   未采用无条件删除 native 或自动新建替代会话，避免丢失已有/不确定会话。

2. ACE Kernel 实际向 Mutate 传递 `attempt-N-tally`，管理器身份校验却只接受普通、reflection、curate 等形式。
   现补齐 tally，同时保持 batch sibling 拒绝。正式 Recipe 回归还发现 Kernel 要求单个 instruction 优化对象声明，
   而连续算子未接收 `optimization_object`，因此仅修正正则仍不能完成组合。
   现由连续算子单独接收并校验该可选声明，将其纳入绑定和提示，并传递 Kernel 给出的 `ace_phase`。
   通用 AgenticMutator、Kernel、ACE 原生 updater、Select/Gate 与默认注册表均不变。
   该适配验证 ACE 调度和连续 Mutate 的组合，不把 Agentic 修改等同于原 updater 的确定性 tally/ADD 算法。

## 回归证据与适用范围

候选为 `codex/corsi-continuous-session` 的未暂存工作区，比较基线 HEAD 为
`5c591401516bc732a70dd5bec8f923d86f98d952`。修复前文件摘要保留在
`CO-RSI/v1_mvp/local_runs/continuous-session-pr/migration-verification.json`，修复后摘要另记于 `fix-verification.json`。

修复前新增回归得到 7 failed、2 passed，分别暴露 tally 拒绝、初始化残留、未知目录和错误 ready 状态；
优化对象正向配置用例另行失败，正式 ACE 入口也复现该 Unknown field。负向证据为同目录的
`fix-red-unit.xml`、`fix-red-object.xml`、`fix-red-ace.xml`，没有模型调用。

使用已有 Python 3.12 依赖环境，`PYTHONPATH=src:.` 显式指向当前工作区，
`PYTHONDONTWRITEBYTECODE=1 python -m pytest -q -p no:cacheprovider`，参数包括 manager、driver、mutator、
Jiuwen、原 AgenticMutator、正式连续 Recipe、原生 opt-in 与原 ACE 集成测试。
合并结果为 **131 passed、1 skipped，176.44 秒**，证据 `fix-final-tests.xml`。
默认跳过项是需要专用环境的原生测试，随后单独执行以下断网原生验证，不将跳过当成通过。

覆盖首轮配置读取和父本复制中断后下一新 attempt 正常启动；未知目录、清理失败和目录/symlink 替换均阻断且保留数据；
故障没有模型派发，父本未被改写，原始错误保留。已派发失败不会清理原生现场。
正式 ACE 入口验证 tally/curate 共用同一 session，curate 从 tally 更新后的父本开始，提示包含阶段和对象声明；
恢复已结束 run 不重复派发。优化对象形态、规范相对路径、归一化幂等及声明变更后的绑定拒绝也有回归。

复用镜像 `corsi-continuous-native-test:local`，当前代码只读挂载，在 `--network none --read-only` 容器中
运行固定 Jiuwen/Core 原生双轮，模型为容器 loopback 上的确定性协议替身。结果为同一 session、
第二轮含前轮用户及助手消息、读取新父本，持久消息数 15 → 30，5 次 run/query 的所属进程均确认停止。
测试容器退出码 0；实际付费模型调用为 0。证据为 `native-smoke-fix-final/run/` 的原始报告及请求记录。

当前代码重新构建 wheel 并安装到独立验证环境，从 `/private/tmp` 移除 PYTHONPATH 后执行安装版 dispatch 的
tally/curate 双轮；独立读取父本与交付，并检查单 instruction 声明归一化及生产文件与 wheel 字节一致。
证据为 `wheel-dispatch-smoke-fix.json`；它使用显式离线扩展，不替代上述 Jiuwen 原生验证。

## 资料同步、边界与复查

S_19 和 library README 补齐初始准备失败的清理归属、blocked 条件、tally 身份与 ACE 对象声明；
实施记录保留旧验证结果并链接本记录。文档索引由仓库同步脚本生成。

所有本次变更仍未提交、未推送、未创建 PR。未运行真实模型或长对话压力试验；
历史策略仍为 best_effort，不保证上下文永不压缩，已有会话或不确定派发仍需人工核查。
代码、Driver、固定原生依赖、配置或进程监督环境变更后重验相关范围；不将本次定向结果描述为全仓测试通过。
