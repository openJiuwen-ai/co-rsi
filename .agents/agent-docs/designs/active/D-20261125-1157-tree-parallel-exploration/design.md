---
id: D-20261125-1157-tree-parallel-exploration
title: 基于演化树的通用并行探索设计方案
slug: tree-parallel-exploration
type: D
status: in-development
stage: active
author: guoyork
author_email: yongkang_guo@pku.edu.cn
reviewers:
- 用户
approved: '2026-11-25'
created: '2026-11-25'
updated: '2026-11-25'
domain: core
modules:
- src/corsi/contracts
- src/corsi/kernel
- src/corsi/orchestration
- src/corsi/substrate
- library/operators
- library/orchestrators
- examples/cannbench_operator
- src/corsi/adapters/benchmarks/cannbench
tags:
- artifact
- parallel-exploration
- evolution-tree
scope: 通用底座演化树、Agent 多父本选择、六步并行探索及 CANN 适配；模块验证，不执行端到端
related:
- D-20261123-1941-generic-artifact-operators
- D-20261119-1954-rsi-lab-cannbench-product
files:
- library/orchestrators/default.py
- library/orchestrators/artifact_group.py
- library/orchestrators/gepa/orchestrator.py
- src/corsi/contracts/models.py
- src/corsi/contracts/interfaces.py
- src/corsi/orchestration/runtime.py
- src/corsi/kernel/state/versions.py
- examples/cannbench_operator/cannbench_product.py
---

# 基于演化树的通用六步并行优化

## 2026-11-25 用户确认

用户在阅读并行探索方案后授权实现，进一步明确：由 Select Agent 根据潜力选默认四个父本；一个诊断 Agent 综合比较全部父本的源码、公开反馈和演化树，为各父本分别给出方向与验证计划；多个实现 Agent 并行交付；通过公开正确性后统一测评和更新树。演化树属于底座能力，同时兼容旧单线流程。初始实施只执行模块测试；用户随后明确授权从历史最优 IRN、沿用原知识库进行一轮真实端到端验证。这份修订替代原草案中“诊断负责选择父本”的安排。

## 目标与职责

底座已有归档、Snapshot.parent_id、CandidateTree、正式评测和版本池。扩展这些能力，避免另建算法私有树文件。树提供稳定 revision、父子关系、深度、访问/子分支数、失败分支、正式分数与增益，以及公开方向和选择理由。旧单线归档无需迁移。Test、原始日志和私有评分项不能进入 Agent 可读摘要。

Select 的潜力判断由策略 Agent 决定，底座只提供事实和校验。Agent 综合分数、趋势、探索广度/深度、访问次数和失败证据，避免集中探索局部最优。父本充足时选不同版本；不足四个时覆盖全部可选版本后允许重复，每个槽位有独立编号和方向。

## 六步与提交边界

Select 返回有序 ParentSelection(parent_ids, reasons)，ID 必须属于受管可选池，数量和理由严格校验。Rollout 取得各父本公开 Train 反馈；Diagnose 由单个 Agent 联合比较全部选定父本、公开反馈、选择理由和树，交付覆盖全部槽位的结构化方向与验证计划；Optimize 通过受管 map 并行探索，默认四个独立实现会话；Filter 检查交付；Gate 在所有分支交付结束后统一正式测评并裁决。

阶段使用稳定 key，轮次计划冻结树 revision 和父本池。实现或 Filter 的分支失败只淘汰该分支；缺少任一父本 Rollout 或联合诊断失败时，本轮不发起实现，避免局部信息伪装成四父本联合分析。全失败也可提交未改变的版本池。预算停止或执行所有权不确定时不得擅自重新派发。

各阶段执行事实可以及时归档。轮次可选池和选中版本只能经 evolution-round:<round>:commit 一次发布。底座先验证全部来源、Filter、Gate、正式报告和轮次身份，随后记录分支终态，最后写提交标记。标记之前的终态为暂存事实，不能提前进入下一轮父本池；中断后沿用已提交步骤并重入提交。保留与选中分离，正确但分数较差的分支可以保留为探索父本。

## CANN 适配

任务说明和知识仍写入只读文件，不增加 CANN 专用策略算子。新配置复用通用选择、诊断、实现、Filter、Gate，任务函数负责 CANN 准入规则。实现交付前必须通过官方 run_evaluation.sh --no-perf 的完整公开正确性，回执绑定最终源码，源文件改变后失效；不强制 A/B。单 case 回执不能替代完整验证。异常回执保留公开编译、运行和精度诊断。正式性能评测在交付屏障后统一运行。

并行模型会话与设备资源分开配置。按用户后续确认，选卡不使用占用锁。批次内按负载分配不同卡，正式父本—候选对固定同卡先后测量，卡不足分波；独立公开验证动态选较空闲卡，允许碰撞。每次评测隔离 Python 与 OPP 安装目录。旧 default 和冻结配方继续保留原语义；新模式显式选择，暂不切换前端插件、不重建部署镜像。

## 验收计划与边界

模块验证覆盖：旧链与分叉树投影、Test 隔离；父本选择身份/数量/多样性和初始池不足；六步屏障和分支局部失败；正式证据缺失、提交中断与重复提交；CANN 完整覆盖、错误算子、失败日志和最终源码回执；新旧配方装配。禁止本次启动模型、NPU 或端到端实验。实际实施、结果及未验证项记录在关联 F 文档；设计保持 active/in-development，等待用户验收。

## 2026-11-25 联合诊断确认

用户明确否定四个独立诊断，要求一个 Agent 联合比较；初始父本少时允许 Agent 根据潜力分配重复名额。采用 joint-diagnosis-v1 JSON：comparison 与 directions，逐项包含 branch_slot、parent_snapshot_id、direction、rationale、verification_plan。系统校验完整覆盖、唯一槽位、精确父本身份、非空字段，并拒绝相同父本的完全重复方向。受管绑定先对各父本执行 Scope 和公开 Train 反馈过滤，再提供联合只读工作区。校验后按槽位拆分并记录共同调用来源；Select 的版本摘要与树一起冻结，防止恢复时被本轮后续测量改变。

## 同日确认：无锁分卡、batch 与一次返修

用户确认不加占用锁，要求动态选卡，并提出 batch 测评避免批次内同卡。采用 Benchmark 定义的批次分配计划，框架只执行波次/阶段调度与归档恢复；新 CANN 并行配置默认四路正式评测，批次内不同分支对不同卡，父本候选同卡串行。用户另允许联合诊断交付失败后返修一轮，错误和原交付反馈给修复调用，第二次失败则终止本轮实现。执行异常不当成交付返修。
