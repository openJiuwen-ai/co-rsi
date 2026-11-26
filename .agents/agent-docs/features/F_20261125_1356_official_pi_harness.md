---
id: F_20261125_1356_official_pi_harness
title: Pi Coding Agent 三类接入与本地验收
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules: [src/corsi/agents/pi, src/corsi/agents, src/corsi/adapters, src/corsi/substrate/sandbox]
files: [src/corsi/agents/pi/container_entry.py, src/corsi/agents/pi/source/build.sh, src/corsi/agents/node_source.py, tests/integration/sandbox/test_pi_cli_broker.py]
designs: [D-20261125-1040-official-harness-integration]
---

# Pi Coding Agent 三类接入与本地验收

候选基于已提交的 `f58ffd28` 和当前 worktree 的前序阶段。pi.dev、npm 和 GitHub `stable` 均对应官方 `v1.6.0`，标签提交为 `faac585884ae2c013a6b1400f3e9e77f10b34bac`。[发行来源](https://pi.dev/changelog) · [当前规约](../specs/corsi/S_15_agent-components.md#pi-coding-agent)

## 实施

Worker 复用 `agentic_mutator` 的 CLI 参数与 JSON 终态判定，使用 Broker Task 和 Scope 写回。固定 Target 使用相同的预编译 npm 包。安装读取官方锁定清单的两个文件，并按 npm 发布摘要补齐清单中官方 Pi 包未填写的 integrity。Task 以固定绝对路径运行 Node 24.22.3 和 CLI，独立保存临时状态，通过可信 Chat Completions 网关取模型结果。

源码 Target 使用官方源仓的编译和 bundling 入口，从新快照构建 CLI，并与固定运行时共用已核验的外部 npm 依赖。显式源码准备运行官方模型数据生成和产物编译。直接执行编译和资源复制入口，避免上游聚合脚本额外执行静态检查。Pi 与 DSH 共享 Node 构建生命周期、产物校验挂载和适配器执行管理。各后端保留独立的构建脚本、发行身份及启动协议。

## 实测

- **配置和兼容**。定向回归 68 项通过，包含原 `agentic_mutator` CLI 行为和 Codex Rust 小型构建夹具。DSH 原生回归 6 项、Codex 原生回归 8 项通过。
- **原生运行时配合模型替身**。真实 Docker、Broker、Node 和官方 Pi CLI 的 Pi 用例 9 项通过。Worker 完成问答、Bash 往返、Scope 写回和取消审计。固定 Target 的两个快照使用同一镜像，实际模型输入分别出现对应指令与扩展标记。版本错误和扩展激活失败均未发出模型请求。
- **源构建与隔离**。同一官方提交编译两份产物，候选修改 `packages/agent/src/agent-loop.ts` 中的 `tool_execution_end` 结果细节。只有候选轨迹记录标记，两份任务均完成真实 Bash 工具往返。并发请求复用既有产物，缺失 Broker 回执时零模型请求，构建取消确认容器清理且没有发布回执。测试镜像在 `/usr/bin/pi` 放置调用即退出 99 的替身，Worker 和两类 Target 仍由指定 CLI 成功执行。
- **仓外 wheel**。安装 wheel 后，固定和源码 Target 均通过 SearchQA 单题夹具评测，各判对 1 题。两次 `evaluate --resume` 各保留 1 次模型请求。wheel SHA-256 为 `2c5850c48d19f007ce1d9460f2874509cd48a579765dcbca8dde7634a070ad82`。
- **构建**。macOS arm64 主机，OrbStack Docker 29.8.2，Docker 可用 10 CPU，构建容器上限 6 CPU、12 GiB。使用已下载的依赖缓存构建基线用时 29.616 秒，离线候选编译打包用时 4.782 秒，均为容器计时。基线与候选分别占 4,908,159 和 4,910,348 字节。依赖缓存约 326 MiB，构建工作区约 852 MiB。空闲块采样无法可靠测定峰值。
- **身份**。Task canary 镜像为 `sha256:1c9d000c2090046fa94c02a91c76a9bfe762cc11b07509e03d8ff5ff51ebb0d2`。基线与候选构建产物 SHA-256 为 `503ebc711f79be32d05bd3e28b0b5dc03b1ce24c3406c9f15dd3db0ba5f96e7c` 与 `e73b1ea91d2a35e263f1fcdca785f5a98ab42a50b054ec998c4bdc846bb339e5`。

仓外证据目录为 `/private/tmp/corsi-pi.JY8dMr`。测试日志见 `pi-final.log`、`shared-regression.log`、`dsh-regression.log` 和 `codex-regression.log`。源码构建与发布回执在 `managed`。复现 canary 时，在正式 Task 镜像下派生一层，将可执行的退出码 99 脚本放到 `/usr/bin/pi` 后设置 `CORSI_PI_TASK_IMAGE`。源码环境通过 `CORSI_PI_SOURCE_ENV` 传入。

## 遗留

没有独立 Chat Completions 凭据，真实模型待验。原生验证覆盖 Linux arm64，amd64 待复跑。未找到独立的 `code-quality` Skill，使用仓库 AGENTS 和 jw-review 检视。未运行静态检查。

## 返修

首次安装和 Node 源码产物恢复的修复及复验见 [首次安装与源码产物恢复](../bugfix/corsi/B_20261125_1406_node_source_publication_recovery.md)。
