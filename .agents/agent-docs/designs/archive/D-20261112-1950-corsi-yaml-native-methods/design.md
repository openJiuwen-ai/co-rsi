---
id: D-20261112-1950-corsi-yaml-native-methods
title: YAML 配置原生演进算法
slug: corsi-yaml-native-methods
type: D
status: superseded
stage: archive
approved-date: '2026-11-12'
author: longyongliu
author_email: longyongliu@huawei.com
reviewers:
- 用户
created: '2026-11-12'
updated: '2026-11-23'
domain: harness
modules:
- library/orchestrators
- library/operators
- src/corsi/run
tags:
- corsi
- yaml
- gepa
- ace
- opro
- ahe
scope: 仅C装配A/B已有算法、Worker协议与报告，不更改A/B实现或契约
related:
- D-20261110-1623-corsi-multi-resource-evolution
- D-20261111-1538-corsi-readable-artifacts
- D-20261116-1028-evolution-orchestrator
- D-20261105-1541-recipe-assembly
files: []
archived-date: '2026-11-23'
---

# YAML 配置原生演进算法

> 2026-11-23 维护位置调整。整理前阶段为 active，状态为 in-development。归档保留原方案和当时的评审依据。

- YAML 方法装配、运行与终选。[原生方法与交付](../../active/D-20261116-1028-evolution-orchestrator/design.md#原生方法与交付)
- 方法配置与公共准备。[从方法和数据组合到冻结 Recipe](../../active/D-20261105-1541-recipe-assembly/design.md#从方法和数据组合到冻结-recipe)

## 目标与确认

用户要求新增算法仍由YAML控制，同意设计；随后明确不改A/B，并指示“暂时不需要强调和FlashRSI的差异……A,B实现的部分就直接进行适配就行”。据此采用C-only适配已实现能力，撤回此前补齐A层OPRO或扩展重复任务计划的提议，不将参考项目对照作为本轮交付主线。FlashRSI仅参考代码组织，不新增C演进循环，不声称论文复现。

## 范围与配置

沿用evolution.strategy，增加gepa、ace、opro、ahe；search为方法自身参数，agent仅AHE外部Agent参数。原component_rca及training完整epoch保持。新方法使用training:null，避免同时启用两套调度；基线loop.max_attempts=0禁用所有方法模式。使用A现有normalizer校验并冻结参数，缺参数/未知字段/无效资源不静默降级。

| strategy | 复用既有流程 | 默认编辑范围 |
| --- | --- | --- |
| gepa | population/Pareto、Train小批筛选、验证选优 | prompts/system.md |
| ace | offline任务流、playbook反思/ADD/周期验证 | prompts/system.md受管后缀 |
| opro | 历史指令、独立批提案、全Train评分、既有Gate选择 | prompts/system.md |
| ahe | manifest、Train归因、最后保留版本、外部Agent编辑 | 现有六文件，YAML可收紧 |

不改已有A搜索/选择/去重/恢复语义，不将三种指令方法默认扩展为工具/代码编辑。AHE组合现有manifest与C资源检查，保留模型连接/预算/评分/出口不可编辑规则。AHE外部Agent需显式配置并预先安装，run在任何模型请求前检查可执行文件；缺失明确报错，不自动安装或换算法。

首次提供SearchQA四方法及对应baseline YAML；不生成六benchmark全组合。其他已登记benchmark可按同一装配规则扩展。使用说明仅README，复现及详细证据续C记录，实施归现有F。

## 装配与边界

C load_experiment/compile_policy生成A已有Recipe模式population、ace、batch或ahe，通过现有create_run/run/audit执行。仅改C场景/适配、YAML、测试、说明；kernel/frozen/substrate/library、B既有实现/契约和总体规划不改。

A的模型算子需要messages/content，C复用计量NativeText转换；模型错误/过滤/不完整用量不作为有效输出。只传当前Train证据，GEPA/ACE关闭不必要历史；OPRO只授予proposals历史查询，拒绝任意list/evaluation/experience查询。AHE只获Surface可见暂存资源及Train归因信息。所有Gate/Sealed题面、答案和逐题反馈对Worker不可见，不向普通Target添加参考答案。本轮沿用已实现的Train反馈，不为追求参考条件额外修改A/B或强加标签能力。

按冻结方法识别正常终态：传统/OPRO为attempt_limit，GEPA为epoch_limit/metric_budget，ACE为stream_finished，AHE为max_steps/target_score；仅当归档可读、所选版本合法且方法匹配时可执行最终Sealed。一般预算耗尽、取消、错误和截断不视为正常完成。完成判定在C共用，覆盖run、报告、配对、迁移；旧实验语义不变。

报告显示方法与自身参数、实际候选状态及分阶段成本，不虚构统一epoch或晋升数量。基线和演进使用同初始资源/Task模型/成员/评分，最终仅选定版本Sealed；迁移只导入选定资源、目标不训练。未知外部Agent用量明确显示，不能算零成本。

## 验收

- 四方法plan/prepare零模型，正确绑定A模式/资源；baseline无搜索；冻结重载一致，未知参数、双调度、越界配置拒绝。
- 真实公共CLI/Runner配合本地HTTP和外部Agent stub完成有效修改、选择、Sealed及resume；恢复不新增模型请求。
- Worker请求和历史查询使用Gate/Sealed哨兵验证隔离，恶意查询拒绝；AHE缺依赖在付费前失败，资源检查仍有效。
- 新终态及配对/冻结迁移可用；异常/未知预算不伪装完成，失败分母保留；旧组件及报告回归。
- 正式Linux/Docker、既有锁文件，独立安装包构建；不运行付费实验、格式化/静态检查，不自动提交/推送。

## 评审记录

2026-11-12：用户同意接入设计；参考代码核对曾发现A与参考实现的若干差异。用户进一步限定A/B不改，并要求直接适配其现有实现，不再强调差异。以上是本次批准的C-only范围；此前涉及A层OPRO补齐及采样契约变更的草案取消。实际实施及验证不得回填本设计。
