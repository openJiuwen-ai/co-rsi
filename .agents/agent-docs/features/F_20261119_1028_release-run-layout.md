---
id: F_20261119_1028_release-run-layout
title: CO-RSI 运行入口与发行目录拆分
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
created: '2026-11-19'
designs: []
design_note: 用户在聊天中确认目标目录、公开命令、发行边界和验收计划。
modules:
- src/corsi/run
- src/corsi/reports
- src/corsi/agents
- src/corsi/adapters/benchmarks
- config
- plugins/rsi-lab
files:
- src/corsi/cli.py
- src/corsi/run/command.py
- src/corsi/run/experiment_run.py
- src/corsi/run/profiles.py
- pyproject.toml
- compose.yaml
- plugins/rsi-lab/tools/rsi_lab_core.py
- plugins/rsi-lab/tools/rsi_lab_dataset.py
- plugins/rsi-lab/tools/rsi_lab_records.py
- plugins/rsi-lab/frontend/dist/app.js
---

# CO-RSI 运行入口与发行目录拆分

本次实施以 97fc4504 为基线，延续 [官方示例和工作区迁移](F_20261118_1718_open-source-layout.md)，按用户确认的新目录把运行准备、报告、Agent 材料、benchmark 数据声明及测试输入交给各自的维护模块。运行与配置契约见 [S_11](../specs/corsi/S_11_recipe-assembly.md) 和 [S_12](../specs/corsi/S_12_unified-cli.md)。

## 运行方式与兼容

Experiment YAML 和 Recipe 共用 `corsi run`。新命令用 `--output` 指定运行目录。Recipe 身份写入前中断时，统一入口可同时接受原 Recipe 与恢复参数。新建或选择冻结基线时，运行目录记录基线模式。恢复读取保存的配置与归档，旧版本在归档中保存的冻结评估模式也可识别。索引、摘要刷新和配对比较复用原有事实读取与条件核验。当前命令从 `corsi --help` 查询，实验流程见 [CLI 使用指南](../../../docs/zh/tutorial/01-first-evolution.md)。

发行资源定位到各自消费者。SearchQA 的源码模板与 wheel profile 从案例目录中的同一份 YAML 构建。Agent 和 benchmark 资源按发行清单纳入。内部冒烟的组装和数据从源码包移到 tests。WorkSwarm 继续将用户 YAML 存在用户运行目录。新建 Harness 和论文运行分别使用同一 CLI 的 Experiment 和 Recipe 入口。

## 验证结果

| 范围 | 实际结果 |
| --- | --- |
| 配置与权限 | 与 97fc4504 的 57 份展开配置和规范化 Recipe 逐字节相同。比较覆盖官方案例、研究组合、内置 profile 和历史配置。 |
| sdist 与 wheel | 从只含工作检出交付文件的源码快照构建 sdist，再构建 wheel。30 项显式文件字节匹配。包含 MiniAgent 许可与 NOTICE、SearchQA 评分声明和 AlgoTune 上游许可。研究 YAML、测试题、凭据及运行数据均在归档外。仓外安装解析 12 份内置 profile、准备固定 SearchQA 题集，并运行外部 Recipe。 |
| 停止与恢复 | 从旧版本创建的运行移走原 Recipe。新 CLI 读取并返回原终态，Archive 字节保持一致。独立基线从直接配置和先准备两种入口启动，统一恢复沿用已有 Test。真实 Docker 的 Lab 并发中断恢复保留已完成分支。 |
| SearchQA | Compose 默认独立基线完成 32/32 道 Test，零失败计分。CLI 与 WorkSwarm Web 各运行 2/1/1 小规模演进，题集清单、根版本、选中版本及最终评分一致。Lab 归档记录的 YAML 来源摘要与页面生成文件一致。 |
| 论文 | CLI 与 WorkSwarm Web 各执行一次修订和完整 Test。真实 TeX 编译完成，候选在 Gate 被拒绝。初始快照、最终选中版本和 L1 评分一致。 |
| 扩展与报告 | 按开发指南注册 Filter 和编排器。运行归档记录了 Prompt 字节上限检查结果。配对比较和目录索引完成，索引返回零模型调用。 |
| JiuwenSwarm | Linux amd64 / Python 3.12 使用固定源码缓存完成安装和环境检查，核对 6 个上游源码提交与已锁定依赖。7 项原生测试通过。 |

WorkSwarm Web 来自 JiuwenClaw 的本地 upstream/develop 跟踪提交 fdc28e35c0ad7bf3b7c6c0135254e78a1009daff。页面通过真实侧栏、iframe 和 Gateway 创建、拒绝冲突并启动实验。两份结果页均显示选中版本、候选快照 ID 和完整 Test 指标。模型请求使用本地 HTTP 测试服务。其余 QA 组合的仓外验证覆盖 profile 解析，不含全部公开语料的实际模型演进。CANNBench 使用 stub，官方 NPU 验证保留为已知缺口。

迁移前的代表性配置与用于恢复核验的运行留在本地 `CO-RSI/v1_mvp/local_runs/release-layout-validation/`。该目录由 Git 忽略。

## 终端帮助与使用教程

由 argparse 维护命令摘要、输入约束和示例。SearchQA 的基线、演进、比较与恢复步骤集中在 [CLI 使用指南](../../../docs/zh/tutorial/01-first-evolution.md)。这次调整保留原命令、选项、默认值和组合约束。

在本地虚拟环境通过 70 项 CLI、Doctor 和实验报告测试。10 个帮助入口均成功退出，窄终端复测通过。内置 SearchQA 演进配置展开为 MiniAgent、`skillopt2000` 和 `skillopt_hard_f1`，模型调用数为 0。评估和恢复回归使用本地测试场景。

CLI 收敛复查覆盖身份写入前的 SIGINT、传原 Recipe 恢复、身份已写入后的参数冲突和退役入口退出码。冻结前中断使用同一输出路径继续准备，未执行评估。
