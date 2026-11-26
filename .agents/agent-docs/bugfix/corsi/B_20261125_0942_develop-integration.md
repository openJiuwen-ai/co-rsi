---
id: B_20261125_0942_develop-integration
title: Jiuwen诊断修复迁入develop新算子调用链及schema3配置
type: B
author: longyongliu
author_email: longyongliu@huawei.com
created: '2026-11-25'
updated: '2026-11-25'
designs: []
design_note: 用户明确要求保留远程调用链，仅迁移已有修复；属于合并兼容修复，不新增执行内核或公开契约，无独立设计。
modules:
- src/corsi/orchestration
- library/operators/diagnose
- library/operators/_shared
- experiments/harness-method-comparison
- experiments/transfer
files:
- src/corsi/orchestration/worker_capability.py
- library/operators/diagnose/opro_history_diagnoser.py
- library/operators/_shared/structured_prompt.py
- tests/library/operators/diagnose/test_opro_train_projection.py
- tests/library/operators/diagnose/test_worker_diagnosis_contract.py
- tests/experiments/harness_method_comparison/test_jiuwenswarm_research_conditions.py
- tests/run/test_harness_selection.py
---

## 背景与边界

本地基线6a7e907d，拉取corsi/develop至40be173f。远程已删除MethodDiagnose包装器，将具体方法算子直接绑定到既有LLMDiagnoser及call_worker，Experiment改用显式schema3。用户要求保留这条远程调用链，不能恢复旧模块或修改编排/内核来适配旧修复。

本地按诊断修复、Jiuwen镜像缓存、公开研究配方三个主题保存提交；合并阶段仅迁移必要行为。历史冻结实验对应原代码和镜像，不能当作合并后镜像的真实验证。根README保留远程版本，不加入本地修改；.env不读取、不修改、不提交。

## 迁移决策

- 引用列表及六字段诊断提示补强进入已有call_worker；WorkerText继续使用远程call_worker路径，原始回执、错误归档及用量验证保留。
- OPRO的Train投影进入OPROHistoryDiagnoser.prepare_input，沿用当前LLMDiagnoser及历史查询；只裁剪证据文本，不变更搜索控制流、历史额度、候选数及比较身份。选父本与Train条件校验继续由远程既有受管入口负责。
- 完整原生JSON代码块解封进入已有structured_prompt.invoke；先由call_worker存档并验证回执，仅使用已有严格JSON解码器处理完整外壳，不补字段、不修复引用、不增加调用。component原有入口保留。
- 19项本地新增或调整的Jiuwen配置使用官方migrate_experiment迁为schema3。去除新编排不再调用的旧通用角色绑定，保留实际方法参数；不恢复隐式旧配置执行。Windows迁移产生的Linux环境/来源路径改回原容器绝对路径，并加回归保护。
- 保留远程研究README内容并补充Jiuwen方法入口；索引使用sync_documents.py重新生成，不手工择一保留冲突索引。

## 验证与交付

首轮新诊断入口、研究配置及Harness选择回归122项通过。扩大回归完成181项通过、3项失败后主动中断，保留失败证据：两项来自误迁入旧包装器的父本一致性重复检查，移除后恢复远程算子独立调用及错误优先级；另一项来自测试容器漏挂plugins，只补齐测试挂载，不改生产逻辑。

最终复测：298项诊断、原生方法配置、schema3单文件入口、公开研究条件及Harness选择测试全部通过（127.05秒）；OPRO搜索/拒绝历史/最终候选/零新增恢复，以及真实原生客户端诊断回执的两项端到端测试通过（185.69秒）。共300项最终定向回归通过。4条ScopeWarning来自远程既有空Scope测试，不是新增失败。证据位于local_runs/20261125-develop-merge/merge-tests-r1.xml、merge-tests-r2.xml、merge-tests-r3.xml、merge-tests-r4.xml；r2不是通过证据。

验证使用当前工作区源码、现有Linux依赖环境及本地模拟模型，无外部网络、API凭据或Docker socket。没有重建合并后的Jiuwen完整Task镜像，也未执行要求CORSI_JIUWEN_TASK_IMAGE的容器级五方法测试或新付费实测；历史冻结批次不替代这些验证。

详细过程及原始JUnit收据保留在local_runs/20261125-develop-merge，不提交实验输出。合并完成后再核对远程分支、冲突标记、暂存范围和根README差异，正常推送，不强制推送。
