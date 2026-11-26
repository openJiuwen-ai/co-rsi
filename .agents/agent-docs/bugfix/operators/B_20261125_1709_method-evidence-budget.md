---
id: B_20261125_1709_method-evidence-budget
title: GEPA ACE 证据截断与 Component OPRO 预算耗尽
type: B
author: longyongliu
author_email: longyongliu@huawei.com
created: 2026-11-25
updated: 2026-11-25
modules: [library/operators/diagnose, library/operators/_shared, library/operators/optimize]
files:
  - library/operators/_shared/evidence.py
  - library/operators/diagnose/ahe_debugger.py
  - library/operators/diagnose/gepa_reflection_diagnoser.py
  - library/operators/diagnose/ace_playbook_reflector.py
  - library/operators/diagnose/component_rca.py
  - library/operators/diagnose/opro_history_diagnoser.py
  - tests/library/operators/diagnose/test_evidence_budget.py
  - library/operators/optimize/llm_patch_mutator.py
  - tests/library/operators/optimize/test_feedback_evidence.py
designs: []
design_note: 修复已证实的证据交付缺陷，保持配置、评分、任务采样和演进策略；不新增公开能力。
---

# GEPA、ACE 证据截断与 Component、OPRO 预算耗尽

状态：修复、回归、MiniAgent真实模型验证、完成审计和清理均已完成。用户要求另一窗口正在修改JiuwenSwarm，后续真实实验仅MiniAgent；未启动JiuwenSwarm实验。未提交、推送或创建PR。

## 现象与根因

从MiniAgent阶段汇报及Jiuwen正式结果定位真实请求：GEPA、ACE对序列化证据按24000字符切片，外层请求合法，内部evidence却不完整。Component、OPRO顺序消耗共享文本预算，前面的轨迹令后面题目的问题、答案、轨迹只剩省略标记。历史证据在local_runs/20261125-evidence-audit/audit.json和proofs.json，文件数不能当独立轮次。

沿调用链收尾又发现GEPA的feedback_input再次把合法JSON字符串截到12000字符，加标记后12060字符，编辑者收到的证据再次损坏。因此仅诊断通过不等于全链路通过。

本记录延续B_20261125_1436_ahe-evidence-truncation，不覆盖AHE历史事实或任何旧运行。

## 修复与兼容

将AHE已验证的结构化限长函数移至library/operators/_shared/evidence.py，原导入别名保持可用。GEPA、ACE提取公开执行事实后在结构内部限长，保持原采样和满分过滤规则。Component/OPRO继续共用Train投影，先为各题、各输出分配文本空间，再分配字段预算；trace合法，任务身份、状态、分数精确保留。

补修feedback_input：合法JSON对象/数组字符串继续结构化限长，保持字符串返回类型与省略记录；普通非JSON文本保留旧行为，没有提高默认evidence_chars。极小预算只保证合法JSON，不保证有用证据；0预算最小编码可降级为1字符标量。Component/OPRO沿用文本预算，元数据及省略标记开销不含在文本额度中。

诊断算子及LLMPatchMutator声明辅助实现依赖，GEPA/OPRO修改器能感知实际feedback_input变化。配置名、评分协议、Scope和私有答案边界不变。实现身份变化后的验证使用新目录，旧调用不改写，旧归档继续可读。SkillOpt无本批真实触发证据，未修改其策略。

## 验证

Linux Python3.12.12最终157项行为测试通过，0失败、0跳过，见local_runs/20261125-method-evidence-fix/evidence/final-regression.json及final-regression-editor-fix.log。覆盖大轨迹、后续任务保留、GEPA策略、ACE实际接口、转义/极小预算、二次限长、普通文本兼容、直接消费者及实现身份失效。新增7项二次截断回归修复前6失败、1通过，修复后全通过。

早期Windows收集含内核测试因缺fcntl失败，改用Linux验证。容器缺少仓库pytest配置产生unit标记警告，不影响断言。未运行格式化、静态检查。

13份代表历史输入回放通过。同源真实输入对照：

- GEPA旧28856字符，旧切片不合法；新诊断15930字符、合法JSON。
- ACE正式三轮旧257790、234193、248978字符，旧切片均不合法；新23995、23982、23995字符，各保留8题及精确元数据。
- Component同一32题、旧120000预算完全省略26题，新0题；OPRO同一32题、旧24000预算完全省略30题，新0题，身份、状态、分数精确保留。
- 旧GEPA编辑反例保留。修复后同源回放11269字符、合法JSON，保留任务和答案；原OPRO真实编辑反馈经新逻辑处理完全不变。
- 追加真实GEPA编辑调用实际证据11953字符、合法JSON，保留3个需反思任务的身份、状态、分数和答案。Worker回执完整包含17803字符算子载荷，下游未再次截断。

## 实验、恢复与交付

独立目录local_runs/20261125-method-evidence-fix/保存四项冒烟、四项正式及一项编辑专项。九项均完整结束、评分覆盖完整。正式Test均正常32/32、失败计分0：Component25/32，GEPA21/32，ACE26/32，OPRO25/32。GEPA正式轮次按perfect_minibatch跳过诊断，不算新增诊断输入验证；验证来自真实冒烟及编辑专项，未改策略强制修改。

专项使用Train16/Val2/Test4、反思批次16、max_iterations=1、保留skip_perfect_score=true，实际触发诊断、编辑及候选评分，最终4/4；仅验证分支，不混入正式Test32或作为提分重跑。

Component正式r2曾因确定性grade进程10秒超时中断，终止证明完整、无残留。框架记录fatal，不能重派旧调用；保留顶层started、无run:finished事实。新r3把评分时限调60秒，扣除已用229974后预算2270026，随后完整结束。具体超时根因证据不足，不归为模型流中断。原GEPA冒烟编辑侧反例也保留，专项预算扣除GEPA正式已用99880后为2400120，没有重置预算。

已知累计1730681 Token，包含最初冒烟和超时运行，价格缺失、金额未知。全部11个运行（含两项保留旧运行）无未完成执行、未确认终止或残留Task容器；11份导出archive.jsonl哈希与Linux原卷一致。专属Broker已停止、卷保留，其他项目未操作。最终completion-audit.json的11项完成要求全部通过。

本地差异检视覆盖证据准备与消费、元数据、冻结身份、兼容性、实际副作用及回归，未发现阻塞问题，不代表独立评审、用户验收或合并。另一窗口的JiuwenSwarm及公共基础设施改动保持原样。本批模型deepseek-flash，固定Task镜像、当前控制端，不宣称历史版本严格复现。长文本仍有损精简，不证明稳定提分或必须修改核心源码。HotpotQA覆盖为历史输入回放，新真实实验为SearchQA。

完整参数、结果、例外和原始入口见[实验交付报告](../../../../local_runs/20261125-method-evidence-fix/README.md)。