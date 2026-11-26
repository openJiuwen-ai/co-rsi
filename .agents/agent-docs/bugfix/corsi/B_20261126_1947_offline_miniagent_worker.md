---
id: B_20261126_1947_offline_miniagent_worker
title: 离线演进测试显式选择本机 MiniAgent Worker
type: B
author: zhangzhongteng
modules:
- tests/integration/experiments
files:
- tests/integration/experiments/test_native_methods.py
- tests/integration/experiments/test_resource_evolution.py
designs: []
design_note: 通过已有公开配置恢复离线实验夹具的运行环境。
author_email: zhangzhongteng1@huawei.com
---

# 离线演进测试显式选择本机 MiniAgent Worker

旧测试替换了 Target 的传输，使其在宿主进程调用本地 HTTP 模型替身。Worker 仍通过公开 Experiment 装配和真实受管执行运行。!18 新增 Worker 镜像选择后，MiniAgent Worker 在未显式选择执行方式时可继承 Target 的 `corsi-corsi:latest`。测试 Target 的替换不会改变这个选择。AHE 夹具中的 `container_image: null` 同样会进入继承分支。

## 修复

两个测试模块的离线演进 YAML 显式声明 `agent.worker.execution: process`。该选项在 `worker_image` 中禁止继承镜像，生成 Recipe 时使用已有 `AgentClient` 与本机 `MiniAgentWorker`。AHE 沿用独立的编辑预算。资源空编辑用例明确验证退出码 0、一次 Worker 请求、`no_change` 和根版本保留。容器回归使用现有真实 Broker 测试服务及当前 wheel 镜像。

## 历史边界与证据

同一 macOS arm64 主机、同一 Python 3.13.18 环境，用 `git archive` 解出两份源码并分别绑定各自 `PYTHONPATH`。原 QA 候选、提交及父提交执行同一份九个 pytest 节点清单。Loopback HTTP 模型替身在允许本地端口的环境运行。合并提交 `623d34f6c6194571efb5d79ee411aaf220ae22fc` 的直接父提交是 `efb1c9804022c9749d166df9f5e1d0605aefe75e`。前者正文记录 `!18 merge feat/host-cli-sandbox-runtime into develop`、`Created-by: z2tng`、`Merged-by: z2tng` 和 `See merge request: Agent_RSI/CO-RSI!18`。父提交正文记录 !17，创建者为 longyongliu。

- GEPA SearchQA/HotpotQA、OPRO SearchQA 的终评降为零分，归档中 Worker 缺少 `CORSI_BROKER_URL`，替身收到零个 Worker 请求。ACE SearchQA 同一 Worker 错误使已提交反思后的中断注入点无法触发。
- AHE 的 `prompt_skill` 与 `new_middleware` 均在编辑阶段以 `KeyError: 'CORSI_BROKER_URL'` 失败。
- 资源演进的 `skill` 和 `joint` 终评为零，`empty` 留下 `failed`，预期状态为 `no_change`。

原候选和 !18 各有九项失败，pytest 退出码均为 1。证据目录为 `/tmp/corsi-worker.UZQixH`，含原 QA 补丁和未跟踪文件归档、节点清单、历史和返修日志及退出码。验证使用本地模型替身。

父提交九项全部通过，pytest 退出码 0。合并提交新增的 Worker 镜像继承与失败同时出现，四种方法和资源演进使用同一条 Worker 装配路径。AHE 历史版本的同名用例覆盖文件、用量与恢复，!18 另外加入了当前 AgentClient 的冻结预算断言。

## 返修验证

- `test_native_methods.py` 运行结果为 12 项通过、1 项因未指定镜像跳过，退出码 0。四个修改和迁移参数与两个内置 AHE 参数均通过。核对流式请求、训练与终评隔离、候选文件、AHE 工具调用和用量、ACE 中断后续跑及完成态恢复零新增请求。
- `test_resource_evolution.py` 七项通过，退出码 0。增加退出码和请求计数断言后独立重跑 `empty`，通过且 pytest 退出码 0。
- 既有 Broker 测试服务配合从本次 wheel 构建的本地 Linux arm64 验证镜像，四项通过，退出码 0。覆盖流式 Task、容器 AHE 的文件边界和资源清理，以及两种模型传输协议。旧 `corsi-corsi:latest` 上的失败来自镜像内代码的资源契约不匹配，当前 wheel 的容器回归通过。单独启用镜像的外部命令编辑器容器场景也通过，同批 17 个 Broker 环境和 Harness 选择回归通过。
- 原 QA 补丁和未跟踪文件的保留情况已在写入本记录前通过字节对照。生产代码保持原 QA 候选版本，未提交。
