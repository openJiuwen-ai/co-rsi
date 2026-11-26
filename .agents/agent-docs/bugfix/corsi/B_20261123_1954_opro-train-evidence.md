---
id: B_20261123_1954_opro-train-evidence
title: OPRO原生Worker因未投影Train轨迹触发额外上下文压缩调用
type: B
author: longyongliu
author_email: longyongliu@huawei.com
created: '2026-11-23'
updated: '2026-11-23'
designs: []
design_note: 对现有max_evidence_chars配置和C侧Train投递边界的明确修复，不改变算法参数或公共契约。
modules:
- library/operators/diagnose
files:
- library/operators/diagnose/native_methods.py
- tests/library/operators/diagnose/test_opro_train_projection.py
---

# 现象与根因

20261123-jiuwen-remaining-smoke-first中SearchQA OPRO真实smoke的attempt-0-candidate-0诊断报403 Trusted model policy rejected request。网关审计表明第一次上游调用实际成功（203792输入Token、6360输出Token、finish_reason=stop）；原生事件出现context.compression_state，其后真正诊断调用因max_turns=1对应的单次网关额度耗尽而拒绝。不能把首次有效用量丢弃或把403视为上游APIKey错误。

OPRO C侧MethodDiagnose将原始Train rollout整个交给A侧诊断器，包括冗长的逐次执行、嵌套提示和轨迹。一次用户消息666420字符，触发Jiuwen原生压缩，A侧max_evidence_chars只约束历史证据，没有约束这份C侧原始rollout。证据见批次evidence/opro-worker-failure-summary.json、原OPRO Archive及执行artifacts。旧运行未改写，整组被严格验收拒绝，正式阶段未启动。

# 修复

仅在C侧MethodDiagnose对OPRO使用既有component Train投影：保留本轮split/snapshot_id/evaluation_id及每题task_id/status/scores，输出只取task_prompt/answer/error/trace，按OPRO已配置max_evidence_chars限制总证据文本并标记截断。原始Archive完整保留。历史查询仍绑定同一evaluation_id、同一资源范围和原有查询额度；不改A侧算法、候选数、步数、采样或模型参数，不提高Worker网关调用额度，不关闭原生上下文策略，不向Worker交付Gate/Test内容或私有判分包。其他方法不经过本次新分支。

# 验证与交接

离线81项通过，包括真实C绑定至Worker输入的20万字符轨迹回归：保留Train身份、分数、问题和答案；排除私有判分包；证据截断可见；输入少于4000字符；历史compare_to不变；原始输入不修改；正常路径一次模型调用。证据为首批evidence/opro-projection-regression.xml。临时测试目录未带pytest标记配置，有3条unit未注册警告。

后续使用两份明确源码叠加的新镜像和独立恢复批次；复用已通过的SearchQA component/GEPA smoke，其余方法继续smoke，全部通过后才进入原参数、原数据大小的正式阶段。真实OPRO复测与最终批次结论待监督任务后续续写；不能用离线测试声明真实错误已消失。

## 真实SearchQA复验

20261123-jiuwen-remaining-smoke-r2使用corsi-current:20261123-opro-77d96ec1，OPRO一轮两候选真实执行已通过。诊断、修改、前置检查、Train评分及Gate均正常，两候选均rejected_gate，最终Test4完整；组内无failed/cancelled尝试。归一化模型用量不完整和未知调用数均为0，已知243109 Token、75次调用。首次本地验收误判正常attempt_limit终态，修复本地完成谓词后重新验收通过，--resume前后用量与Broker审计相同，新增模型调用0。见该批次evidence/jiuwenswarm-searchqa-opro-smoke-recovery-acceptance.json及-recovery-resume.out；本地误判另归B_20261123_1515_local-batch-recovery。

上述证明投影修复已在真实OPRO路径生效，尚不代表HotpotQA OPRO、正式规模及整批迁移已完成。
