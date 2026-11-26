---
id: F_20261105_2010_runtime-logging
title: 运行日志与执行事实补齐实施
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules:
- src/corsi/kernel
- src/corsi/substrate
files:
- src/corsi/substrate/telemetry/runtime_logging.py
- src/corsi/substrate/telemetry/log_redaction.py
- src/corsi/kernel/execution/output_capture.py
- src/corsi/kernel/execution/supervisor.py
- tests/integration/recovery/test_runtime_logging.py
designs:
- D-20261105-1938-runtime-logging
---

# 运行日志与执行事实补齐实施

本次落实 [运行日志设计](../designs/archive/D-20261105-1938-runtime-logging/design.md) 和 [S_14](../specs/corsi/S_14_runtime-logging.md)，覆盖框架日志、受控 SDK 输出、受管进程输出和执行事实交接。验证候选基于 067f29e 及本次工作区修改；该提交相对 3ffd109 仅增加 AGENTS.md 规则，业务代码基线相同。AGENTS.md 的现有本地修改保留。

## 实际实现与边界

主进程以独立 SDK DefaultLogger 和自有处理器追加 runtime.log，运行作用域使用 ContextVar 关联，不重置宿主 SDK 配置。独立 worker 在导入组件前配置 SDK，传播的日志写入该执行的 sdk.log。stdout/stderr 由监督进程排空并写 worker.log；supervisor.log 保存监督进程的诊断输出。文件按实际输出建立，不为没有消息的通道预建空文件。

日志文件不可写时切换为丢弃输出，尽力提醒，继续排空管道。日志不使用 SDK 默认轮转，不增加删除机制。敏感字段和已知秘密值的处理复用原有 redaction，并补充序列化文本、URL 和异常信息。组件自行建立的文件和宿主已有输出端仍由其维护。

普通阶段和准备调用增加稳定恢复事实；执行器返回业务结果的同时提供已知进程结束信息。原记录优先复用，不覆盖旧不可变产物，也不给已经启动的下一执行补造恢复时间。评估沿用已有调用与恢复记录，补充执行元数据。日志不参与恢复、版本资格或用量计算。

## 开发决策与设计关系

本次沿用已确认设计，未增加业务接口或 Recipe 字段。输出收集采用独立排空线程；单条无换行输出超过 65,536 个解码字符时标注省略并继续读取，以免日志收集占满内存。受管进程组结束后等待排空；脱离受管组并继续持有管道的进程不在已有执行所有权保证内。

已有 CLI 和 AlgoTune 场景测试曾要求重复调用后整个目录完全不变。本次按已确认契约调整：正式产物仍逐字节相同，只有 runtime.log 追加新的恢复或复用过程。report 继续要求所有文件不变，不放宽只读断言。

## 验证与交接

开发使用 macOS、项目 .venv 的 Python 3.13.14 和固定 openjiuwen 依赖。模型使用确定性替身，不调用真实 API。定向测试覆盖日志隔离、尾部追加、写入失败和真实受管输出，最终全量回归结果如下。

最初执行器测试受沙箱禁止 ps 查询影响，不能确认进程结束；在允许系统进程查询的环境重验，执行和恢复测试 40 项通过。日志基础测试 8 项通过、真实进程日志测试 7 项通过。CLI 与日志集成一轮 13 项通过，另 1 项因旧的目录字节断言失败，已按上述契约调整后纳入全量回归。

首轮全量回归为 610 passed、2 failed。AlgoTune 的重复执行断言尚未区分日志和正式产物；另一项失败来自测试将 pytest 注入的 LogCaptureHandler 误算为框架资源。针对首次残留点复现确认框架 DiagnosticHandler 已释放，修正检查只约束框架拥有的处理器，保留外部处理器。与此同时补充 SDK 序列化凭据字段、跨块多行秘密值的脱敏用例；定向复验 23 项通过。

最终在冻结代码候选上执行 `.venv/bin/python -m pytest -q --junitxml=.../regression.xml`，结果为 **619 项通过**，JUnit 记录耗时 418.66 秒，无失败或错误。进程退出码为 0；5 条警告均来自 SDK 依赖的弃用提示，详情见对应 output.log。候选文件摘要保存在 `.agents/local/runtime-logging-dev-20261105/candidate.json`，首轮报告另存 regression-first.xml。

原始运行证据保存在 `.agents/local/runtime-logging-dev-20261105/`，最终进程记录为 `.agents/local/artifacts/logs/runtime-logging-regression-final-pw78bhyz/run.json`。未运行格式化或静态检查。设计保持 active/in-development，未提交或推送。

## 检视范围与剩余限制

按 jw-review 核对相对 067f29e 的实际源码差异，覆盖公共装配与 CLI、Kernel 阶段/恢复、Evaluator 调用事实、执行器与输出收集、Archive 失败交接、SDK 作用域和脱敏。检查了旧执行结果优先复用、恢复决定去重、业务失败与进程退出码分离、日志文件失败不触发业务重试，以及自有 handler 的对称释放。

在该范围内未发现尚未处理的可确认问题。这是自动代码检视，不替代人工审查。验证覆盖 macOS 真实进程与离线模型替身；未测试真实模型服务、Linux/Windows 或主动改写框架日志路由的第三方组件。SDK 固定依赖、组件自写文件及脱离受管进程组的边界沿用设计。
