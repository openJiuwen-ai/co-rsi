---
id: F_20261120_1441_cannbench_diagnosis_plan
title: CANNBench 诊断计划交接
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules:
  - src/corsi/contracts
  - src/corsi/kernel
  - src/corsi/adapters/benchmarks/cannbench
  - library/operators
  - examples/cannbench_operator
  - containers/cannbench
files:
  - src/corsi/contracts/interfaces.py
  - src/corsi/contracts/models.py
  - src/corsi/contracts/validation.py
  - library/operators/diagnose/cannbench.py
  - library/operators/optimize/cannbench.py
  - library/operators/optimize/cannbench_plan.py
  - library/operators/optimize/cannbench_probe.py
  - src/corsi/kernel/state/history.py
  - src/corsi/kernel/recipe.py
  - src/corsi/kernel/runtime.py
  - src/corsi/kernel/execution/worker_model.py
  - src/corsi/orchestration/operators.py
  - src/corsi/adapters/benchmarks/cannbench
  - src/corsi/adapters/shared/project_bundle.py
  - examples/cannbench_operator/cannbench_product.py
  - examples/cannbench_operator/knowledge
  - containers/cannbench/Dockerfile
  - containers/cannbench/compose.yaml
  - pyproject.toml
  - tests/kernel/test_history.py
  - tests/integration/packaging/test_cannbench_resources.py
  - library/operators/diagnose/gepa_reflection_diagnoser.py
  - library/operators/diagnose/opro_history_diagnoser.py
  - library/operators/diagnose/paper.py
  - library/operators/optimize/ace_playbook_updater.py
  - library/operators/optimize/llm_patch_mutator.py
  - library/operators/optimize/native_agent.py
  - library/operators/optimize/paper.py
  - library/operators/optimize/resource_evolution.py
  - library/operators/optimize/rrsi_patch.py
  - library/orchestrators/ace/orchestrator.py
  - src/corsi/kernel/execution/supervisor.py
  - src/corsi/migration/builtin_compatibility.json
  - tests/contracts/test_validation.py
  - tests/integration/pipelines/test_cannbench_product.py
  - tests/kernel/test_strategy_inputs.py
  - tests/library/operators/diagnose/test_ahe_debugger.py
  - tests/library/operators/diagnose/test_history_queries.py
  - tests/library/operators/diagnose/test_method_diagnosis.py
  - tests/library/operators/diagnose/test_paper_diagnosis.py
  - tests/library/operators/diagnose/test_raw_passthrough.py
  - tests/library/operators/optimize/test_cannbench_agents.py
  - tests/library/operators/optimize/test_rrsi_proposal.py
designs: []
design_note: 会话确认公共报告迁移及 CANNBench 双 Agent 方案，未单独建立 D 文档。
---

# CANNBench 诊断计划交接

## 公共报告迁移

公共诊断报告使用 summary 保存摘要（可用 Markdown），并增加可选文本 plan。新报告写入 summary，解码历史记录时转换旧键。ACE Updater 的源码差异仅涉及摘要属性名，已逐字节比对后刷新已审阅迁移规则的目标摘要。CANNBench 诊断保存经校验的方案 JSON，实施算子从 plan 读取，沿用父快照与目标身份校验和模型输入投影。旧报告缺少字段时使用默认值 None，历史 CANNBench 摘要不能作为新实施器的计划输入。已有运行恢复继续受实现身份约束。

验证覆盖基础报告、无效和缺失计划、跨进程编解码和实施提示投影，以及诊断源文件保护。运行 tests/contracts/test_validation.py、tests/library/operators/optimize/test_cannbench_agents.py、tests/library/operators/diagnose/test_cannbench_diagnosis.py 和 tests/integration/pipelines/test_cannbench_product.py，52 项通过，完整 Linux 容器用例因环境要求跳过。


## 切换诊断后端与资源归位

Diagnose 创建临时 MiniAgent Harness，用会话专属工具读取可见父本、阶段历史和只读知识包，按需调用受管测量。Optimize 继续使用 WorkSwarm，校验父本身份和方案执行字段，按实际差异交付源码。两个阶段共用正式 Benchmark 的测量配置。Benchmark 适配器维护反馈、profiling、隔离微实验和返回结果。官方用例维护知识包和查询实现，Kernel 提供历史分页。阶段行为见 [S_17](../specs/corsi/S_17_cannbench-product-tuning.md)。

默认配方启用事实型经验，使直接调用官方入口时也有历史可查。统一镜像可配置经验模型。MiniAgent 会话注册专用工具，现有 MiniAgent 默认工具仍由原 Harness 声明。镜像从私有模型配置解析诊断连接，实施继续使用既有 UID 隔离。两个阶段的运行身份分别包含实际使用的算子、工具、知识包和测量实现。

本地 profiling 使用平台进程超时和当前 Python 解释器。SSH 路径继续在验证机侧设置命令时限并运行数值投影。两种阶段工具共用 case 校验、预算、缓存和可见结果。

## 双 Agent 验证

- 在独立 worktree 保留已完成的公共报告改动。迁移前相关测试为 14 项通过、1 项因 Linux 镜像要求跳过。固定夹具上的历史摘要、公开记录内容、知识命中和正文以及实施字段，迁移前后均一致。
- 本地替身经正式产品配方执行基线和两轮演进。MiniAgent 在同一会话接收历史、知识、父本源码和受管测量的结果。自动 profiling 与主动测量的 kernel 结果一致。WorkSwarm CLI 协议替身按选定方向提交源码，第一轮接纳，第二轮因评分回落被拒。第一轮在诊断提交后中断，恢复复用已提交报告。归档记录两次诊断共 13 次模拟模型调用及两次独立实施会话。
- 构建 wheel 后在仓外环境加载官方 CANNBench CLI、知识构建入口、资料与测量代码。仓外打包验收共 4 项通过。Compose 使用示例挂载与占位凭据完成配置解析。
- 定向回归 31 项通过。广泛回归通过 648 项，另有 9 项因外部参考源码或 Linux 运行环境缺失而跳过。3 项进程清理测试在原工作区和本 worktree 都因沙箱禁止 `ps` 失败，切换到允许 `ps` 的环境后复跑全部通过。
- 生产镜像、实际 WorkSwarm 模型及 Ascend 950DT 验证机仍待联调。本机缺少镜像引用的固定 CANNBench 基础镜像。


## 检视修复

配方的受管组件检查读取 Diagnose 和 Optimize 的版本化计划格式声明。默认 CANNBench 组合和另一份独立实现的合规 Diagnose 通过装配。仅提供摘要的 RawPassthrough 与 CANNBenchMutator 配对时，创建运行目录前返回组件错误。Optimize 入口继续检查实际计划和父本绑定。

公开经验页长由框架历史服务控制。初始摘要设为 1024 字符时，MiniAgent 仍可以无参数列出历史并续读详情。诊断工具按模型收到的 schema 校验参数类型，错误结果指出字段和期望类型。回归中模型先提交 `query: null`，收到错误后使用有效查询，同一会话继续提交了诊断报告。

本轮定向回归 74 项通过。公共契约及 ACE、GEPA、OPRO 回归另有 96 项通过。仓外安装验收在独立环境复跑通过。
