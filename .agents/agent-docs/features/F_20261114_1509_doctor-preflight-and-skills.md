---
id: F_20261114_1509_doctor-preflight-and-skills
title: 环境预检、受管范围与使用 Skill 实施
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules:
- src/corsi/kernel
- src/corsi/adapters
- src/corsi/run
- src/corsi
- .agents/skills/corsi-adapter
- .agents/skills/corsi-experiment
files:
- src/corsi/kernel/execution/process_scope.py
- src/corsi/kernel/execution/preflight.py
- src/corsi/kernel/execution/supervisor.py
- src/corsi/kernel/recipe.py
- src/corsi/kernel/assembly.py
- src/corsi/substrate/process/supervision.py
- src/corsi/substrate/process/_parent_guard.py
- src/corsi/doctor.py
- src/corsi/doctor_probes.py
- src/corsi/cli.py
- src/corsi/run/experiment.py
- src/corsi/run/experiment_run.py
designs:
- D-20261105-1420-kernel-runtime
- D-20261105-1541-recipe-assembly
- D-20261105-1721-unified-cli
- D-20261109-1053-corsi-readable-experiments
- D-20261114-1123-corsi-doctor
- D-20261114-1126-corsi-usage-skills
updated: '2026-11-14'
---

# 环境预检、受管范围与使用 Skill 实施

本次在 12cdf868 基线的工作区实现启动前校验和 doctor，补齐进程范围关闭与旧结束记录复查，并提供两个使用 Skill。原有 GEAR 材料与 AGENTS 个人接入区块不属于本特性交付范围。新增行为按 S_10、S_11、S_12、S_20 核对，实际验证与限制分别记录在下文。

## 1 实施与决策

Runtime 将启动许可、进程身份登记及范围关闭集中到 process_scope。异步启动通过非阻塞文件锁等待，避免同一事件循环被另一启动请求阻塞；启动前保存 pending 记录，身份登记完成后删除，启动方中断留下的 pending 会阻止结束确认。原生 guard 等父进程完成登记后才接收启动许可，并在创建业务子进程时再次检查关闭状态。

Linux /proc 与 macOS libproc 返回进程组、启动身份和存活状态，ps 仅作原生后端不可用时的回退。监督器关闭登记后终止受管范围，直接子进程回收并连续两次完整观测为空才保存结束证明。已经确认结束的子范围保留身份记录并标记 confirmed_empty，避免向历史组号发送信号。旧 finished.json 缺少证明时先重新观测，复查写到单独文件，原记录不变；发现存活成员或未知归属时停止。

Recipe 的数据检查与组件检查通过 components 参数区分。正式装配仍强制自检及组件校验，数据模式不是跳过启动预检的开关。Experiment 先生成内存 Recipe 和资源计划，再检查组件、凭据、固定缓存清单及目录；全部通过后才创建实验树。同一次 Experiment 命令在内部传递已校验的内存计划，准备、初始化和运行不重复执行自检或组件检查；公开 Recipe 装配入口仍独立强制预检。准备生成的 Recipe 必须与内存计划一致。恢复校验在刷新日志和阅读文件之前执行，缺少必需环境时已有树保持不变。零次演进不要求未使用 Worker 的凭据。

CLI 维护唯一退出码映射。doctor 的静态和主动检查通过 mode 区分，config/environment 分类通过 kind 交给 CLI，JSON 独占 stdout。模型探测使用一次 OpenAI-compatible 请求，不重试；容器探测只创建和删除显式指定的本地镜像容器。用户在本次对话确认了 5 秒自检、5 秒独立清理、30 秒主动探测及 16 token 输出上限。

## 2 Skill 与模板

corsi-adapter 保存 Target、Benchmark、Worker、Recipe、components 声明及离线测试六个模板。Target 读取快照资产，Benchmark 保存私有答案，Worker 为确定性替身。测试通过公共装配与评估入口执行这些资产，使用进程内及子解释器网络拦截，不回退真实模型。

corsi-experiment 引用同一份模板和契约入口，区分新实验、恢复、只读报告与派生报告刷新。validate 使用 doctor --components，没有新增 validate 子命令。两个 Skill 按相邻目录安装，契约从目标 CORSI_ROOT 定位，安装位置不被当作业务仓库。

## 3 行为验证

本机为 macOS arm64、项目 Python 3.13.14。进程测试使用真实子进程；模型调用测试使用回环 HTTP 替身，不调用付费服务。项目禁止格式化和静态检查，本次未运行这些工具。

相关回归覆盖 Runtime、原生进程、Recipe、装配、CLI、Experiment 和 doctor，结果为 135 passed、1 skipped、15 subtests；跳过项为 Windows junction。随后范围关闭调整的针对性回归为 33 passed，Linux 容器 Runtime 回归为 13 passed。同命令计划传递调整后，Experiment 配置、阅读视图及真实 HTTP 集成回归为 45 passed。相对路径修复后的 CLI、Recipe、装配及 doctor 回归为 78 passed；增加同命令自检计数断言后的集成及配置检查为 19 passed。上述命令均以退出码 0 结束，计数包含重叠，不合并为独立用例总数。独立验证已完成：最终源码重新构建的临时 wheel 安装后的 doctor --active；两个 Skill 复制到独立目录后的模板测试（2 passed）；使用已有 texlive 镜像的真实 Docker create/rm，删除后按测试容器名独立查询为空。镜像没有下载，测试容器已删除。

复现相关回归时，在 `CO-RSI/v1_mvp` 激活 `.venv`，设置 `PYTHONPATH=src:.`。本机回环测试还需仅对测试命令移除代理变量。最后两组命令为：

```bash
python -m pytest tests/integration/test_cli.py tests/integration/test_recipe_assembly.py tests/integration/test_doctor.py tests/kernel/test_recipe.py tests/kernel/test_recipe_registry.py -q
python -m pytest tests/integration/test_experiment_output.py tests/test_experiment_config.py tests/test_experiment_output.py -q
```

同命令计数断言位于 `test_generated_experiment_public_cli_run_audit_refresh_and_resume`，分别检查 prepare 和 resume/run 每次只增加一次真实自检。Runtime 的本机收尾检查覆盖 `test_process_scope.py`、`test_execution.py`、`test_jiuwenswarm_process.py` 和 `test_doctor.py`；Linux 容器检查前两项。

回归中发现并修复：恢复误读原价格文件、重新校验覆盖原组件指纹、异步锁阻塞事件循环、可变登记状态误用不可覆盖写入，启动范围绑定失败时清理访问未初始化身份，以及数据模式丢失 Recipe 基准目录。最后一项由 CLI 中断测试发现：插件的相对日志路径被解析到 run 目录，修复后保留原始基准目录。失败后重跑对应场景。原 Experiment 集成测试只替换数据准备，现在同时声明对应的合成 Recipe 和无外部数据的资源计划，保持真实解析、组件校验、Runner、HTTP 替身及报告链路。阅读视图单元测试使用伪造归档，其 preflight 使用显式替身；启动校验的实际行为由独立集成测试覆盖。

本机继承的 SOCKS 代理缺少 socksio，曾阻断回环模型测试；只在测试子进程去掉代理变量后重跑，未改全局代理或依赖。容器没有 ps 时，Linux 进程存活断言改为直接读取 /proc，macOS 保留独立 ps 断言。

## 4 限制与交付边界

不支持原生 Windows 正式执行，不提供 cgroup/Job 强隔离或文件/网络安全沙箱。插件按可信代码执行。旧记录如果无法重建归属仍会停止；复查只证明当前状态，不补造历史观测。

模型探测首批支持 OpenAI-compatible 接口。doctor 的付费模型主动探测尚未真实联调；后续 Pi 适配试验的真实调用证据见第 5、6 节，不能代替其他 Agent 服务验收。单题替身及离线模板验证不代表实验收益。Linux 使用现有镜像、只读挂载代码及本地纯 Python 测试依赖验证 Runtime，不等于完整 Linux 发布环境验收。设计保持 active/in-development，待用户验收后再归档。


## 5 MiniAgent 真实适配验证与 Skill 修订

用户要求以真实 harness 和尚未适配的 benchmark 检查 Skill。独立工作副本中由 MiniAgent 读取 corsi-adapter，使用 Pi CLI 1.5.2 和 BBEH 完成适配，164 轮结束；开发预算为 500 轮、每次输出 64000 tokens、无整体时间上限。原 Skill 快照、任务、源码版本及轨迹保存于 `.agents/local/skill-e2e-pi-bbeh/`，未把适配实现合入主框架。实际基线哈希核对未发现工作副本既有框架文件变化。

MiniAgent 的 39 项离线测试由主会话独立重跑，39 passed，退出码 0。真实 BBEH 共 3 次调用：Gate 输出额度耗尽、Train 由于适配器用量解析缺陷作废、Sealed 完整评分为 0；另有 2 次非 BBEH 接线探测。用量解析随后以离线用例修复，未重跑真实题，因此不能宣称全部真实评估通过。开发环境缺失 socksio 和启动器将“未发现 MAJOR_BLOCKER”误判为阻塞属于验证设施问题，均已修复并保留原始记录。

按已核实证据修订 Skill：区分模板顶层模块与包式导入路径，说明 run 的隐含 Gate baseline 调用，补充真实后端的用量与失败语义、Sealed 约束及两个 Skill 的职责。未将 SnapshotHarness 的再次归一化行为扩展为所有 Adapter 的要求。doctor 按字段名推断插件输入的潜在边界问题保留待复现，不写成新的契约。两个 Skill 元数据检查通过；修订后的 Skill 尚未重新完成真实模型前向验证。

输入资源误报的后续修复见 [B_20261114_1736_declared-input-resources](../bugfix/corsi/B_20261114_1736_declared-input-resources.md)。组件显式声明、Experiment 准备前后检查及本次回归证据以该记录为准；上文保留此前阶段的验证事实。

## 6 修订后的 Skill 隔离复验

在 `.worktrees/skill-revalidation` 中，MiniAgent 使用修订后的两个 Skill 完成 Pi SDK 与 BBEH 的 Experiment 注册、数据准备、适配和实验启动。操作系统沙箱禁止读取此前适配目录、运行记录和 Git 历史；工作区保留当前框架与经过历史案例去除的 Skill 副本。开发预算仍为 500 轮、每次最多 64000 输出 token、无整体时间上限。

两组真实任务共 4 次 Target 执行：Gate 2 题均答错，Sealed 2 题中 1 题答对；两份报告均显示评估完成、覆盖率 1、无设施错误。2 次响应耗尽 8192 输出额度，说明启动和评分链路成立，不证明输出参数适合该任务。实际调用的缓存 token 均为 0；非零缓存语义只有替身验证，不能称真实缓存场景已验证。适配实现保留在隔离 worktree，未纳入主框架交付。

用户明确本轮验收只要求根据 Skill 完成适配接入并启动实验，不要求完整实验流程或全量回归。主会话核对两份实际报告后按该范围认定完成。全量测试按用户指令中断，随后 MiniAgent 被主动停止，退出码 130；不将取消解释为适配失败，也不宣称全量测试通过。隔离工作区初始遗漏 tools 和部分配置文件，由主会话补齐，属于验证准备问题。

根据本轮结果及用户明确要求，Skill 改为默认采用模型与当前 API 支持的最大输出长度，再结合用户约束、上下文容量和实际结果调整；移除按任务类型给出的较小输出起点，保留两类预算与实际请求值核对。该最后一项措辞修订完成内容检查，未再启动真实模型复验。原始运行与隔离记录保存在 `.agents/local/skill-revalidation/` 和 `.agents/local/skill-revalidation-audit/`。
