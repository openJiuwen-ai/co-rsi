---
id: F_20261118_1718_open-source-layout
title: CO-RSI 开源目录与发行资源整理
type: F
author: zhangzhongteng
created: '2026-11-18'
modules:
- examples
- experiments
- src/corsi
- plugins/rsi-lab
files:
- pyproject.toml
- src/corsi/agents/assets.py
- src/corsi/run/experiment.py
- compose.yaml
- plugins/rsi-lab/tools/rsi_lab_core.py
- plugins/rsi-lab/tools/rsi_lab_dataset.py
- plugins/rsi-lab/frontend/dist/app.js
designs: []
design_note: 用户在聊天中确认目录职责、迁移顺序与验收条件。
author_email: zhangzhongteng1@huawei.com
---

# CO-RSI 开源目录与发行资源整理

官方案例从 `examples/` 进入。配置、初始材料和结果阅读方式随各案例维护。三个研究目录分别保存 FlashRSI 初始对照、Harness 方法比较和冻结迁移的运行组合。当前可运行的案例在[官方示例索引](../../../examples/README.md)维护。

## 实施决策

SearchQA 的基线和演进 YAML 维护在案例目录，同一份文件按清单打包为内置 profile。其他 benchmark 的默认配置、共享父配置、固定来源及 Harness 种子归框架维护。安装包按清单收录运行资源。RRSI 是可选运行示例，移到 SearchQA 的 `variants/`。它的 Task 条件与方法比较的配对条件不同。CLI 的内置 profile 和继承契约见 [S_11](../specs/corsi/S_11_recipe-assembly.md) 和 [S_12](../specs/corsi/S_12_unified-cli.md)。

Lab 读取官方 Harness 案例及用户工作目录，生成、导入和接入的配置保存于用户工作目录。命令启动隔离任务时复用框架镜像和 Compose Broker。Lab 用独立 Compose 项目保留该平台的 Broker 状态和认证卷。相同内容可复用同名配置。需要换内容时可使用新名称。已准备运行从冻结 YAML 读取启动所需信息。

## 验证证据

| 入口 | 观察结果 |
| --- | --- |
| 迁移前后对比 | 46 份原配置展开后的有效内容一致。SearchQA 基线和演进的正式题集成员逐题一致。论文与 CANNBench 的规范化配方、Scope、预算、评分方式及种子目录摘要一致。 |
| 源码快照与仓外安装 | 从无用户数据的源码快照构建 sdist，再从 sdist 构建 wheel。核对 39 项显式打包输入及其文件内容，保留 MiniAgent、SearchQA 评分器和 AlgoTune 的许可材料。仓外 wheel 加载内置 SearchQA 并准备固定题集，加载外部继承 YAML 和论文 Recipe。 |
| Docker Compose | 默认 SearchQA 基线使用固定题集和本地模型替身完成 32 道 Test 题，生成报告。 |
| Lab 前端 | Chrome 加载发布版页面和宿主桥接脚本。测试宿主转发到真实 Lab API。页面用官方模板生成配置，拒绝同名不同内容，随后启动 Docker 及 Broker。归档中的配置摘要与生成文件一致。 |
| 运行恢复 | 迁移前用旧实现和本地模型替身完成一份运行。移走原始 YAML 后，用新实现读取报告并恢复。固定输入及 Archive 字节一致，新增模型请求为零。 |
| Artifact 示例 | AlgoTune 通过本地 CPU 流程测试。仓外安装的 wheel 执行 CANNBench stub 并生成报告。论文用移动后的 Dockerfile 构建 TeX 镜像，验证初始与修复后的稿件可编译。 |

定向回归为 350 项通过、7 项按环境跳过、4 项子用例通过。ACE 基线失败已单独复现，末轮将这 1 项排除。发布版前端的 3 项测试通过。全量测试未完成。

数据集接入的暂存与落盘路径有自动化覆盖。原生数据集适配 Agent 任务未运行。CANNBench 官方评分使用调用者已有的候选工程和验证机。本次使用 stub 评分。论文验证使用编译与测试裁判。ACE 集成测试在迁移前后的同一位置报 `ACE original task input changed`，位置为第二次反思评分。


## WorkSwarm 源码宿主与双入口验收

使用 JiuwenClaw `upstream/develop` 的 `b22cd88ac21aea632929379700a358518f635296` 构建 Web 前端，在独立命名实例的 `domain/application_plugins/` 安装本次插件。测试通过真实 WorkSwarm 侧栏、iframe、Gateway 和 Lab API 进入运行。论文入口由宿主 CLI 初始化和运行官方 Recipe，允许修改模型和规模，保持 Target、Benchmark 和算子绑定固定。TeX 仍在原 Docker 编译环境执行。

| 实验 | CLI 与 WorkSwarm 共同结果 |
| --- | --- |
| SearchQA Harness | 固定 SkillOpt 题池，两道 Train、一道 Validation、一道 Test。各完成一次演进，候选获接纳。展开配置、任务清单、初始快照和最终 Test 评分一致。 |
| 论文修订 | 使用相同的 case-0、Scope、算子、裁判和一次演进尝试。真实 TeX 编译完成，候选在 Gate 被拒绝。初始快照和最终 Test 评分一致。 |
| 自定义 Filter | 从开发指南复制实现和 YAML，构建镜像后通过 CLI 预检，运行归档包含自定义 Filter 的决策。 |

模型请求使用本地 OpenAI 兼容替身。纸稿编译与 SearchQA 数据准备使用正式实现和固定输入。验收覆盖真实 WorkSwarm Web 宿主。本次另有 Python 定向回归 29 项和前端 3 项通过。CANNBench 官方 NPU 验证机评分保留为缺口。
