---
id: S_04_run-control
title: RSI Lab 作业运行与控制规约
type: S
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
updated: '2026-11-24'
modules:
- plugins/rsi-lab
- src/corsi/run
files:
- plugins/rsi-lab/tools/rsi_lab_cli.cjs
- plugins/rsi-lab/tools/rsi_lab_api.py
- plugins/rsi-lab/tools/rsi_lab_run_tool.py
- plugins/rsi-lab/tools/rsi_lab_core.py
- plugins/rsi-lab/tools/rsi_lab_records.py
- plugins/rsi-lab/frontend/dist/app.js
- src/corsi/run/experiment_run.py
- tests/plugins/rsi_lab/test_rsi_lab.py
- tests/plugins/rsi_lab/test_external_run_control.py
designs:
- D-20261123-1634-rsi-lab-module
- D-20261116-1028-evolution-orchestrator
- D-20261123-1644-rsi-lab-external-run-control
---

# RSI Lab 作业运行与控制规约

Lab 从用户确认的配置启动新作业，也可显式接管已存在的 CO-RSI 容器。两条路径都在作业记录中建立运行名、目录和执行身份。框架归档维护正式运行身份和业务终态，Lab 负责控制执行并展示最近成功读取的结果。日志与事件协议见 [框架 S_14](../corsi/S_14_runtime-logging.md)。

## 1. 启动、接管与作业身份

同一工作区由一个 Gateway 写入作业记录。外部 CLI 通过 `plugin.rsi_lab.http` 调用公开路由，Gateway 离线时请求失败。多个客户端可并发提交请求，CLI 输出单个 JSON，成功退出 0，失败非零退出。发生超时或断连时，CLI 返回错误，变更请求只发送一次。

CLI 只接受 `start`、`adopt`、`list`、`detail`、`stop`。`--timeout` 的单位为毫秒，取值为 1 到 2147483647 的整数，默认 180000。动作和超时在连接前校验。客户端仅处理当前请求的对象响应帧。匹配请求的 `payload` 必须是带布尔值 `success` 的对象。

### Lab 启动

`POST /api/start` 使用用户确认的 Experiment 或产物 Recipe。首次准备把生成的 Experiment YAML 挂载路径传给 `--config`，框架在输出目录冻结配置并提交准备输入。标准 Experiment 的 prepare 后进入 Runner 自管的初始化和运行。插件保存运行名、原配置引用、运行目录、镜像及可控制的容器或进程身份。预演返回命令和路径，正式启动须 `confirm=true`，CLI 须显式提供 `--execute --confirm`。Gateway 受理后管理后台流水线。运行中的同名作业与尚未确认退出的执行不得重新启动。模板、Scope 及助手确认版本见 [S_01](S_01_artifact-recipes.md)、[S_02](S_02_harness-base.md)、[S_03](S_03_experiment-assistant.md)。

### 接管已有容器

`POST /api/adopt` 和 `rsi_lab_run action=adopt` 接收工作区 `root` 或 `platform_root`、安全运行名 `name`、容器名或 ID `container` 和容器内目录 `run_dir`。目录须为非根目录的 POSIX 绝对路径，拒绝路径穿越。Lab 读取目录中的正式 CO-RSI 归档及配置身份，或在归档尚未建立时读取含 `run_id` 和 `config` 的准备身份。容器名称前缀、挂载位置和运行中状态均可独立于 Lab 的启动约定。接管读取身份并登记，原容器继续保持原执行状态。

Docker inspect 返回的完整 ID 与容器内目录一起持久化。一个容器只绑定一个运行。名称、已有目录或容器绑定冲突返回 `RUN_CONFLICT`。相同运行名、ID 和目录重试返回 `adopted=false`，新绑定返回 `adopted=true`。成功响应包含 `success`、`name`、`container_id`、`execution`、`adopted`。失败响应含 `success=false`、`code` 和 `error`，包括 `CONTAINER_REQUIRED`、`RUN_DIR_INVALID`、`CONTAINER_NOT_FOUND`、`RUN_IDENTITY_INVALID`、`DOCKER_MISSING` 和 `EXECUTION_UNCERTAIN`。

接管、启动和控制操作经同一进程内的控制锁协调。接管校验通过后在作业锁内重读并原子更新登记，再发布镜像。登记失败时不发布镜像。登记成功后同步镜像发布失败时保留绑定并由后续同步重试。查询、停止、恢复与删除始终使用登记的完整 ID。同名容器重建后须单独接管，旧作业继续指向原 ID。

## 2. 查询、停止与中断

`GET /api/runs`、`GET /api/overview` 和 `GET /api/run` 使用同一显示状态。进程或容器仍活跃，以及流水线切换容器或收尾期间，页面显示运行中。退出确认后读取归档，容器镜像在首次定格前重新同步。正常退出后，首次成功读取正式结果和用量视图时同时发布已结束并定格用量。读取或同步出错时提示原因，下次刷新可继续读取。已结束状态和定格用量在后续读取失败时保留。读取成功但用量未知时显示 —，包括零模型调用的实验。确认主动停止后显示已停止，异常退出显示失败。观测失败沿用最近可信的显示状态并展示原因，缺少可信观测时显示待确认。

`POST /api/stop` 在受理前检查能否定位可控制的执行，并按运行方式核对宿主进程身份或 Docker 是否可用。没有可控制的执行时返回 `JOB_NOT_FOUND`，宿主进程身份无法确认或 Docker 不可用时返回 `STOP_UNCONFIRMED`，这些错误均保留原作业状态。

受理后先持久化 `stopping` 和停止请求时间，再交由后台停止已识别的执行。接口返回 `status=stopping`、`stopped=false`，同一停止任务进行中时重复请求返回同一状态。Docker 路径确认相关容器和本地客户端均已退出，宿主执行按受管进程确认。确认退出后写入 `stopped`，退出未能确认时保留 `stopping` 并记录错误。后台失败或完成不得覆盖主动停止意图。

Gateway 重启后通过作业记录重新发现执行。Docker 客户端采用独立进程组且禁用信号转发。停止请求由按钮显示停止中，直至执行退出得到确认。

## 3. 原运行恢复

`POST /api/resume` 先核对旧执行。执行状态为 `running`、`stopping` 或 `unknown`，或原流水线线程仍在运行时，返回 `RUN_BUSY`。

作业记录含原 Experiment 配置引用且没有外部容器时，插件沿用原输出目录、运行名和启动环境，仅重提运行阶段，跳过插件的 `prepare`。结构化 Experiment 用 `run --resume` 或 `evaluate --resume` 读取冻结配置和已准备的 Recipe。直接 Recipe 沿原框架恢复入口。

发现可接管的外部容器时，插件先核对容器原命令是否为受支持的框架运行命令，再重启该容器。两条路径都无法确定原入口时返回 `RESUME_ENTRY_UNKNOWN`，例如仅有卷或只读镜像，或原容器命令无法核实。

插件不修补业务结果或终止证明。是否复用、继续后处理或重派由 [运行恢复](../corsi/S_07_kernel-runtime.md#72-停止与恢复) 裁定，冻结文件和摘要由 [公共装配](../corsi/S_11_recipe-assembly.md#5-新建与恢复)维护。

## 4. 删除

`POST /api/delete` 可预演删除范围。对于接管作业，按登记的 ID 检查原容器，Docker 无法确认时返回错误，原容器仍运行时返回 `RUN_ACTIVE`。确认退出或缺失后，删除范围限于原容器、插件镜像与作业登记。删除原容器失败时返回 `DELETE_FAILED` 并保留登记。外部卷、宿主源目录和同名替换容器均保留。

Lab 自建作业按插件返回的删除范围处理容器、同步镜像、工作区及作业记录。关联运行卷按请求的删除选项处理。

## 5. 结果读取和同步

`GET /api/run` 返回调用、关联 Worker、近况事件、归档结果、执行状态及同步状态。同阶段多个调用按 `call_id` 分别展示，阶段仅用于分组。正式事实与过程事件都只读，通过正式记录及检查过的引用投影。新格式 `stage_result` 只证明算子执行，调用的后处理终态用 `call:*:terminal` 或 `call_result` 判断；缺过程事件保留正式调用，未确认的 Worker 可显示未知。 `runtime:run:finished` 给出已提交的运行终态及理由。预算耗尽与正常完成分别展示。

`evaluation_recorded` 决定评估身份、用途、指标和完整性。完整的 Test 才显示为最终评估结果；TrainProbe 显示为 Train 子集。用量读取已提交的 `usage_recorded` 并按 `(run_id, model_call_id)` 去重，区分部分、未知和未计量。事件页使用 `GET /api/events` 的归档与过程流游标，可按 `call_id`、`execution_id` 过滤。API 游标绑定运行、流、文件和字节偏移，过滤掉的事件仍推进扫描位置。运行身份取自正式归档中首条具有有效身份的完整事件。`run_id` 和用于去重的 `record_id` 均须为非空字符串。遇到完整坏行时跳过该行、推进字节游标并返回 `gap`。过期段和残缺尾部也返回缺口，未写完的尾行等待下次读取。框架的事件存储及基础读取见 [S_14 事件基础链路](../corsi/S_14_runtime-logging.md#6-事件基础链路)。

本地运行直接读目录。外部容器将归档、运行状态、评估、用量、观测、日志、格式和必要身份同步到暂存目录，核对引用后发布镜像。同步失败保留最后一次成功镜像及其时间，页面显示本次错误。后续成功同步可以读到上次尚未展示的归档用量，即使容器已退出。缺少必需引用时标明结果不完整。无需复制 Worker 全部工作区或凭据；分页游标用于读取。

### 群体结果与原生用量

群体详情的 `group_series` 按已完成轮次提供每个角色的保留版本成绩。第 0 点取基线报告。角色晋升时取候选报告，其余状态取本轮父本报告。选中的报告缺少指标时，分数为 `null`。曲线点另附候选成绩、裁决状态和原因。

原生会话 Token 从受管交付的 `native-usage` 工件读取，按会话和轮次去重，在 `usage.native` 和 `reported_tokens` 单独展示。费用、费用完整性和预算沿用正式计量记录。列表、首页、详情和比较使用同一显示用量，未知显示为 —，观测到的零显示为 0。旧运行可从 Jiuwen `session_token_usage.sqlite3` 的只读快照恢复，在 `logs/native-usage.json` 保存带 `run_id` 的补充记录。

群体曲线统一使用实线，以颜色区分角色；全部显示时曲线及点的不透明度为 0.55，单独查看时为 1。相同成绩允许几何重合并混色，不偏移或改写数据。点击角色图例可单独查看，再次点击恢复全部；切换实验重置选择。

验证入口见 [Lab 停止、恢复与同步测试](../../../../tests/plugins/rsi_lab/test_rsi_lab.py)。外部接管、同名容器替换及卷保留见 [接管测试](../../../../tests/plugins/rsi_lab/test_external_run_control.py)。自建作业的真实容器停止和恢复见 [Docker 集成测试](../../../../tests/plugins/rsi_lab/test_rsi_lab_docker.py)。

接管与脚本控制条款源自原 `S_04_external-run-control`（guoyork，yongkang_guo@pku.edu.cn）。[外部控制实施](../../features/F_20261123_1707_rsi-lab-external-run-control.md) · [身份修复与验证](../../bugfix/rsi-lab/B_20261123_1707_rsi-lab-external-run-control.md)


### 列表读取开销边界

实验列表只枚举Docker执行状态、已有本地归档摘要和镜像元数据，不触发运行容器或已停止adopted容器的完整归档复制。首次尚无镜像的列表项可显示执行状态与data_loaded=false；用户打开详情时由既有同步入口取得归档。列表中的归档摘要允许保留最近成功同步值，不因列表轮询重复执行docker cp和完整归档解析。


### 详情摘要、懒读与终态复用

详情首页通过轻量公共投影返回阶段、评测、演化树、用量与运行状态，不解析调用identity或start请求中的完整输入、不内联结果正文和Agent会话日志。完整输入、结果和Agent日志由/api/call-record按归档call_id选择，返回最多65536字节原始归档JSON分页；路径必须来自本运行正式引用并验证SHA256。前端展开/切换时才请求，正文可以翻页，独立缓存不能随摘要镜像替换丢失。

摘要解析按文件size/mtime_ns签名复用并返回副本，归档及观察/用量变化失效。Docker摘要同步以本运行锁隔离；运行中remote revision未变不复制，已停止运行的FinishedAt和成功摘要版本相同时不复制；手动refresh和容器重启变化可重新同步。支持Python和volume的运行仅同步摘要依赖，原始大产物留在运行归档；旧容器首次复制兼容路径保留。缓存不改变正式归档或运行实现身份。


### 概览成功快照

概览复用轻量状态和配置摘要，不读取完整调用输入或同步容器归档。以平台根目录与limit隔离内存/磁盘快照，保留generated_at；原8秒TTL过期后先返回最近成功概览并后台单次重建。无缓存时同步生成，后台失败不丢弃旧结果。overview_cached/overview_refreshing标示缓存来源与刷新状态，启动插件/记录读取器版本变化使旧持久缓存失效。

配置摘要按输入配置、编译Recipe、正式identity及相关启动元数据的签名缓存（最长60秒），状态变更不重复解析未变配置。接管/删除实验需使内存和磁盘概览失效，后台刷新不得跨失效generation发布旧快照。


### 通用Agent用量覆盖

WorkSwarm通用Agent以归档绑定session_id的原生usage_events计量，不以上下文长度估算；request_id去重，缺失字段保留未知。插件对原生session/sequence去重。agentic_session_sqlite来源的原生合计可与独立框架known_tokens合并，reported_source表明来源；reported_complete必须同时满足正式用量覆盖和原生回执完整，不能把部分会话完整误标为全实验完整。日志恢复旁路必须绑定本运行run_id，仅作为已观测用量，不等同费用账单。

## 历史分支

`POST /api/checkpoints` 提供 `list`、`preview` 和 `create`。插件解析运行名与目标工作区，将明确的历史点 ID 和 Recipe 覆盖交给框架。框架准备并发布新目录，由宿主 `corsi run --resume` 启动。启动分支沿用 Lab 的运行控制与框架运行锁。历史选择和导入清单与 CLI 共用实现。 [框架入口](../corsi/S_12_unified-cli.md#历史分支入口)

历史分支菜单按归档轮次组织候选和轮末。候选显示裁决状态及属于该快照的已完成 Train、Validation 评分。选择传递来源运行 ID 与候选节点、快照或轮末 ID。同轮多候选及跨轮复用同一快照时，各历史点均可单独选中。

树探索轮末分支的详情摘要包含导入的已提交谱系。演化图以独立节点展示原有分支，新轮候选继续连接到实际父本。历史分支菜单使用同一正式归档读取继承点。
