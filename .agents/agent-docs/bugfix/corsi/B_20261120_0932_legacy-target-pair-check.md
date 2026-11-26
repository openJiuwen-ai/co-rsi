---
id: B_20261120_0932_legacy-target-pair-check
title: C 配对校验遗漏已有 SnapshotHarness 兼容别名
type: B
author: longyongliu
author_email: longyongliu@huawei.com
created: '2026-11-20'
updated: '2026-11-20'
designs: []
design_note: 真实冒烟后核对旧结果复用时发现既有兼容映射接线遗漏；C 侧局部修复，不扩展 Target 等价范围、不改公开协议或 A/B。
modules:
- src/corsi/run
- src/corsi/reports
files:
- src/corsi/reports/comparison.py
- tests/reports/test_experiment_pair_conditions.py
---

# 现象与根因

experiment.py 的 _target_reference 已把旧 SnapshotHarness 与新 AgentTarget 识别为同一兼容入口，但独立配对的 prepared_target、transfer_inputs 仍按原始 module/name 比较。历史合法入口因类名变化被拒绝，且与准备入口的既有契约不一致。

# 修复与验证

读取 prepared Target 时只在内存复用已有 _target_reference；迁移来源引用也使用同一映射。未知 Target 仍拒绝，Task 镜像、模型、预算、初始资源字节、成员与评分校验保持原样；不改写 Recipe、来源证明或旧结果。

Linux 离线回归 67 passed，收据 .cache/validation/legacy-target-pair-20261120.xml。新增正向别名配对与迁移用例，负向第三方 Target、镜像与预算差异仍拒绝，并独立检查输入文件没有被重写。该修复只在当前源码中验证，未加入本次真实冒烟使用的 r2 镜像。

实际固定集输入比较：旧 SearchQA 基线和 r2 新准备输入的 Train/Validation/Test 成员字节相同，benchmark/evaluation/system_prompt 配置一致；但 Task 镜像、Target 引用和 runtime/editor.py 的错误提示字节不同。因此别名修复不意味着旧基线已经可严格复用，未放宽其他检查。证据 local_runs/20261120-repair-smoke/evidence/baseline-compatibility.json；只离线准备，无重复基线模型调用。

用户随后明确本轮只做冒烟、不扩大实验；兼容设计、基线重测、迁移和大批补跑均未启动。真实冒烟通过、复现命令续写 local_runs/C_开发与验证记录.md，不向 README 追加运行日志。未提交推送或运行格式化/静态检查。
