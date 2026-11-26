---
id: F_20261125_1621_official_examples_consolidation
title: 收敛 SearchQA 配方并迁移官方 Harness 自检
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules: [src/corsi/run, src/corsi/adapters/benchmarks, plugins/rsi-lab, examples]
files: [src/corsi/run/profiles.py, src/corsi/run/experiment.py, src/corsi/adapters/benchmarks/hello_world.py, plugins/rsi-lab/tools/rsi_lab_core.py, compose.yaml, config/official_cases.json]
designs: [D-20261125-1040-official-harness-integration]
---

# 收敛 SearchQA 配方并迁移官方 Harness 自检

本轮基于 `f58ffd28539447aa95cf5a88a9395bae6d97ccb6` 及前序 Harness 和执行操作的未提交工作树。正式 SearchQA 配方复用既有演进文件，旧基线在加载时投影，避免两份配置的题量、Target 和计分条件分别演变。RSI Lab 的旧入口继续交给框架解析。当前入口与兼容范围见 [SearchQA 案例](../../../examples/searchqa_harness/README.md) 和 [S_11](../specs/corsi/S_11_recipe-assembly.md)。

独立主审先核对 Hello World 任务与评分路径，再复查迁移。自检使用嵌入 Benchmark，运行时准备私有答案，沿用原 ReferenceAnswer 的任务身份、用量和评分检查。原 Codex 搜索演进配方移到测试夹具，保留资源过滤和 Worker 绑定断言。固定运行时的命令见 [Hello World 自检](../../../examples/hello_world/README.md)。按需准备内核的步骤见[内核源码实验](../../../docs/zh/how-to/install.md#内核源码实验)。

## 验证

- SearchQA 旧内置名称装配的完整语义配置与迁移前逐字段相等。显式迁移两个旧 `extends` 父配置时，叶节点的名称与 Target 参数覆盖生效，基线和演进分别保持零次与四次尝试。正式案例的划分、评分和 epoch 沿用原值。
- CLI、配置、Lab、归档训练、本地源码装配等定向回归 96 项通过，2 项按环境跳过。RSI Lab 前端 13 项通过。独立复查涵盖三个 Lab 基线别名、从正式配方生成零次尝试配置、旧运行和 Codex 绑定。修复了别名误选演进以及基线生成时比较旧演进 Scope 的问题。
- 仓外 wheel 使用四个官方 Docker 运行时和回环模型替身，在正式 Broker 预算策略下通过正例、负例和恢复测试。每种回答各用一条模型请求，恢复后归档字节和请求次数一致。默认 Compose 实跑分别完成 SearchQA 32/32 和 Pi 自检 1/1。两次使用本地模型替身，任务评分有效，分别收到 32 次和 1 次模型请求。
- 官方 Docker 与打包回归覆盖 Codex 插件、工具、取消和源码产物挂载。用既有 DSH 与 Pi 源码环境的副本验证仓外源码入口及恢复。Pi Worker 用例使用含 `/usr/bin/pi` 退出脚本的既有 canary 镜像，复核编辑仍由正式 CLI 完成。[Docker 回归](../../../tests/integration/sandbox/test_hello_world_broker.py)

在线凭据、真实模型评分和 Codex Rust 原生重编译留待相应环境验证。
