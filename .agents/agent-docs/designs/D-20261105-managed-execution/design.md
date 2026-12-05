---
id: D-20261105-managed-execution
type: D
title: 受管执行与结束确认设计
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules:
- managed-execution
files:
- src/corsi/kernel/execution/supervisor.py
- src/corsi/kernel/execution/process_scope.py
- src/corsi/substrate/process/supervision.py
- src/corsi/substrate/sandbox/client.py
sources:
- id: F_20261114_1737_stage-timeouts-retries
  author: zhangzhongteng
  author_email: zhangzhongteng1@huawei.com
  git_blob: 97e0ee77eb77753c11faf4200ec5a09a990513b3
- id: B_20261119_1951_evaluation-deadline-broker-recovery
  author: longyongliu
  author_email: longyongliu@huawei.com
  git_blob: f50feac860d0b935a0a10cc7151511d864ed7a01
---

# 受管执行与结束确认设计

受管执行管理一次物理调用的启动、截止时间、结果和结束证据。调用方决定业务输入和重试，执行器回答“这次执行是否真的结束，原结果能否交回”。例如 Target 已输出答案但后台子进程仍存活时，答案文件不能代替结束证明。

## 1. 代码与维护边界

```text
src/corsi/kernel/execution/
├── supervisor.py      # 请求身份、Supervisor、结果发布及恢复查询
├── process_scope.py   # 归属登记、关闭接纳、平台观测与结束证明
└── worker_events.py   # 受管 Worker 的事件交接
src/corsi/substrate/process/
├── supervision.py    # 原生命令的进程生命周期
└── _parent_guard.py   # 父进程通道与所属调用组回收
```

| 责任 | 归属 |
| --- | --- |
| 逻辑调用 key、并发调度、阶段提交和业务恢复资格 | Kernel 与 Orchestrator/评估层 |
| execution_id 的固定请求、物理执行、结束确认和结果查询 | 本模块 |
| 容器网络、挂载、模型网关及资源归属 | [sandbox](../D-20261114-sandbox/design.md) |
| 临时工作区的业务内容与正式产物保存 | 调用方及存储模块 |

本设计从[原运行底座设计](../D-20261105-kernel-runtime/design.md)拆出执行监督职责，沿用其署名。原文中的调度、存储、计量和迁移不归入本模块。

## 2. 请求、结果与结束证明

请求绑定实现、参数、工作区、模型配置和固定 deadline。同一 execution_id 再次进入时核对身份，一致则查询已有执行，不再启动第二份。业务重执行由上层分配新的执行身份。

| 记录 | 能证明什么 | 不能单独证明什么 |
| --- | --- | --- |
| request.json | 固定请求与时限 | 调用是否实际启动、完成 |
| 业务结果 | 方法返回的内容及事实 | 后台子进程、容器是否结束 |
| finished.json 与结束证据 | 按所属范围检查过的执行终止事实 | 上层阶段已经提交或候选晋升 |
| termination-recheck.json | 对原身份进行的当前复查 | 不补写过去未发生的观测历史 |

[ProcessExecutor](../../../../src/corsi/kernel/execution/supervisor.py)负责交接，当前接口与字段由 [S-10](../../specs/S-10-managed-execution.md)维护。平台实现路径并非平台实测声明；本次文档整理不声称完成 Windows 或 Docker 现场验收。

## 3. 收尾流程

```mermaid
flowchart TD
    A[正常返回、失败、取消或超时] --> B[关闭接纳并处理已接受登记]
    B --> C[终止所属进程并回收直接子进程]
    C --> D[读取登记，完整观测所属范围]
    D --> E{满足两次完整空观测}
    E -->|否或未知| F[ExecutionUncertain，阻止替代执行]
    E -->|是| G[保存结束证据]
    G --> H[核对沙箱清理和审计]
    H --> I[交回可核验结果，由上层决定继续]
```

关闭接纳、等待直接子进程和读取登记后的观测分别使用有限窗口。前置 I/O 不应耗尽后续观测机会，但这不把同步登记 I/O 变成可硬抢占操作，也不增加业务答题时间。原因见[独立收尾窗口 N](../../notes/N-20261118-independent-cleanup-windows.md)。

## 4. 恢复与未知状态

持有执行锁、旧成员尚未结束、登记不完整或平台观测失败时，不推断执行已结束。旧结束记录可按现行协议做单独复查，原业务结果和原结束文件保持原样。缺少业务结果不表示远端副作用没有发生，执行管理也不撤销已发生的外部操作。

本地 Worker 结束后仍需按已登记 sandbox-scopes 对账。容器清理确认与审计保存各有完成点，恢复只补未完成交接，不为收取审计重发业务。规则见 [Broker 生命周期](../../specs/S-31-broker-lifecycle.md)。

## 5. 验证与来源署名

[执行测试](../../../../tests/unit_tests/kernel/test_execution.py)覆盖公开执行入口，[收尾窗口测试](../../../../tests/unit_tests/kernel/test_cleanup_windows.py)覆盖慢持久化及不足观测反例。真实进程测试和受控时钟分别证明不同范围；没有运行的环境不计为通过。

本设计主来源作者为 zhangzhongteng（zhangzhongteng1@huawei.com）。收尾故障依据来自 [B_20261118_1646](../../notes/N-20261118-independent-cleanup-windows.md)，其原作者 longyongliu（longyongliu@huawei.com）保留在对应 N 中。

## 行为契约与经验

- [受管执行规约](../../specs/S-10-managed-execution.md)
- [执行收尾为什么需要独立观测窗口](../../notes/N-20261118-independent-cleanup-windows.md)


## 执行时间与收尾事实

业务是否超期依据固定 deadline 和可信结束时间，外围等待还包含进程回收与审计结算，不能直接当作业务执行时长。结束证明与 audit_saved 分别回答进程是否已停、用量是否保存；恢复只补原执行的清理或审计，不重发评分。旧请求只在精确识别原协议并核验身份和证明后沿用旧语义，不补造缺失时间。详见 [S-10](../../specs/S-10-managed-execution.md) 和 [S-31](../../specs/S-31-broker-lifecycle.md)。

## 来源与署名

原署名与原文 Git blob 保存在 frontmatter 的 `sources`；可用 `git show <git_blob>` 读取。历史验证不作为本次验证结果。

| 来源 | 原作者 | 原邮箱 |
| --- | --- | --- |
| `F_20261114_1737_stage-timeouts-retries` | zhangzhongteng | zhangzhongteng1@huawei.com |
| `B_20261119_1951_evaluation-deadline-broker-recovery` | longyongliu | longyongliu@huawei.com |
