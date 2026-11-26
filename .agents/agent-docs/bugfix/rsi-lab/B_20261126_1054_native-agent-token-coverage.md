---
id: B_20261126_1054_native-agent-token-coverage
title: 通用Agent原生Token用量未进入实验汇总
type: B
author: guoyork
author_email: yongkang_guo@pku.edu.cn
created: '2026-11-26'
updated: '2026-11-26'
designs: []
design_note: 修复已有Token显示的覆盖缺口，沿用原生用量旁路与部分计量语义。
modules:
- src/corsi/adapters/workers/agentic
- library/operators/optimize
- plugins/rsi-lab
files:
- src/corsi/adapters/workers/agentic/native_usage.py
- src/corsi/adapters/workers/agentic/workspace.py
- library/operators/optimize/agentic_mutator.py
- plugins/rsi-lab/tools/rsi_lab_records.py
- plugins/rsi-lab/frontend/dist/app.js
- tests/adapters/workers/test_agentic_native_usage.py
- tests/plugins/rsi_lab/test_rsi_lab.py
---

## 证据与根因

8GB正式运行的插件最初只显示known_tokens=20155、calls=4，同时52条正式记录为未计量，通用外部Agent没有native-usage产物。已完成Agent真实会话存在session_token_usage.sqlite3，usage_events以request_id为主键，记录category/input_tokens/output_tokens；单次示例为27660输入+4032输出。之前agentic执行只归档日志、未读取这一小型原生计量数据库，因而丢失多轮工具驱动模型调用用量。

## 修复与恢复

- 新增只读原生session_usage读取，使用固定SQLite表与request_id去重；输入/输出缺失保留missing_usage_calls与complete=false，不从上下文估算或重复日志加总。数据库连接显式关闭。
- 后续通用WorkSwarm调用结束后根据受管state归属UID定位Agent home，为本调用session_id记录小型native-usage归档；实现身份摘要包含新读器。异常退出仍只记录已观察用量，不宣称费用账单完整。
- 插件同session/sequence去重，原生Agent观测与独立框架已知计量合计；reported_complete结合整体正式覆盖，不因某些原生会话完整就把全实验标成完整。保留原continuous-session原生显示口径。
- 当前冻结运行未热改代码。已用本地观察器只针对其归档引用的agentic-input session_id读取原生数据库，写入本运行logs/native-usage.json旁路文件，后续每30秒随新增归档会话更新。没有读取其它实验会话或修改正式archive.jsonl。该旁路已被轻量摘要同步与缓存签名覆盖。

## 验证

恢复时10会话/300次已计量原生调用：输入29592439、输出532541、合计30124980。随后一次详情读取包含独立框架48377，总reported_tokens=30173357，reported_complete=false；这只是已记录下界，不把尚未归档的在途会话、无provider用量调用或压缩缺失算成零。

SQLite缺失字段/只读读取及汇总去重合并2项通过；Linux 768MB/2CPU离线运行通用Agent交付与新读器27 passed（36.98秒）；关闭连接局部修正后读器测试1 passed。未运行模型或真机评测。历史已停止且未恢复原生数据库的旧运行仍标部分计量，未伪造补数。
