---
id: S_16_cannbench-grading
title: CANNBench 官方评分适配
type: S
author: guoyork
author_email: yongkang_guo@pku.edu.cn
modules:
- src/corsi/adapters
files:
- src/corsi/adapters/benchmarks/cannbench/benchmark.py
- src/corsi/substrate/process/command.py
- examples/cannbench_operator/cannbench.py
- examples/cannbench_operator/grade_project.py
- src/corsi/adapters/benchmarks/cannbench/feedback.py
updated: '2026-11-24'
---

# CANNBench 官方评分适配

## 输入与评分

一个 Task 对应一个算子，输入为 Target 归档的源码工程 tar.gz 引用。判分前检查任务、内容、重复次数与源码包 SHA-256。stub 只验证流程，其身份与 official 分离。

official 将工程解包至独立目录，执行配置的 CANNBench 官方评测命令。仅接收 `result_stage=final`、`contains_performance=true`、含唯一算子且 `rel_path/operator` 匹配当前 Task 的报告。总 case 数须为正整数，passed/failed 非负且和等于总数。`correct=passed_cases/total_cases`，`score=overall_score`；分数须有限且非负，不截断超过 100 的合法官方分数。不重新实现 HAP 公式，不将中间精度报告当正式性能评分。

精度失败的已完成正式报告保留官方部分分数；该适配器不额外承诺“必须全部精度通过才接受”，晋升条件由上层 Gate 定义。缺失或不可用的正式报告作为 AdapterError，不伪造测量结果。

## 官方结果的公开反馈

专用 benchmark 在 grading conditions 固定 feedback_policy=cannbench-public-v1。成功评分或判分终态失败可显式发布 public_feedback：仅公开规格中可定位 case 的 shape/dtype/attrs、elapsed_us、baseline_perf_us、speedup、perf_score、t_hw_us、精度通过状态及聚合误差、已知失败类别与编译诊断行。编译信息仅提取诊断行，脱敏凭据与路径，不复制源码片段。未知 case、张量值、checker 自由文本、原始日志、嵌套原始 profiler 对象均不公开。无流水指标时明确 profiler.available=false。

Evaluator 只转存 Benchmark 显式发布的反馈；Train、Validation 和 Test 的消费权限见 [S_05](S_05_evaluation-engine.md)，领域诊断使用方式见 [S_17](S_17_cannbench-product-tuning.md#显式公开诊断反馈)。

## 远程执行

`eval.kind=ssh` 使用独立 `remote_workdir`，通过二进制 SSH stdin/stdout 传输源码和报告，不通过 PowerShell 文本管道传输 tar。未指定 `password_env` 时使用系统 OpenSSH，保留 askpass；指定时从进程环境读取密码并使用可选 `cannbench` extra 中的 Paramiko。凭证不写入 Recipe 或准备身份。Paramiko 使用系统 known_hosts 并拒绝未知主机。

准备身份固定命令、工作目录、设备、主机、用户、远程目录与超时。恢复时检查完整评分配置身份；身份不包括密码、askpass 程序路径。修改评分命令等条件后需新建运行。

命令执行后保存 exit code、stdout/stderr 和 timeout 状态；成功评分归档源码引用、正式 JSON 引用和执行日志引用。报告目录中的 `prof_data` 留在远端，避免深层 profiler 路径在 Windows 展开失败；其他报告和日志下载到本地。超时不构成成功评分，远程命令应使用 `timeout` 确保子进程最终退出，不能把 SSH 连接关闭视为已终止远端进程。

## 指定验证环境

示例 `examples/cannbench_operator/grading.ssh.example.yaml` 使用 verifier.example.invalid、现有 `/srv/cannbench/venv`、`/srv/cannbench/cann-bench`，先 source CANN 环境，再运行官方评测脚本。示例使用设备 6 及独立 flock 锁，锁只协调使用同一锁文件的调用，不能阻止其他评测程序占用设备或改装共享包。数据集本地路径需按部署修改，远端 task 版本须与准备时一致。

默认命令将本次 project 和评测仓 src 显式放在 PYTHONPATH 首部，使评测子进程优先加载本次构建的候选包，降低共享 venv 中其他 cann_bench 安装对模块搜索路径的干扰。Torch/torch_npu 等依赖仍来自指定 venv；此设置不隔离其他任务对 venv 或 NPU 的并发修改。

`examples/cannbench_operator/grade_project.py` 为已有算子产物的单算子验收入口，调用公开 Benchmark 的 prepare/from_runtime/grade，不生成新算子，不启动演进，不接受 stub。证据目录必须不存在，保留 preparation、源码、正式报告与 result.json。

固定算子演进的 Benchmark 适配器同时提供公开逐例反馈和受管诊断测量。代表性 profiling、主动公开 case 测量和隔离微实验复用同一指标投影。调用条件见 [S_17](S_17_cannbench-product-tuning.md#受管快速-profiling)。
