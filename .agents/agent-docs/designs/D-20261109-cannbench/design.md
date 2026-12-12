---
title: CANNBench 产物优化设计
author: guoyork
author_email: yongkang_guo@pku.edu.cn
type: D
id: D-20261109-cannbench
modules:
- cannbench
files:
- examples/cannbench/src/optimize_operator.py
- examples/cannbench/config/operators.yaml
- adapters/benchmarks/cannbench/benchmark.py
- adapters/benchmarks/cannbench/device_selection.py
- adapters/benchmarks/cannbench/tools.py
- adapters/targets/cannbench/client.py
- adapters/targets/cannbench/execution.py
- examples/cannbench/src/gate.py
sources:
- id: S_17_cannbench-product-tuning
  author: guoyork
  author_email: yongkang_guo@pku.edu.cn
  git_blob: 88c63fc73b930bbfe2bb2dccb74c09d1d2ff52f4
- id: F_20261126_1135_transpose-baseline
  author: guoyork
  author_email: yongkang_guo@pku.edu.cn
  git_blob: 41a92fe0c443f422dc4b0fc3062f3f18cea9bd66
- id: F_20261109_1222_cannforge-product-loop
  author: guoyork
  author_email: yongkang_guo@pku.edu.cn
  git_blob: e8e2474b11dc7f770cbffc444a38f9e679d02578
- id: F_20261110_1610_cannbench-profiling-api
  author: guoyork
  author_email: yongkang_guo@pku.edu.cn
  git_blob: d5ba90cafa540903c787cc0ffcc3d365a9201359
- id: F_20261120_1441_cannbench_diagnosis_plan
  author: zhangzhongteng
  author_email: zhangzhongteng1@huawei.com
  git_blob: 4fe7a66179b6794993cf1ce9e70b6e2ea9ff5c05
- id: F_20261109_1456_cannbench-runtime-image
  author: guoyork
  author_email: yongkang_guo@pku.edu.cn
  git_blob: 88d42129ec80a2b38a1c24fe092252f14fafd8a3
- id: F_20261109_1150_cannbench-official-grading
  author: guoyork
  author_email: yongkang_guo@pku.edu.cn
  git_blob: 5017df121b76a720c6c4bd4753eebd909093cdc2
- id: F_20261110_1520_cannbench-two-agent-operators
  author: guoyork
  author_email: yongkang_guo@pku.edu.cn
  git_blob: e7cae35e65078620a9fb9a71c443915e9033f202
- id: F_20261110_1500_cannbench-950dt-knowledge
  author: guoyork
  author_email: yongkang_guo@pku.edu.cn
  git_blob: b2a87b953f81a10e08e3face7da3267a71f49f83
---


# CANNBench 产物优化设计

CANNBench 场景用通用产物算子修改固定算子源码，由 Target 在指定设备执行官方正确性和性能测量，Benchmark 校验原报告并接纳分数。

## 职责与代码

固定算子源码、官方评分、受管探针与准入。跨模块接口沿所属 Spec 维护。

```text
./
├── examples/cannbench/
│   ├── config/
│   │   └── operators.yaml  # 通用阶段绑定
│   └── src/
│       ├── optimize_operator.py  # 运行装配与恢复
│       ├── checks.py  # 交付检查
│       └── gate.py  # 领域准入
└── adapters/benchmarks/cannbench/
    ├── benchmark.py  # 官方评分
    └── tools.py  # 受管探针
```

[optimize_operator.py](../../../../examples/cannbench/src/optimize_operator.py) · [operators.yaml](../../../../examples/cannbench/config/operators.yaml) · [benchmark.py](../../../../adapters/benchmarks/cannbench/benchmark.py) · [tools.py](../../../../adapters/benchmarks/cannbench/tools.py) · [gate.py](../../../../examples/cannbench/src/gate.py)

## 机制与交接

```mermaid
flowchart TD
任务与父本 --> 联合或单体诊断
联合或单体诊断 --> 源码实现
源码实现 --> 公开正确性验证
公开正确性验证 --> Filter
Filter --> 官方性能评测
官方性能评测 --> Gate
```

知识 bundle、任务文件、设备策略和评分条件参与冻结。串行流程保留 A/B 与增益准入；tree_exploration 用完整公开正确性回执交付，性能评估在分支交付后统一进行，允许保留正确但未超父本的探索候选。公开反馈不能泄漏私有 checker；局部探针不替代正式全量评测。

## 行为契约与经验

- [固定 CANNBench 算子产物调优](../../specs/S-17-cannbench-product-tuning.md)
- [CANNBench 官方评分适配](../../specs/S-16-cannbench-grading.md)
- [CANNBench 探针汇总器隔离继承的 Python 模块路径](../../notes/N-20261127-cannbench-probe-summary-python-isolation.md)

## 来源与署名

以下为迁移前的文档标识与原署名。源文件正文可在 Git 基线 `4eff5b388bec85faad22ac7a0c592ba98893db25` 追溯；也可用 `git show <sources.git_blob>` 读取对应原文；本页描述当前机制，历史验收不作为本次验证结果。

| 来源 | 原作者 | 原邮箱 |
| --- | --- | --- |
| `S_17_cannbench-product-tuning` | guoyork | yongkang_guo@pku.edu.cn |
| `F_20261126_1135_transpose-baseline` | guoyork | yongkang_guo@pku.edu.cn |
| `F_20261109_1222_cannforge-product-loop` | guoyork | yongkang_guo@pku.edu.cn |
| `F_20261110_1610_cannbench-profiling-api` | guoyork | yongkang_guo@pku.edu.cn |
| `F_20261120_1441_cannbench_diagnosis_plan` | zhangzhongteng | zhangzhongteng1@huawei.com |
| `F_20261109_1456_cannbench-runtime-image` | guoyork | yongkang_guo@pku.edu.cn |
| `F_20261109_1150_cannbench-official-grading` | guoyork | yongkang_guo@pku.edu.cn |
| `F_20261110_1520_cannbench-two-agent-operators` | guoyork | yongkang_guo@pku.edu.cn |
| `F_20261110_1500_cannbench-950dt-knowledge` | guoyork | yongkang_guo@pku.edu.cn |


## 执行同步评分、资源租约与远端脱离派发

CANN 执行主体迁入 `adapters/targets/cannbench/execution.py`，本地/远端传输迁入同目录 `client.py`。`device_selection.py` 保留 CANN 领域配置校验与隔离命令构造，动态选卡通过 `leased_device_config` 委托底座 `SqliteResourceLeaseManager`（默认使用宿主机共享 SQLite 账本 `~/.cache/corsi/leases/resource-leases-<host>.sqlite3` 或 `CORSI_LEASE_DB_PATH`）与共享探针 `AscendNpuProbe`（SSH 模式通过远端 `ps` 查询 `uid_lookup`，不探测本地 `/proc`）持有排他 SQLite 租约（绑定 `affinity_group` 同卡亲和并在结束时执行 `VerifyingRelease` 清场核验，`ProbeError` 标 `retryable=False`，释放异常/隔离通过 `runtime_logging.emit` 记录）。`paired_comparison.py` 使用 `leased_device_config(..., affinity_group=...)` 保障配对臂同卡租约绑定；远端脱离执行在 `adapters/targets/cannbench/client.py` 的 `dispatch_detached` 中自包含实现（仅支持 `local`/`ssh`/`detached_ssh`，移除 `remote_daemon`，独立 `runner` 目录、远端 `/bin/bash`、`pgid` 终止与 Fail-Closed 空观测核验、仅拉取 `stdout.log`/`stderr.log`、有限次 SSH 轮询重试、`verify_clean == False` 或 `returncode is None` 报 `_remote_uncertain`），编译失败与确定性超时标为 `retryable=False`。Target 的单次执行保存源码包、原始报告和日志，并返回绑定执行与条件身份的 `score_receipt`。Benchmark 的正式 `grade()` 有回执时核对工件摘要、算子及分数，投影公开
反馈，不重复测量；无回执时直接调用同一执行器一次，再校验结果。历史 Benchmark 探针接口和 client 导入委托到同一执行实现。

原有 profiling 和动态设备派发跟随执行侧。评估器仍单独提交
execute 和 grade；因此已完成测量后的校验失败可重试或恢复，无须重复远程调用。
新配方把官方测量时限分配给 execute，grade 默认 60 秒。原有绑定名称保持可用，但
已冻结运行按旧身份继续或另建运行，不在恢复过程中升级输出协议。

缺回执回退是单向调用执行器，不重新进入 Target 或 grade；已有但无效的回执失败时
不回退。由于无回执分支可能测量，评分不声明 retry_safe，手写配置按需增加判分时限。
