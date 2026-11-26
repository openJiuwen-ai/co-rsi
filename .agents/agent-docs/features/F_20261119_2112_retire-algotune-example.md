---
id: F_20261119_2112_retire-algotune-example
title: 退役 AlgoTune 案例与适配器
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules:
- examples
- src/corsi/adapters
- tests
files:
  - config/official_cases.json
  - examples/algotune_convolution
  - src/corsi/adapters/benchmarks/algotune.py
  - src/corsi/adapters/targets/numerical
  - src/corsi/adapters/shared/numerical.py
  - tests/fixtures/offline-recipe.yaml
  - pyproject.toml
  - containers/agents/Dockerfile
  - plugins/rsi-lab/docker/artifact-runtime.Dockerfile
designs: []
design_note: 用户在会话中确认了案例退出、SearchQA 文档主线、通用测试保留和发行验收范围。
---

# 退役 AlgoTune 案例与适配器

AlgoTune 二维卷积曾用于验证公共 Recipe。正式开发分支移除该案例、评分器、Target、数值辅助代码及专用依赖。首页和文档使用 SearchQA 说明准备、演进、恢复和结果读取。论文修订及 CANNBench 继续提供各自的任务入口。

## 实施

- 正式案例清单移除 AlgoTune 产物模板。同步删除 wheel 资源映射、Docker 构建引用、旧适配器导入映射和 `algotune` extra。
- SciPy 和 threadpoolctl 仅供退役接入使用，已从锁文件及 WorkSwarm 产物镜像安装步骤移除。共享模型环境解析和 CANNBench 仍调用 python-dotenv，项目现在直接声明该依赖。
- 通用装配、恢复和 WorkSwarm 产物测试使用 `tests/fixtures/offline-recipe.yaml`。论文产物测试直接读取论文配方。历史迁移样本保留固定名称和身份，归档仍可读取。退役适配器不再可用于执行旧配方。
- 当前使用契约见 [Recipe 装配](../specs/corsi/S_11_recipe-assembly.md)和 [统一 CLI](../specs/corsi/S_12_unified-cli.md)。

## 验证

- 本地回归首轮 182 通过、4 跳过。SearchQA 准备在补入本地占位模型变量后通过，SearchQA、报告读取、WorkSwarm 官方案例和历史归档的定向回归为 46 通过、1 跳过。另一项 WorkSwarm Harness 测试读取已不存在的 `scenarios/`，在 `7c7cd667` 基线上复现同样错误。
- 从 sdist 解包构建 wheel，并在仓外环境检查 MiniAgent 和展开两份 SearchQA 内置配置。检查发行物内容、案例清单与依赖元数据，未发现 AlgoTune 接入。
- Linux amd64 框架镜像构建通过，镜像内成功展开 SearchQA evolution。WorkSwarm 解析到两份 SearchQA 配置和论文产物模板。
- WorkSwarm 产物 Dockerfile 基于本地框架测试镜像构建成功。使用离线组件实际运行和导出通用产物及论文产物，集成文件 3 通过、1 跳过（Windows 专用用例）。CANNBench 定向配置回归 2 通过。
