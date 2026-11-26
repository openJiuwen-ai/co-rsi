---
id: D-20261123-1644-rsi-lab-external-run-control
title: RSI Lab 外部实验启动与容器接管
slug: rsi-lab-external-run-control
status: shipped
stage: archive
archived-date: '2026-11-24'
author: guoyork
author_email: yongkang_guo@pku.edu.cn
reviewers: [用户]
approved-date: 2026-11-23
created: 2026-11-23
updated: '2026-11-24'
domain: tooling
modules:
- plugins/rsi-lab
tags: [docker, run-control, compatibility]
scope: 插件脚本入口、外部容器接管、执行身份与状态一致性
related: [D-20261118-1003-rsi-lab-paper-artifact]
type: D
files: []
---

# RSI Lab 外部实验启动与容器接管

[产品主设计](../../proposals/D-20261123-1634-rsi-lab-module/design.md#启动或接管再控制作业) · [作业控制规约](../../../specs/rsi-lab/S_04_run-control.md) · [实施记录](../../../features/F_20261123_1707_rsi-lab-external-run-control.md) · [故障记录](../../../bugfix/rsi-lab/B_20261123_1707_rsi-lab-external-run-control.md)


## 1. 背景、目标与范围

用户先在插件外执行 `docker run`，再手改 `.rsi_lab/jobs.json` 绑定实验名、容器和目录。外部脚本依赖了内部字段，并与 Gateway 的读改写竞争。目标是让脚本通过公开入口启动或接管实验，由插件维护登记与控制能力。

基线为 `co-rsi/develop` 的 `6a7e907d`。已核实调用链：页面或对话工具 → `rsi_lab_api.dispatch` / `start_run` → 登记 → 后台流水线。Gateway 的 `plugin.rsi_lab.http` 已通过本地 WebSocket 暴露请求路由。

源码中已核实的缺口：

- 缺少脚本客户端；从短命 Python 进程直接调用 `start_run` 会使后台线程寿命依赖调用进程。
- `list_containers` 只扫描 `corsi-` 名称；`_describe_container` 要求 `/work` 挂载并从命令猜测目录。
- `_execution_names` 未读取单数 `job.container`，但 `stop_run` 会读取。查询和停止可能识别不同执行对象。
- `discover_runs` 在 `local_runs/` 不存在时提前返回，可能漏掉容器中的实验。
- `_JOBS_LOCK` 只在进程内生效；原子替换文件不能解决独立进程间的覆盖。

以上是代码事实，尚未执行真实 Docker 复现。本次包含脚本入口、显式接管、身份解析修复及回归；框架 Recipe、业务归档和模型调用语义继续沿用原契约。不提供任意 shell 提交服务，不扩展为多 Gateway 共享状态目录的调度系统。

## 2. 整体方案与决策

这是独立的新接入决定；已有产物 Recipe、Harness 和实验助手方案继续负责各自的创建和启动，本方案复用这些入口。

```mermaid
flowchart LR
    Script[外部脚本 CLI] -->|本地 WebSocket| Gateway[现有 Gateway RPC]
    Gateway --> Router[插件 API]
    Router --> Start[现有受管启动]
    Router --> Adopt[显式接管]
    Start --> Registry[插件内部登记]
    Adopt --> Registry
    Adopt -->|核实身份与目录| Docker[Docker inspect]
    Registry --> Observe[列表 详情 停止]
    Observe --> Docker
```

脚本只收发公开请求，不导入核心或读写状态文件。Gateway 已有长期进程、后台任务与进程内锁；脚本退出不终止流水线。代价是 Gateway 必须在线。多个 Gateway 同时写同一状态目录不属于支持范围。

不采用独立脚本导入核心，原因是后台线程寿命与多进程覆盖；不开放 jobs 格式，原因是内部耦合仍存在；不新增服务或数据库，原因是唯一 Gateway 写入入口已能解决当前问题。

## 3. 公开接口草案

新增 `plugins/rsi-lab/tools/rsi_lab_cli.cjs`，使用 Node 内置 WebSocket，沿用 `rsi_lab_native.cjs` 的帧格式及 `plugin.rsi_lab.http`，不新增监听端口。README 明确所需 Node 版本。

```sh
node plugins/rsi-lab/tools/rsi_lab_cli.cjs --root /absolute/co-rsi --port 19000 start --experiment examples/searchqa_harness/evolution.yaml --name demo
node plugins/rsi-lab/tools/rsi_lab_cli.cjs --root /absolute/co-rsi start --experiment examples/searchqa_harness/evolution.yaml --name demo --execute --confirm
node plugins/rsi-lab/tools/rsi_lab_cli.cjs --root /absolute/co-rsi adopt --name demo --container my-existing-container --run-dir /work/runs/demo
node plugins/rsi-lab/tools/rsi_lab_cli.cjs --root /absolute/co-rsi list
node plugins/rsi-lab/tools/rsi_lab_cli.cjs --root /absolute/co-rsi detail --name demo
node plugins/rsi-lab/tools/rsi_lab_cli.cjs --root /absolute/co-rsi stop --name demo
```

`start` 使用现有 `POST /api/start`，默认预演；只有 `--execute --confirm` 才实际启动。支持现有 image、env_file、steps 参数。成功表示请求被接受，终态通过 list/detail 查询。

新增 `POST /api/adopt` 与对话工具 action=adopt，复用核心函数 `adopt_run(root: Path, payload: dict[str, Any]) -> dict[str, Any]`。它校验并保存绑定，不启动、重启或停止容器，不调用模型。

| 输入 | 约束与含义 |
| --- | --- |
| root | 现有平台绝对路径 |
| name | 必填，既有安全运行名，平台内唯一 |
| container | 必填容器名或 ID，通过 inspect 固定为完整不可变 ID |
| run_dir | 必填，容器内正式归档目录的规范 POSIX 绝对路径，拒绝根目录、空值及路径穿越 |

接管要求确认容器存在，并只读核验目录包含 CO-RSI 归档或准备身份；无法证明目录身份则拒绝。无需名称前缀或 `/work` 挂载。通过 Docker 读取目录并复用镜像机制，不接受任意宿主写入路径。

成功响应含 success、name、container_id 和实时 execution；内部 job 结构不构成新接口兼容承诺。失败沿用 success=false、code、error。CLI 输出单个 JSON，成功退出 0；输入、连接、超时或业务错误退出非零。连接固定 loopback，端口默认 19000。变更请求超时后不自动重发，先查询实际状态。

## 4. 身份、状态与控制

接管登记包含来源、运行名、完整容器 ID、容器目录和镜像元数据。调用者不传运行状态。相同名称、ID、目录重复请求幂等；同名不同绑定、同一容器目录绑定不同名称、与既有受管作业冲突均拒绝，禁止覆盖。

校验后在 `_CONTROL_LOCK` 与 `_JOBS_LOCK` 保护下重新检查冲突并提交。控制前 inspect 完整 ID；旧容器被删除并以同名重建时不得控制新容器。

列表、详情与停止使用同一登记身份和 `_execution_names`，直接 inspect 已登记 ID；不依赖扫描前缀或特定挂载。无普通宿主目录也能列出接管运行。业务文件保存在插件的只读镜像目录；同步失败不把 Docker 已确认的 running 降为 unknown。

Docker 确认运行显示 running；确认退出显示退出或中断；确认容器不存在时保留记录并显示中断；daemon / inspect 失败显示 unknown 及原因。业务完成与执行状态继续分离。停止先返回 stopping，后台停止原 ID 并确认退出后才显示 stopped。

接管不生成任意命令的恢复配方。已有恢复入口仅对可验证的框架恢复命令生效。删除沿用确认流程，对接管记录仅处理对应容器与插件镜像，不推断或删除外部卷及宿主源目录。

## 5. 并发、持久化与兼容

受支持的外部变更统一由同一个 Gateway 执行，外部脚本不读改写 jobs。插件在现有锁内最新读取、复查冲突、原子替换。并发接管、启动和停止不能丢失其他作业的更新。

登记前崩溃不影响已运行容器，可以重试；登记后响应丢失，通过相同绑定重试返回原记录。Gateway 重启从原 ID 恢复观测。Docker 校验与登记不是原子事务，容器之后退出由下次观测反映；接管失败不补偿性停止容器。

旧 jobs 保持可读，无需用户修改或清空。兼容 container、containers 和旧命名约定，修复查询控制不一致。旧记录继续原行为，新接管固定 ID，不隐式迁移旧绑定。原自动发现保留，新契约不依赖它。

## 6. 实施与交接

| 位置 | 计划改动 |
| --- | --- |
| rsi_lab_core.py | 接管、身份解析、接管发现与镜像、无宿主目录的列表、状态控制回归 |
| rsi_lab_api.py / rsi_lab_run_tool.py | 新增 adopt，复用核心 |
| 新 rsi_lab_cli.cjs | 参数、Gateway 请求、超时、JSON 与退出码 |
| README / 插件操作 skill | 统一启动、旧容器接管、内部文件边界、Node 和单 Gateway 要求 |
| tests/plugins/rsi_lab/ | Python 行为、Node 假 Gateway、可运行时的真实 Docker 验证 |
| specs/rsi-lab/ / bugfix/rsi-lab/ | 生效后的公开契约与实际根因、验证证据 |

先核心与 API，再客户端和对话工具，最后验证及只读检视。提交计划为一个 `fix(rsi-lab): unify external run control and container adoption`，包含代码、测试、使用说明与 D/B/S 文档。用户原始请求已授权最终推送 co-rsi/develop；本方案需先确认后实施。

## 7. 验证设计与通过条件

| ID | 场景与入口 | 通过条件 |
| --- | --- | --- |
| V-01 | 假 Gateway 接收 CLI start | 既有 RPC 与 /api/start；默认预演，执行需显式确认；生命周期交给 Gateway |
| V-02 | 无 local_runs，非 corsi 前缀、非 /work 挂载，adopt 后 list/detail | 单一绑定，列表可见，状态与目录正确 |
| V-03 | 重复、冲突、并发登记 | 幂等或明确冲突；控制线程顺序并独立读取最终记录，无覆盖 |
| V-04 | 容器退出、删除、同名替换、Docker 失败、Gateway 重载 | 状态有据，原 ID 保留，不控制替换容器 |
| V-05 | 历史 container、多步 containers、停止接管作业 | 查询停止对象一致，确认后 stopped，不改业务归档、不删除外部卷 |
| V-06 | 不存在容器、非法或非 CO-RSI 目录、同步失败 | 失败无登记，原因可见；同步失败保留已确认运行态 |
| V-07 | CLI 连接失败、断连、超时、业务失败、非法参数 | 非零退出，输出可供脚本处理，不自动重试产生副作用 |
| V-08 | 已有插件 Python / 前端测试 | 受管启动、恢复、自动发现与业务归档回归通过 |

真实 Docker 使用本地确定性组件，不调用真实模型。若本机缺 Docker / 镜像，记录未执行项与替代证据，不能将模拟结果称为真实联调通过。

## 8. 评审与待确认

2026-11-23：用户同意先设计再修复；用户已明确确认按本方案修复并推送。主要取舍是 Gateway 在线依赖；离线明确失败，不回退为文件写入。多 Gateway 共享状态和通用外部命令恢复不在本次支持范围。尚无实现或验证结论。
