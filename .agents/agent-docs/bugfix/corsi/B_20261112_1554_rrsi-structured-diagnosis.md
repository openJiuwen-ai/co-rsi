---
id: B_20261112_1554_rrsi-structured-diagnosis
title: RRSI 结构化诊断兼容与高阶组合修复
type: B
author: yumotu
author_email: 924602224@qq.com
created: '2026-11-12'
updated: '2026-11-12'
modules:
- library
- tests
files:
- library/operators/optimize/rrsi_patch.py
- tests/library/operators/test_model.py
- tests/library/orchestrators/test_rrsi_policy.py
- tests/support/rrsi.py
- tests/integration/pipelines/test_rrsi_advanced_composition.py
- tests/integration/pipelines/test_rrsi_native_diagnosis.py
designs: []
design_note: 设计草稿不纳入本次 PR；实现与验证以本文及相关规约为准。
---

# RRSI 结构化诊断兼容与高阶组合修复

## 现象与范围

用户明确要求修复结构化诊断对原生后端的兼容性，让 RRSI 使用 findings，并补齐高阶算子组合的测试，暂不执行真实实验。本次在 codex/rrsi-platform、基线 34f160333387ab7c78ca20e1d1d6d7d636367b9e 的既有工作区增量修改；不替换原平台检出，不调用外部模型、不提交或推送。

1. NativeAgentClient 返回 output / error / agent_usage 字典。共享 library._model.invoke 只读取字符串或 content 属性，使结构化诊断收到 None。最小本地复现得到 InvalidOperatorOutput：JSON 输入为 NoneType。
2. DiagnosisReport 已包含六字段 DiagnosticFinding，Kernel 也做了引用范围检查，但 rrsi_patch 只投递 summary_markdown，findings 在模型请求处丢失。

本修复沿用既有 RRSI 方法，保持公开方法、配置、评分器、成本及晋升规则。独立故障证据在本文维护；此前拒绝反馈和正成本修复记录继续有效。

## 根因与修复决策

共享文本接口保留普通字符串和 content 对象支持，增加原生字典正文读取。先保存完整原生响应，再检查 error、agent_usage.complete 和正文类型；未知用量、缺失正文、非文本正文、标准响应截断均明确失败。模型调用异常继续原样传播。文本解析不新增模型通道、重试或费用估算，归账仍由既有绑定能力完成。

RRSI proposer 请求保留 diagnosis 原摘要字段，新增完整 findings 数组；无结构化诊断时为空。投递 observation、hypothesis、task_ids、paths、components、insufficient_evidence，提示词要求依引用证据修改并保留因果不确定性。findings 纳入原 max_input_chars 整体上限，不静默裁剪，不扩大 Surface 或编辑预算。

没有用 dict.get(content/output) 的宽松降级绕过原生完成性校验，也没有更改 DiagnosisReport 或引入第二种诊断协议。没有为了组合测试绕过 RRSI 的 Mutate / Guardrail 证据要求。

## 验证证据

环境为 Python 3.12.13、POSIX，复用既有项目虚拟环境。全部响应来自本地确定性替身或 127.0.0.1 HTTP 测试服务。模拟分数不代表真实 benchmark 成绩。

- 修复前新增定向测试：11 failed、3 passed in 0.21s，分别暴露原生正文读取、错误/未知响应处理以及 findings 丢失和未计入输入上限。
- 修复后定向测试：25 passed in 0.14s，覆盖返回格式、无效响应、原异常保留、结构化引用验证、定向修改及 findings 请求。
- 实际 NativeAgentClient / miniagent 本地 HTTP 链路：1 passed in 31.96s；两次诊断、提案、Critic 共六次本地响应，冻结候选完成晋升，已结束恢复没有新增请求。
- 当前单元、策略、Frozen 接口及注册回归：190 passed in 1.02s，入口为 tests/library、tests/test_rrsi_policy.py、tests/frozen、tests/kernel/test_registry.py。
- 当前 RRSI 与混合配方集成：24 passed in 710.76s，入口为 tests/integration/test_rrsi_runtime.py、test_rrsi_advanced_composition.py、test_rrsi_native_diagnosis.py。
- 原有高阶、基础、原生 Agent 流程回归：23 passed in 647.37s，入口为 tests/integration/test_advanced_operators.py、test_basic_operator_pipeline.py、test_native_agent_recipe.py。

上述最后三组没有重复用例，共 237 passed；此前 25 项定向及原生单例与其有重叠，不另行相加。首次混合测试为 3 failed、8 passed in 206.55s：两例断言误读账本为 total_tokens，一例错误地要求终态保留领域 Gate 理由，而 Kernel 可在追加拒绝时写入 RRSI 理由。修正测试为读取实际 input/output Token 字段及独立的已提交 Gate 决议；未修改计量、评分或接纳规则。

三个当前完整测试报告分别保存于忽略目录 local_runs/rrsi-delivery/structured-findings-unit.xml、structured-findings-rrsi.xml、structured-findings-existing.xml。生产代码在完整回归前固定，运行期间没有再修改。

## 组合范围与验收

组合测试从公共 normalize_recipe / create_run / resume_run 进入，核对失败优先采样、结构化诊断、Pareto Select 与 RRSI 的同父本轮次；独立读取 Worker 请求与 Target 调用日志，确认完整 findings 到达、缓存复用和恢复不重复调用。

Gate 覆盖 retention_cost_gate 与 Kernel RRSI 规则同时生效，以及 rrsi_gate 自带领域约束不被高阶诊断绕过。非法 Train 引用、隐藏文件、未知组件、原生执行错误和未知用量不得进入修改/候选评测。高阶 Mutate / Guardrail 缺失 RRSI 协议仍在模型调用前被拒绝。

混合配方普通与诊断后中断恢复均保留 12 次 Worker 调用和 7 次 Target 执行；每轮父本各只有一次 Train 执行，共两次。Worker 的诊断、提案、Critic 合计 60 个 fixture Token，来自实际本地事件，不是费用或真实实验用量。

## 本地交付与复查

更新 wheel 构建成功，_model、rrsi_patch、RRSI policy/controller 与源码逐字节一致。脱离源码目录的配置解析为 planned、model_calls=0；wheel 内实际执行原生正文读取、完整六字段 findings 请求及零成本拒绝检查均通过。文档中的高阶组合 YAML 经继承解析，六个算子绑定符合预期，没有模型调用。

本次增量只读复查覆盖两处生产改动、普通/原生响应消费、findings 请求与输入限制、全部新增测试及现有计量/阶段恢复调用链，没有发现需追加修改的本次缺陷；这不是独立维护者审查。git diff --check 通过。

旧交付已保留在 local_runs/rrsi-delivery/history/pre-20261112T154818-structured-findings/。当前补丁、wheel、文件摘要与验证清单位于 local_runs/rrsi-delivery/，不随上游源码补丁提交历史运行材料。远端只读，仍没有 commit、push 或 PR。

## 同步与限制

当前行为同步至 S_01、S_08、library README 与 docs/rrsi.md；原 feature 只追加本次修订引用，不覆盖历史验证。原设计仍为 in-review，不伪造维护者确认。

模型是否遵循 findings、真实模型收益及真实 JiuwenSwarm 服务未运行；测试只证明证据送达、软件组合和边界执行。未实现同阶段多个算子的自动串联，未把不兼容 Mutate / Guardrail 改成可任意替换。
