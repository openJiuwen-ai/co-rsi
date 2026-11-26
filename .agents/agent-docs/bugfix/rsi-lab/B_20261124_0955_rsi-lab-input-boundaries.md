---
id: B_20261124_0955_rsi-lab-input-boundaries
title: RSI Lab 归档、CLI 与原生会话边界修复
type: B
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules: [plugins/rsi-lab]
files:
  - plugins/rsi-lab/tools/rsi_lab_records.py
  - plugins/rsi-lab/tools/rsi_lab_core.py
  - plugins/rsi-lab/tools/rsi_lab_cli.cjs
  - plugins/rsi-lab/tools/rsi_lab_native.py
  - plugins/rsi-lab/tools/rsi_lab_api.py
  - plugins/rsi-lab/extension.py
designs: []
design_note: 按已确认的编码规范整改方案修复现有接口边界。
updated: 2026-11-24
---

# RSI Lab 归档、CLI 与原生会话边界修复

基线 `4b7915bd` 中，归档行的 JSON 能解析但形状异常时，论文产物接口可能返回 Python 属性错误。事件分页和论文产物读取现在复用记录与事件对象校验。API 回归将非法 JSON、顶层数组、事件数组和缺失事件放在两条合法快照之间，验证两条快照顺序和文件统计均保留。

CLI 以前会将原型继承属性视为有效动作，接受超过 Node 定时器范围的整数，并在接收 `null` 帧时抛出属性错误。回归通过参数入口与独立的本地 WebSocket 对端覆盖动作、上下限、帧顺序和无效 payload。有效业务失败仍保留原错误码，断连与超时仍只发一次请求。

原生会话使用受管 JSON 持久化回执。回归覆盖完整回执复用、不同用户被拒绝，以及项目已持久化后重试仅创建会话。扩展通过 API 的具名入口装配派发，普通请求不获取 SDK 客户端，需要 SDK 的请求在服务未绑定时得到明确失败。验证使用本地 SDK 替身与已注册的 RPC 处理函数，未执行真实 WorkSwarm 会话。

## 事件分页补充回归

正式归档首行是数组时，运行身份读取曾在解析第一条数据时抛出类型错误。事件对象的 record_id 是数组时，正式流与过程流也会在去重阶段抛出类型错误。现在分页从第一条具备有效身份的完整正式事件绑定 run_id，并在去重前校验两个身份字段。回归通过 `GET /api/events` 与两个流的分页入口验证坏行所在页标记 gap、游标越过坏行，以及下一页仍返回后续合法事件。
