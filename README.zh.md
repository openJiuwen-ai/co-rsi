# CO-RSI

[中文](README.zh.md) | [English](README.md) · [openJiuwen 官网](https://www.openjiuwen.com/)

CO-RSI 是面向 AI Agent 的评测与演进编排框架，通过基线评测、候选改进和复评，帮助开发者比较 Agent 的运行方式与产物质量，并追溯评分和模型用量。

本产品仅作为流程编排工具，不包含 AI 模型能力；用户在连接AI模型用于特定业务场景时，需自行承担欧盟 AI 法案等相关合规义务

## 核心特性

- 在相同任务上比较提示词、工具、运行配置等 Harness 资源，或比较论文与算子工程等产物的不同版本。
- 用 Recipe 组合评测器、演进步骤与准入策略，明确候选可以修改哪些资源。
- 按运行归档候选快照、评分和模型用量，中断后可恢复受管步骤。

![演进框架总体架构](docs/zh/images/architecture/architecture-overview.svg)

## 相关文档

[文档导航](docs/README.md) · [安装说明](docs/zh/how-to/install.md) · [架构与运行链路](docs/zh/explanation/architecture.md) · [命令行用法](docs/zh/tutorial/01-first-evolution.md)

[SearchQA](examples/searchqa_harness/README.md) · [Hello World](examples/hello_world/README.md) · [论文改进](examples/paper_refinement/README.md) · [Ascend C 算子](examples/cannbench_operator/README.md)

[WorkSwarm](docs/zh/how-to/run-in-workswarm.md) · [开发指南](docs/zh/reference/README.md) · [研究对照与迁移](experiments/README.md) · [版本发布](https://gitcode.com/Agent_RSI/CO-RSI/releases)

## 环境要求

Windows、macOS 和 Linux 均推荐从源码安装，使用 Git、uv 和 Python 3.11–3.13。Windows 用户使用 PowerShell。带沙箱的案例需要 Docker；使用 wheel 时还需与版本和平台匹配的运行镜像。

## 安装指南

首次从源码安装时执行以下命令。已有 `develop` 检出的读者可从 `uv sync` 开始。

```sh
git clone --branch develop https://gitcode.com/Agent_RSI/CO-RSI.git co-rsi
cd co-rsi
uv sync --locked
uv run corsi --help
```

只需要 CLI 时，可在独立 Python 环境中通过 pip 安装发行 wheel。[获取和安装 wheel](docs/zh/how-to/install.md#使用-pip-安装)

## 快速开始

检查内置 MiniAgent 的本地资源，输出中的 `ready: true` 表示就绪：

```sh
uv run corsi agent check --backend miniagent --format json
```

安装开发环境并预览实验配置：

```sh
uv sync --locked
uv run corsi agent plan --config builtin:searchqa/searchqa.yaml
```

在当前目录的 `.env` 中填写 OPENAI_BASE_URL、OPENAI_API_KEY 和 MODEL_NAME，启动 Docker 后运行：

```sh
uv run corsi evaluate --config builtin:searchqa/searchqa.yaml --output ./runs/searchqa-baseline
```

打开 `runs/searchqa-baseline/README.md` 查看 Test 完成题数和评分。wheel 用户可直接运行 `corsi evaluate`。

[继续完成候选演进和最终比较](docs/zh/tutorial/01-first-evolution.md)。

## 许可证

CO-RSI 自有代码采用 [Apache License 2.0](LICENSE)。随仓分发的第三方材料及其许可见[第三方声明](Third_Party_Open_Source_Software_Notice.txt)。
