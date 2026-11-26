---
id: D-20261123-1840-rsi-lab-native-sessions
title: RSI Lab SDK 原生可见会话与配方边界
slug: rsi-lab-native-sessions
status: in-development
stage: active
author: guoyork
author_email: yongkang_guo@pku.edu.cn
reviewers: [用户]
created: 2026-11-23
updated: '2026-11-24'
approved-date: 2026-11-23
domain: tooling
modules:
- plugins/rsi-lab
related: [D-20261118-1707-rsi-lab-experiment-assistant]
scope: 原生项目与持久会话创建、桌面可见性、移除准备后的 Recipe 改写
type: D
files: []
---

# RSI Lab SDK 原生可见会话与配方边界

本文维护 RSI Lab 的宿主客户端、原生资源回执，以及创建、复用与卸载的生命周期。产品主设计说明方案确认怎样交给作业控制。 [产品主设计](../../proposals/D-20261123-1634-rsi-lab-module/design.md#原生会话与实验助手) · [助手契约](../../../specs/rsi-lab/S_03_experiment-assistant.md#原生会话与方案确认) · [宿主适配代码](../../../../../plugins/rsi-lab/tools/rsi_lab_native.py) · [实施与验证](../../../features/F_20261123_1850_rsi-lab-native-sessions.md)

## 目标与确认

用户在听取 SDK 调用方式及 Recipe 补写问题后同意尝试，并明确要求能在桌面端看到任务。设计沿用既有实验助手的方案确认、续接及模型预算语义；新任务不绕过原生审批，不直接读写 Jiuwen 会话数据库。用户授权的是上述方案的试用与修复，不代表已完成桌面验收。

## 已核实依据与取舍

本机 WorkSwarm SDK 的 ApplicationPluginServices.require_agent_client 提供 AgentServer 客户端；内置应用插件以 send_request 和公共 E2A 规范化入口调用 AgentServer。项目/会话创建仍由原生 AgentServer 负责。原插件丢弃 services，通过 Node 回连 Gateway 完成项目、会话和聊天全部动作。

SDK send_request_stream 的请求流与桌面全局聊天事件不是同一个生命周期；内置插件对审批与中断还依赖专门任务服务。直接复制这些宿主内部实现会增加侵入。因此本次只把项目与持久化会话创建交给注入的 SDK 客户端，聊天、审批及取消继续使用现有公开 Gateway 通道。保留一个 Node 协议适配器是明确取舍，不宣称完全移除了 Node 或改写宿主任务服务。

GEPA 的正式编排由 src/corsi/run/native_methods.py 的 recipe_options 与算子装配产生。插件旧 _inject_gepa_population 在 prepare 后补写 input/recipe.yaml 越过配置编译边界，应直接删除，配置错误由框架报告。

## 目标链路

页面 → 插件 SDK 绑定 → 注入 AgentClient 创建原生 project 与 persist_session 会话 → 插件保存返回的 project_id/session_id 回执 → 公开 Gateway 在该会话发送聊天。规划完成后仍由用户确认启动实验。

新增内部 Python 原生会话适配器；它接收宿主客户端及当前事件循环，从工作线程用 run_coroutine_threadsafe 请求原生项目/会话。客户端可能是宿主提供的可更新引用，在每次调用时读取。使用当前连接的宿主用户身份。缺少 SDK 服务或不能确认身份时明确报错，不回退为写宿主文件。

相同作业使用 native-session.json 保存的原生 ID；修订、修复和取消复用原会话，不创建替代任务。项目创建后先保存回执，再创建持久会话；session.create 使用稳定 create_token。回执属于插件，不是原生会话事实源。SDK 只承担原生资源创建；插件卸载只撤销本地等待，不替用户删除或取消已持久化任务。

API 接线通过函数参数向实验助手和数据集导入传递会话准备/执行函数，不使用进程全局 SDK 客户端、不改变 sys.path，不导入宿主其他插件的私有任务服务。HTTP/RPC 公开操作与既有响应继续兼容。

## 验收与失败处理

1. 以注入客户端替身核对 project.create 和 session.create，包含 persist_session、project_id、project_dir、create_token；再次调用复用 ID，修订不创建新项目。
2. 原生项目和会话在真实宿主 project.list / 项目会话列表可读取；桌面端能找到命名任务。只读 UI 检查与服务查询分别记录，不能相互冒充。
3. 聊天仍走原生 Gateway，同一会话接收审批和续接；仅创建 ID 不算完成聊天/审批联调。无条件的端到端承诺以真实证据为准。
4. 创建失败或超时保留已取得的回执，不执行聊天；不修改 Jiuwen 的配置、会话文件或数据库。
5. 代表性 prepare/run 流程后，框架生成 Recipe 的字节和身份保持不变；GEPA 的当前正式编译入口仍生成 population 编排。
6. 保留精简后的插件核心测试；新增聚焦原生会话与配方归属的少量行为测试，不扩展大量参数组合。

## 开发交接

开发时同步 S_03 与本次 F/B 记录、部署清单和说明。沿用之前已授权的 co-rsi/develop 提交推送范围；不包含其他并行研究场景。实际实现、测试与桌面验证事实由 F/B 保存，不回填本设计。
