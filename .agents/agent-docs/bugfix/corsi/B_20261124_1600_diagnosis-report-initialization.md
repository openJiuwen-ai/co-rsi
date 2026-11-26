---
id: B_20261124_1600_diagnosis-report-initialization
title: 通用 Agent 诊断预建报告以兼容现有文件编辑 Worker
type: B
author: guoyork
author_email: yongkang_guo@pku.edu.cn
created: '2026-11-24'
updated: '2026-11-24'
modules: [library, corsi]
files:
- library/operators/diagnose/agentic_diagnoser.py
- tests/library/test_generic_artifact_operators.py
designs: []
design_note: 修复既有诊断交付文件初始化遗漏，不改变算子链路或 Worker 权限。
---

真实实验 paper-generic-e2e-20261124-144215 在通用诊断阶段失败。归档 agentic-session.json 显示 MiniAgent 正常完成 11 轮，生成完整诊断，但 .diagnosis/REPORT.md 的写入被现有文件工具拒绝：Only existing editable files may be written。模型最终把报告放在对话中，算子只消费报告文件，故报 Diagnosis Agent did not deliver a report。原论文专用诊断直接解析模型 JSON，不经过该文件协议。

根因是 _DiagnosisWorkspace 声明报告路径可编辑，却未将空文件列入 files；受管 staging 因而无法物化它，提示词路径权限也未列出它。修复在复制父文件后加入唯一的空报告。所有源码仍只读，保留源目录冲突检查、空报告拒绝和最终 Scope 校验；不增加论文/CANN 分支，不扩大 Worker 创建文件权限，不改诊断返回格式、模型或评价规则。报告只在临时诊断工作区，不写入父快照。

验证：Windows 真实 MiniAgent 文件工具离线回归 1 passed，确认报告可写、正文拒绝写入、报告可解析、父快照不变与空报告拒绝。Linux 两项回归 2 passed：上述文件工具用例及真实受管 Worker 诊断/修改交付；既有 Worker 用例改为断言报告已存在且为空。未调用真实模型，未重跑实验。普通沙箱 pytest 未返回，已中止；同一用例在受准环境正常通过。按 jw-review 检视本次局部差异，未发现扩大权限或持久化污染。未提交，保留其他工作区改动。


## 真实模型复测（2026-11-24）

用户授权复测，保留单轮、DeepSeek-V4.1-Flash-1017、原论文评分和 0.3 改动比例阈值。Windows bind mount 的两次 doctor 分别在 Gate/client 组件短时限检查超时，未调用模型；独立加载正常。随后冻结 755 份源码和任务文件到独立 Docker source 卷，未改变生产超时，通过插件原配置/启动/作业记录接口发起 paper-generic-e2e-20261124-160502（run_id=corsi-5f896dc97e8b4b8e94b332e26fee7db2）。记录位于 logs/paper-generic-e2e-20261124-160502 与 local_runs 同名目录，source-manifest.json 证明诊断初始化修复已冻结。

实际运行 16:05:24–16:25:03，约 19 分 39 秒，退出 0，框架 reason=attempt_limit。诊断 Agent 启动前已观测报告存在且为 0 字节，后写入约 27 KB，正式诊断交付仅包含 .diagnosis/REPORT.md，诊断阶段 completed。修改阶段 completed，交付五个 sections/*.tex 改动；原证据、知识和书目不在交付差异中。函数 Filter 正常调用原完整性检查，diff_ratio=0.4058 超过 0.3，attempt 终态 rejected_filter；短路于 diff 阶段，未对候选执行编译、Validation 或成对 Gate，不能宣称全评审通过或效果提升。保留原稿 9d0b4c90…c45e096a。

本轮 baseline 与 Train 评价均完整：baseline l1_composite=3.78、l1_valid=1、dispersion=0；Train 3.25 仅为章节诊断输入，不能与全篇基线直接当改善幅度。已知 Token 小计 92,459，8 个未计量记录，费用未知。报告初始化修复已通过真实模型交付验证，未为接受候选放宽阈值，未自动追加轮次。
