---
id: F_20261119_2049_responses-sdk-transport
title: Responses 网关的 SDK 传输与取消
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules:
- src/corsi/substrate/sandbox
files:
  - pyproject.toml
  - uv.lock
  - src/corsi/adapters/broker/responses_gateway.py
  - src/corsi/adapters/broker/service.py
  - src/corsi/substrate/sandbox/broker.py
  - tests/test_codex_harness.py
  - tests/integration/test_codex_sdk_broker.py
designs: []
design_note: 按会话中用户确认的 Responses 网关 SDK 迁移、取消及验收计划实施。
---

# Responses 网关的 SDK 传输与取消

Codex 的 Responses 网关通过锁定的 OpenAI Python SDK 3.45.0 连接上游。网关继续执行 Broker 的路由和预算，保留原生事件并生成请求审计。当前行为契约见 [Agent 组件规范](../specs/corsi/S_15_agent-components.md#codex-python-target-与-harness-登记扩展)。

## 实现决策

SDK 异步流式接口覆盖发送请求、等待响应头和读取字节。Broker 停止网关时可以取消正在等待的任务。网关以整次请求为单位限制时间和流字节数，关闭重试、重定向和环境代理继承。网关保留上游 HTTP 状态码，响应正文使用通用错误。

Broker 先结束 Task，再给 Responses 网关一个有界的退出窗口写出最后一条审计。即使 Task 结果已保存而用量仍在结算，回收路径也会更新审计。调用缺少可验证的终态用量时保留一次物理请求记录，用量为未知。应用层模型客户端沿用现有实现。

## 验证证据

| 验证 | 实际结果 |
| --- | --- |
| 旧网关运行扩充后的 `tests/test_codex_harness.py` | 28 通过。半个 SSE 事件后的取消和持续来流总期限共 2 项失败。 |
| 新网关运行同一组用例 | 30 通过。保留 URL、JSON 请求、工具事件的内容和顺序、失败及未完成终态，并核对实际 POST 次数。 |
| 最终本地回归 | Codex 网关、实验 Broker、沙箱 Broker 和 JiuwenSwarm SSE 相关共 95 项通过，包括 HTTP 307、429、503 及流大小限制。 |
| Linux amd64 实际 Task 镜像和 Docker Broker | 镜像内 SDK 为 3.45.0。4 项通过，包括 Codex 工具往返和三个取消场景。一轮工具往返发出两次 POST，记录两个成功终态和 46 Token。三个取消场景各发出一次 POST，回收前写入最终审计。 |

镜像验收使用真实 Codex 核心、Broker、Task 与网关容器。上游由本地 HTTP 测试替身提供，未访问外部模型服务。
