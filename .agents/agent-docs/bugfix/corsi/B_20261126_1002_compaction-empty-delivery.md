---
id: B_20261126_1002_compaction-empty-delivery
title: 过大启动提示词触发压缩后空交付被记为无改动
type: B
author: guoyork
author_email: yongkang_guo@pku.edu.cn
created: '2026-11-26'
updated: '2026-11-26'
designs: []
design_note: 修复既有通用Agent证据交接和正式CANN完整回执检查的遗漏，无独立设计。
modules:
- library/operators/optimize
- src/corsi/adapters/benchmarks/cannbench
files:
- library/operators/optimize/agentic_mutator.py
- src/corsi/adapters/benchmarks/cannbench/operator_probe.py
- tests/library/operators/optimize/test_agentic_mutator.py
- tests/adapters/benchmarks/cannbench/test_public_validation.py
---

## 现象与证据

8GB运行cann-irn-formal10-8gb-20261126-090339首轮branch-3交付无源码差异，未调用任何验证探针。对应execution为2570f443cd6228c5a465103035211e3a6b867c13f251e2b9854835926f89f2a9。agentic-session记录TASK.md为577701字符；RoundLevelCompressor于09:24:45触发（日志估算230148 tokens，阈值209715），09:25:22完成压缩，09:25:45最后响应tool_call_count=0，内容仅为state_snapshot，明确尚未读源码、修改或测试。CLI退出码0，最终agentic-diff.files=[]。

## 根因与修复

AgenticMutator把完整路径权限、Scope、诊断、历史及阶段输入直接内联到初始prompt；知识库路径多时即使未读文件也会占满上下文。修复为每块超过8192字符时无损写入受管会话state/evidence-*.txt，prompt携带绝对路径和读取要求。文件不进入候选工程，在UID隔离派发前随state移交访问权限。小证据保持原样，不删任务内容、不裁剪知识库。

CANNPublicValidationSession.validate_delivery原先在源码没变或仅改说明时直接返回，未检查真实回执；因此CLI正常退出就能走到no_change。修复为正式完整公共验证模式始终检查最终源码digest的完整公共用例回执。没有回执明确报InvalidOperatorOutput；主动保留原源码仍可在跑过完整验证后按no_change收尾。旧的可选A/B会话不在本次改变范围。未修改外部JiuwenSwarm压缩器，也未加入按日志字符串猜测或无限重试。

## 验证与生效范围

Windows针对文件与回执行为27 passed、12 POSIX条件跳过。离线Linux辅助容器限制768MB/2CPU、无网络，完整执行两测试文件40 passed（38.46秒），包含大阶段输入经真实受管子进程交付、无改动/仅说明无回执拒绝与有效最终回执准入、既有后端交付/失败及清理路径。

没有运行模型或真机测评；没有热改当前十轮实验的frozen-source或镜像。修复用于后续按新源码装配的运行，当前运行仍保留原实现身份。未验证外部后端的压缩后继续执行能力，不能宣称已修其压缩器；本次减少触发压力并封堵静默空交付。
