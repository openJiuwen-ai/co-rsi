---
id: F_20261109_1150_cannbench-official-grading
title: CANNBench 远程官方评分适配与 Exp 实测
type: F
author: guoyork
author_email: yongkang_guo@pku.edu.cn
modules:
- src/corsi/adapters
- src/corsi/adapters/benchmarks/cannbench
files:
- src/corsi/adapters/benchmarks/cannbench/benchmark.py
- src/corsi/substrate/process/command.py
- examples/cannbench_operator/cannbench.py
- examples/cannbench_operator/grade_project.py
- tests/adapters/benchmarks/test_cannbench.py
designs: []
design_note: 用户明确指定对已有 CANNBench 接入做评分适配及单算子实测；沿用现有 Benchmark 和 SSH 配置边界，不改框架六步契约。
---

# CANNBench 远程官方评分适配与 Exp 实测

## 范围与决定

在用户已有未提交的 CANNBench 数据扫描、Target、Benchmark 和场景实现上续做官方判分适配。保留原有改动，不提交代码。契约见 [S_16](../specs/corsi/S_16_cannbench-grading.md)。

源码包经独立目录上传验证机，复用 `/srv/cannbench/venv` 与官方 `run_evaluation.sh`。评分读取官方 overall_score，不复制公式。修复场景构造函数残留的 upload/remote_project 参数，使用实际支持的 remote_workdir/askpass/password_env。SSH 密码只从环境读取，新增可选 Paramiko 依赖并同步 uv.lock；未指定密码变量时保留系统 OpenSSH。

完整演进示例 `recipe.yaml` 和单产物验收配置 `grading.ssh.local.yaml` 均使用该验证机、venv、设备 6 和相同命令模板。检视覆盖评分调用链、配置字段、官方报告身份与凭证环境边界；最终配置同步后检查两份 eval 一致。无提交或 PR 操作。

Windows 的 shell 文本管道会损坏 tar 字节，改为二进制传输；真实验收进一步发现 SSH exit status 到达不能代表 stdout 已全部接收，改为等待 EOF 且缓冲区排空。第二轮发现原始 profiler 路径超过 Windows 路径限制，下载时排除 prof_data，完整原始 profiler 数据仍在远端。执行日志在报告下载前保存，便于诊断传输失败。

正式报告必须带 final/performance 标记并匹配唯一算子；不接受只有精度结果的中间报告、其他算子结果、非有限分数和不一致 case 计数。部分精度失败仍保留官方部分分数；没有新增晋升策略。

## 真实验证

- 日期：2026-11-09；基线 HEAD `34f16033` 加已有未提交接入及本次修改。
- 验证机：verifier.example.invalid，Ascend950DT，设备 npu:6；CANN 环境通过 set_env.sh 加载。
- 现有 venv 报告 Torch `2.10.0+cpu`、torch_npu `2.10.0.post4`，实际 NPU 编译、运行与 profiler 采集成功。没有重装 Torch/torch_npu。
- 输入：已有 `/srv/cannbench/2026-11-05T11-18-57-666Z-26400/level1-exp` 工程，仅打包构建源码，排除旧 build/dist。不是模型新生成的算子。
- 入口：`scripts/grade_cannbench.py` 调用公开 `CannBenchOperators.prepare/from_runtime/grade`；使用 `grading.ssh.local.yaml`。
- 最终运行：`local_runs/exp-real-20261109-03`，耗时 123.3204 秒，官方命令退出码 0。
- 正式结果：20 个 case，20 通过，0 失败；`correct=1.0`，`score=56.91351598746899`；`result_stage=final`、`contains_performance=true`。
- 官方报告：`cann_final_eval_20261109_114708.json`，framework 1.0.0、tasks 2.0.0；性能指标 eq3，权重 profile 2。分数是官方综合评分，不是加速比。
- 远端证据：`/srv/cannbench/corsi-grading/exp-real-20261109-03/47be8eab2f63482cb28e5fb45903bd58/reports/`。
- 本地归档：`CO-RSI/v1_mvp/local_runs/exp-real-20261109-03/result.json`、`grading/d4bc1ff96a74447a9af3aa17615c3e4e.json`、`grading-workspaces/a294fed554324b15ab7550439b7d753d/execution.json`；local_runs 被 Git 忽略。
- 源码包 SHA-256：`c8119f597c1762d75f6f8f606e2d8b05ad479945a923558b977c31de67f4ac55`；正式 JSON SHA-256：`58e7d66576770f60f6ca15f61aa41680217165eb88a20ebf504abc1422a60d9e`。

前两轮 NPU 评测也已完成，但分别在回传时暴露截断和路径长度问题，不将其记为平台完整评分成功。最终一轮证明源码上传、独立重建、精度/性能测量、报告下载和平台评分归档全部连通。

## 回归与边界

Windows 相关测试 33 passed、6 skipped，跳过项依赖 POSIX。覆盖评分字段、缺失/错误报告、错算子拒绝、二进制传输、源码引用校验及已有 Target 行为。Linux 测试副本初轮 38 passed，1 项因复制时遗漏 config/model_prices.yaml 失败；补齐资源后重跑集成组，3 passed。合计 39 个不同测试均在 Linux 通过，包括完整 stub 运行及恢复、正式 SSH Recipe 配置、Target shell shim。该回归未修改生产 venv 的依赖。

没有运行格式化或静态检查。此次不启动模型、不验证完整 agent 演进，也不验证多设备并发；示例锁只协调使用同一锁文件的评测，不能隔离其他作业对共享 venv 的安装。原始数据集本地/远端须维持一致，变更数据或评分条件需重新准备。密码不写入代码、配置、日志或文档。
