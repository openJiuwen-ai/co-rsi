---
id: F_20261119_1946_managed-harness-environment
title: 按 Harness 后端拆分受管环境实现
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
created: '2026-11-19'
designs: []
design_note: 用户在会话中确认模块职责、三个注册入口、环境兼容性和验收顺序。
modules:
- src/corsi/agents
- src/corsi/substrate/process
- src/corsi/run
files:
- src/corsi/agents/environment.py
- src/corsi/agents/jiuwenswarm/environment.py
- src/corsi/agents/jiuwenswarm/container_entry.py
- src/corsi/agents/registry.py
- src/corsi/adapters/process/command.py
- src/corsi/run/experiment.py
- src/corsi/run/harness.py
- src/corsi/doctor.py
- src/corsi/doctor_probes.py
---

# 按 Harness 后端拆分受管环境实现

公共环境检查继续由 CLI 调用。JiuwenSwarm 自己解释原有环境目录和 `backend.json`。接口与不变量见 [S_15](../specs/corsi/S_15_agent-components.md#5-统一包与可选环境)，运行文件布局见[前次后端迁移](F_20261119_1153_jiuwenswarm-runtime-layout.md)。

## 实施决策

实验装配和普通 Doctor 通过注册表读取所选后端的元数据。独立 Worker 查自己的后端。同后端 Worker 只有在声明独立环境时才另行装配。规划复用完整检查会启动解释器，因此读取和探测使用不同注册入口。准备、受管执行和容器内校验沿用完整检查。

JiuwenSwarm 安装与 Docker 深度探测使用同一受管命令函数。保留原有超时、取消、脱敏、进程回收和 Docker 资源清理语义。旧环境的定义摘要和锁文件沿用原格式。

## 验证

- 基线定向测试 101 项通过、36 项失败。失败用例仍引用已退役的 FlashRSI 注册函数、旧错误消息或旧编排名。本次更新了这些测试中的过期引用和断言。
- 修改后定向回归 194 项通过，覆盖共享环境、独立 Worker、环境后端不匹配、普通 Doctor、RSI Lab 及容器入口契约。
- 候选 wheel 在含既有 JiuwenSwarm 环境的 Linux amd64 镜像中完成规划、完整检查、安装复用及 Task 子进程导入，`backend.json` 摘要保持一致。原生 Worker 使用本地 SSE 模型服务完成调用和取消，两项集成测试通过。MiniAgent 的公共 CLI 检查返回 `ready: true` 和 `model_calls: 0`。
- Docker 深度探测创建并删除实际容器。另在创建成功后触发取消，再查询确认容器已删除。受管命令单独验证了超时和脱敏。新环境从空目录联网安装未执行。
