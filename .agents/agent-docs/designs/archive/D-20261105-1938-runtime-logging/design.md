---
id: D-20261105-1938-runtime-logging
title: 运行日志与执行事实补齐设计方案
slug: runtime-logging
status: superseded
stage: archive
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
reviewers:
- 用户
approved-date: '2026-11-05'
created: '2026-11-05'
updated: '2026-11-23'
domain: observability
modules:
- src/corsi/substrate/telemetry
- src/corsi/kernel
scope: 运行日志归属、SDK 接入、脱敏、日志失败降级及执行事实关联
related:
- D-20261105-1420-kernel-runtime
- D-20261105-1541-recipe-assembly
type: D
files: []
archived-date: '2026-11-23'
superseded-by: D-20261105-1420-kernel-runtime
---

# 运行日志与执行事实补齐设计方案

> 2026-11-23 维护位置调整。整理前阶段为 active，状态为 in-development。归档保留原方案和当时的评审依据。

- 正式事实、诊断日志、脱敏及恢复边界。[执行事实、事件与运行日志](../../active/D-20261105-1420-kernel-runtime/design.md#执行事实事件与运行日志)

本方案复用 openJiuwen 日志后端，补齐 CO-RSI 的运行作用域、日志归属和诊断信息。阶段产物继续幂等提交，实际重执行及消耗分别保留，过程日志持续追加。本文定义开发方案；行为依据为 [S_14](../../../specs/corsi/S_14_runtime-logging.md)，当前尚未实施。

## 1. 设计定位与阅读说明

一次 Mutate 失败后重试成功，应该留下两次调用的证据和一份正式阶段结果。恢复时复用结果，但仍记录本次恢复经过。本文围绕这一场景连接正式事实、调用证据和日志，先说明复用边界，再说明接入与验收。

本方案补充既有记录与恢复设计，不替代其身份、预算、提交或终态规则。SDK 接入实验只用于确认技术可行性，不能代替框架的端到端实现验收。

## 2. 背景、目标与范围

### 2.1 当前行为

当前 Archive 按 record_id 去重，Journal 保存阶段结果和调用信息，Evaluator 保存 call_started、call、recovery。ProcessExecutor 以执行身份派生目录，并使用追加模式保存 worker.log、supervisor.log。主进程缺少统一过程日志，SDK 默认输出受工作目录影响；初始化和普通阶段的重试动作尚未统一表达。

SDK 默认配置包含文件轮转及有限备份数。configure_log_config 会重置全局 LogManager，而 DefaultLogger 构造时会清理同名 Python logger 的处理器。因此，直接在宿主进程改全局配置或复用宿主 logger 名称，会影响其他代码。

### 2.2 目标与范围

本次覆盖公共装配、Kernel、Evaluator、执行器和 CLI 的日志交接，补齐普通阶段与准备调用的恢复事实、执行结束信息。算子和适配器自行选择日志接口，框架不增加算子日志能力声明，也不修改六步接口。

日志保存范围包括框架事件、受控 SDK 输出及受管 stdout/stderr。第三方自行打开的任意文件由其维护。开发者可以使用运行目录保存这些文件，但框架不扫描和迁移它们。

## 3. 设计约束与待决事项

已确认行为包括：所有日志使用 .log 后缀、持续追加、不增加删除逻辑、日志文件故障不影响正常执行、允许突然退出丢失未写出日志、保持正式产物幂等和调用方日志配置不变。工程方案采用当前依赖 openjiuwen==0.1.20.post1；升级 SDK 时重新验证扩展点。

当前技术方案已获用户确认，无未决设计事项。完整多进程捕获、持续输出压力及运行恢复属于开发验收范围，不能由单进程 SDK 实验推定通过。首版不增加 Recipe 日志配置字段，使用明确的框架默认值，避免把日志选项混入运行行为身份。

## 4. 总体方案与设计取舍

### 4.1 模块协作

框架通过薄接入模块建立日志作用域，复用 SDK 的 DefaultLogger 和标准 logging 的追加文件处理器。接入模块只处理路径、关联字段、脱敏和失败降级。业务模块负责产生过程事件，Archive 与 Journal 继续负责提交事实。

```mermaid
flowchart TD
    A[公共装配和 Kernel] --> B[运行日志作用域]
    B --> C[SDK DefaultLogger]
    C --> D[脱敏格式器和非致命追加处理器]
    D --> E[runtime.log]
    A --> F[Archive 与 Journal]
    G[受管 worker 内 SDK 日志] --> H[子进程 SDK 接入]
    H --> I[sdk.log]
    J[worker stdout 和 stderr] --> K[监督进程排空与脱敏]
    K --> L[worker.log]
```

图中日志通路不向正式状态提供恢复依据。SDK 日志与 stdout/stderr 分别收集，组件只输出一次的信息不因为框架同时配置 SDK 文件和控制台而重复保存。

### 4.2 决策与备选

主进程直接创建唯一名称的 DefaultLogger，output 为空、propagate 为 false，再通过 add_handler 挂载自有处理器。名称使用作用域内唯一值，避免 SDK 清除已有同名处理器。框架不调用全局 configure_log_config、reset 或 basicConfig。作用域退出时仅移除并关闭自己创建的处理器。复用 SDK 后端的代价是依赖具体版本的 DefaultLogger 扩展接口，需在依赖升级时验证。

框架拥有的独立 worker 可以在组件导入前配置 SDK。选择 SDK 默认后端并关闭内置输出，使用一个子进程根处理器接收传播的 SDK 事件，写入本次执行的 sdk.log；动态创建的 SDK logger 也可走该路径。根处理器同时可以承接愿意传播的 Python 日志，不要求组件采用 SDK。组件自行关闭传播、换后端或建立文件输出后，其自有输出由组件负责。

不采用“主进程临时修改全局配置后再恢复”，因为期间可能影响宿主输出并关闭其处理器。不采用 SDK 默认轮转文件处理器，因为它带有旧文件删除行为。也不把所有 SDK 日志改成 stdout 再混入 worker.log，独立文件更容易定位来源。日志后端本身不重写，只补足框架所需处理器和格式器。

## 5. 详细设计

### 5.1 日志布局与作用域

公共装配在身份及运行目录确定后建立作用域，覆盖初始化准备、run、evaluate 和 audit；Kernel 的直接入口也需要等价接入。已有作用域内进入 Kernel 不重复挂载。PreparedRun 释放运行资源时释放日志处理器。无运行身份的 Recipe 校验只使用临时执行目录和终端，不能创建一个虚假的正式 run。

```text
run_dir/
  archive.jsonl
  logs/runtime.log
  executions/<现有执行目录>/
    request.json
    owner.json
    result.json
    finished.json
    worker.log
    supervisor.log
    sdk.log
```

主进程只保证框架自有日志进入 runtime.log。宿主已配置的 SDK logger 保持原行为，不声称能在不改变宿主配置的情况下截获其所有 SDK 输出。框架的模型调用本来就在 worker 中执行，其 SDK 日志归属上述 sdk.log。若今后新增框架管理的主进程 SDK 调用，应显式绑定自有 handler，不通过重置宿主配置扩展捕获范围。

所有目标路径从运行或执行目录解析为绝对路径。日志仅追加，不轮转、不按容量删除。report 保持只读，未确定身份时的错误仅在终端说明。测试在临时目录运行，需要保留的调研证据放在 .agents/local；框架不依赖该个人目录。

### 5.2 薄接入模块与接口

拟新增内部模块 corsi.substrate.runtime_logging，提供运行作用域与输出处理器，不增加公共算子接口。目标内部入口为 `run_log_scope(directory, run_id)` 上下文管理器；调用点使用 `emit(event, *, level="INFO", message="", **context)` 产生框架事件。已有运行作用域复用同一 sink，不因嵌套调用增加输出。

作用域持有 SDK logger、自有处理器、运行标识和秘密值集合。秘密值只存在内存，来自运行实际使用的环境和配置，不保存到日志关联文件或请求元数据。默认 INFO，DEBUG 默认关闭。退出时尽力刷新与关闭，错误只导致日志降级。

runtime.log 每行是一个 JSON 对象，包含时间、level、source、event、message，以及适用的 run_id、attempt_id、evaluation_id、stage、execution_id、ordinal。日志格式不是新的正式事件协议，不增加 record_id、业务 sequence 或恢复状态机。上下文不适用的字段省略。自有 logger 的框架前缀与独立作用域标记避免碰到宿主名称；多线程或异步上下文通过显式上下文或 ContextVar 绑定，不以进程全局 current_run 路由。

### 5.3 SDK 接入与宿主隔离

主进程导入 SDK 日志模块后直接构造专属 DefaultLogger，使用 add_handler/remove_handler 接口。自有 handler 在格式化后做最终脱敏，异常堆栈与消息一起处理。不得设置宿主 root logger、logging.raiseExceptions 或其他全局级别。

独立 worker 在 construct、build_model 及可能初始化 SDK 的业务模块导入前执行 bootstrap：将 SDK default 后端的 common、interface、prompt_builder、performance 输出设置为空，显式配置绝对路径；安装框架的根处理器写 sdk.log。该作用域拥有整个 worker 的框架日志配置，可以在退出时释放。监督进程使用自有日志输出，异常处理也进入同一脱敏边界，避免额外保留未经处理的 supervisor 输出文件。

SDK 默认结构化事件清洗只遮盖部分内容字段，普通消息清洗主要处理控制字符，因此统一脱敏放在框架拥有的最终输出端。所用 SDK 后端已固定，首版不增加后端选择器。

### 5.4 受管输出与非致命日志失败

worker 的 stdout/stderr 合流到监督进程持有的管道，由监督进程持续读取并脱敏写入 worker.log。读取不能阻塞超时检查或取消处理，采用独立排空线程，监督主循环继续检查取消和截止时间。监督进程在确认 worker 及其受管进程组结束后排空可读尾部，再结束收集。调度者退出时监督进程仍负责终止和收集，不能把 worker 输出管道交给已经退出的调度者单独持有。

追加文件处理器在打开、写入、刷新和关闭出错时切换为丢弃，首次出错尽力向独立 stderr 提醒一次。提醒失败直接忽略，不再次调用 logger。输出收集器继续排空管道，不将磁盘失败传递给 worker。SDK 引导失败也降级，不因日志模块异常触发模型重试。管道建立或进程启动本身失败属于执行设施错误，由 S_10 处理。

文本收集使用增量解码，已知秘密值匹配跨读取分块保留必要尾部。行级规则在完整行上处理；对超长无换行输出使用有界缓冲，溢出部分以明确省略标记替代并继续排空，避免为保存日志耗尽内存。缓冲大小属于实现参数，开发时以跨块秘密、超长行和持续输出验收确定，不引入用户配置。日志文件保持追加和已有字节，不能以缓冲限制删除历史文件。

### 5.5 脱敏复用与边界

优先扩展现有 _archive_storage.redact 的字段及已知值机制，统一 CLI 与日志使用的秘密值收集，避免重复维护规则。参考 FlashRSI 从嵌套配置与环境识别凭据字段，按秘密长度降序替换；参考 RSIHub 处理 URL 用户信息与常见凭据赋值。token 用量字段不因名称中含 token 就整体遮盖，字段识别需区分凭据与计量。

脱敏依次覆盖结构化字段、格式化后的文本及异常堆栈。JSON 转义后的已知值也需要测试，不能先编码后只匹配原始字节。使用 SDK 的事件字段清洗思路控制日志内容，不把相同删字段规则应用到正式评分产物。运行日志不自动投影给算子，Sealed 的日志也不成为可读历史。

只有框架拥有的输出端受此保证约束。宿主已有 handler 不被替换，第三方自建文件和任意编码后的未知秘密不在可证明覆盖范围内。测试只使用虚构凭据，不读取真实 .env 作为试验数据。

### 5.6 正式执行事实补齐

继续使用现有 execution_id、Journal、EvaluationRecorder。调度前的开始记录表达发起意图，owner.json 表达已启动进程，result.json 表达调用返回，finished.json 表达监督者确认进程结束。字段未知时保留未知，不以调度时间冒充实际启动或结束时间。

准备调用及普通阶段在真正决定重执行时，以原逻辑键和失败 ordinal 派生稳定恢复键，保存 previous_execution_id、next_ordinal、reason 及决定时间；重复恢复读取原事实。评估复用现有 recovery 记录，不重复新增一套。同一阶段的保存重试继续沿用原记录和原产物，不转成新的执行。

ProcessExecutor.recover 的返回补充 execution 元数据：execution_id、已知的启动和结束时间、returncode、termination_reason。业务 status/value 保留原定义。例如 worker 捕获业务异常后正常退出，returncode 可以为零而业务 status 为 failed。原始 finished.json 保持不可变，上层补充关联而不覆盖旧记录。运行中使用的稳定恢复键与日志字段分别维护，日志格式变化不影响恢复身份。

新结果通过 Journal 或评估事实持久化；已有不可变记录不追加字段后重新提交同 ID。旧运行缺少补充字段时返回未知或读取现有结束文件形成查询视图，不能把后来的查询时间写成当时的事实。日志路径通过执行目录约定定位，不为增长中的日志创建固定摘要引用。

### 5.7 正常与恢复流程

首次进入运行时建立日志作用域并记录进入事件，内核先保存调度事实，再启动调用；调用过程中 SDK 和受管输出分别追加。收到结束结果后先处理正式调用事实和用量，再按原有规则提交阶段结果。完成正式提交后记录成功过程日志，日志失败不撤销提交。

恢复时先依据已有事实核对进程与阶段状态。已提交结果直接复用并记录复用日志；允许重执行时先保存恢复决定，再使用下一执行序号。相同结果写入失败时只重试原提交，可以追加多条写入过程日志；预算、固定截止时间和计量继续沿用原规则。

## 6. 影响面与实施设计

开发顺序为：先实现内部日志作用域与脱敏接入，再接入装配、内核、评估及 CLI，随后调整执行器输出收集和 SDK bootstrap，最后补齐执行事实与集成验收。修改 execution.py 时必须保留结束确认和调度者退出后的进程回收能力。

对应源码为 assembly.py、runtime.py、evaluation.py、execution.py、journal.py、worker_model.py、evaluator.py、_archive_storage.py 与 cli.py。Recipe 临时校验也通过执行器运行，需要验证不产生仓库根日志。S_14 独立维护日志契约；S_04、S_07、S_10 只补充各自负责的交接，不复制本方案。

## 7. 兼容与迁移

不改旧执行目录名、归档身份或快照身份。旧日志保持原样，新恢复过程只追加；旧运行没有 sdk.log 或 runtime.log 时按需建立。新的日志选项不进入运行身份，业务结果和恢复计数保持现有语义。

不扫描重写旧日志，不补造已丢失的过程，也不宣称旧日志已经脱敏。Python 调用方已有 SDK 配置和 handler 保持原样；多个独立 run 的框架 logger 相互隔离。

## 8. 验证设计与通过条件

以下场景在开发阶段实现行为测试。基础 SDK 探针不能代替真实进程、恢复和故障注入验收；模型调用可以使用确定性替身，无需真实 API。

- V-01：同一 Mutate 首次可恢复失败、第二次成功；两次调用及开销保留，正式结果和接纳事实各自去重，两次日志可定位。
- V-02：阶段提交后退出并恢复；不重新执行组件，只新增恢复和复用过程日志。仅结果写入重试时，调用次数与用量不增加。
- V-03：在同一进程预置宿主 logger、SDK 配置和 handler，连续或交错运行两个独立 run；宿主配置及输出不变，框架日志不重复、不串运行，退出后自有 handler 已释放。
- V-04：CLI init/run/eval 与 Python 公共入口均按绝对运行目录写日志；更换 cwd 后路径不变；report 不产生写入，Recipe 临时校验不留下仓库根 SDK 日志。
- V-05：worker 使用常见及动态 SDK 分类 logger、print 和 stderr；输出进入相应 .log，不因默认 SDK 双输出重复保存。多个执行不会共写 sdk.log。
- V-06：在日志创建、写入、刷新、关闭位置分别注入 OSError，并输出超过管道容量的数据；业务继续，过程不死锁，取消仍能结束受管进程。正式记录故障仍按原有规则停止。
- V-07：普通消息、嵌套字段、URL 认证信息、异常堆栈、转义字符串及跨块输出携带虚构秘密；框架保存的日志不含已知秘密，token 用量仍可读，宿主既有记录未被修改。
- V-08：调度者异常退出、worker 被终止和超长输出；既有日志保留，尾部丢失或省略可识别，不产生删除逻辑。监督者确认结束，恢复不刷新截止时间。
- V-09：读取旧运行以及缺少新增执行字段的记录；不改变原记录或终态，未知字段保持未知。业务失败但进程退出码零时两类状态均可查。

## 9. 设计风险与已知限制

SDK DefaultLogger 基于进程级 logging 名称管理，需要唯一名称并释放自有 handler；configure_log_config 只用于框架独立子进程。SDK 升级或第三方在 worker 中主动重配日志可能改变传播行为，验收应覆盖固定依赖并将组件自有通道排除在框架保证外。

日志保存为尽力而为，不提供每条 fsync 或严格全局排序。受管进程的生命周期范围仍为 S_10 的 POSIX 进程组；脱离受管组的进程和组件自写文件不因本方案取得额外保证。持续追加会消耗磁盘，框架不增加自动删除或保留期限。

## 10. 按日期记录的评审与设计修订

2026-11-05，用户确认阶段产物幂等、实际调用分别保留、日志使用 .log 并追加；日志文件失败不影响任务，不增加删除逻辑，组件自行选择日志接口，同时保持宿主已有日志配置。首次确认覆盖行为边界。随后用户审阅整理后的 Spec 与 Design 并回复“没有问题”，确认 SDK 接入及工程方案；据此登记设计批准。

## 11. 工程依据与开发交接

调研针对 CO-RSI 基线 3ffd109、安装的 openjiuwen 0.1.20.post1、RSIHub d655429 与 FlashRSI 9e9e6b2。下面列出可定位的源码及采用边界，正式设计不依赖本地探针日志才能理解。

- SDK：`openjiuwen/core/common/logging/default/default_impl.py` 的 DefaultLogger、add_handler/remove_handler、exception；`log_config.py` 的 configure_log_config；`manager.py` 的 reset/get_logger；`base_impl.py` 的消息清洗；`events.py` 的 sanitize_event_for_logging。复用 logger 和扩展点，不沿用全局重置、默认轮转或假设自动凭据脱敏。
- FlashRSI：`RSI/code/FlashRSI/flashrsi/_records.py` 的 _secrets、_redact、_write_record 收集配置及环境秘密并递归替换；其记录以独占创建模式保存。采用脱敏思路，不把其单次产物写法当作日志追加实现。`_launch.py` 入口使用 basicConfig；不照搬到嵌入式主进程。
- RSIHub：`RSI/code/RSIHub/src/evolve/candidate/smoke.py` 的 _redact 在保存前处理 stdout/stderr、URL 用户信息和凭据文本；`agent_launcher.py` 在一次调用完成后 write_text 保存 stdout.log/stderr.log。采用输出归属和文本规则，不照搬整段覆盖写入，也不推断所有路径都已脱敏。
- 本地可行性实验验证了 SDK 专属 logger、不改变宿主配置、追加写入、格式化后堆栈脱敏、失败处理器降级和动态 SDK logger 路由。原始探针位于 `.agents/local/runtime-logging-design-20261105/`；这些证据只支持接入选择，不代表本方案已完成开发。

开发需阅读 [S_04](../../../specs/corsi/S_04_version-records.md)、[S_07](../../../specs/corsi/S_07_kernel-runtime.md)、[S_10](../../../specs/corsi/S_10_managed-execution.md) 和 [S_14](../../../specs/corsi/S_14_runtime-logging.md)，按第 8 节组织验收。尚无实施归档；方案已具备交给 jw-dev 的条件，开发尚未开始。
