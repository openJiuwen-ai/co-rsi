# 测试组织与运行

模块测试跟随源码职责，跨模块测试跟随最终验证的运行场景。目录用来找维护对象，文件名用来找具体行为。

## 按职责找测试

| 维护对象 | 测试入口 |
| --- | --- |
| 公共接口和输出校验 | [contracts/](contracts) |
| Recipe、注册、候选与执行器 | [kernel/](kernel) |
| 编排运行时的调用、状态与证据 | [orchestration/](orchestration) |
| 快照、Scope、计量、归档、日志与沙箱 | [substrate/](substrate) |
| 历史配置、记录格式和旧运行恢复 | [compatibility/](compatibility) 和 [migration/](migration) |
| 数据准备与评分 | [adapters/benchmarks/](adapters/benchmarks)，例如 [Paper Judge](adapters/benchmarks/paper/judge) |
| 候选执行 | [adapters/targets/](adapters/targets) |
| Worker 派发、回收与工作区写回 | [adapters/workers/](adapters/workers)，例如 [连续会话回执](adapters/workers/continuous_session/test_continuous_session_manager.py) |
| Broker、进程监督和共享选项 | [adapters/broker/](adapters/broker)、[adapters/process/](adapters/process) 和 [adapters/shared/](adapters/shared) |
| Harness 的种子、runner、profile 和资源 | [agents/](agents)，按后端查找 |
| 算子与编排器策略 | [library/operators/](library/operators) 按阶段查找，[library/orchestrators/](library/orchestrators) 按策略查找 |
| 运行准备、预检与归档读取 | [run/](run)、[doctor/](doctor) 和 [reports/](reports) |
| 官方配方、研究对照与 RSI Lab | [examples/](examples)、[experiments/](experiments) 和 [plugins/rsi_lab/](plugins/rsi_lab) |

例如，回执身份不一致时拒收属于 Worker。按诊断构造修改指令属于 Optimize。进程中断后是否复用已提交的模型结果和费用属于恢复场景。同一套输入可以支撑这三个断言。

## 按运行场景找集成测试

| 验证场景 | 测试入口 |
| --- | --- |
| 算法闭环、候选提交、准入和预算终止 | [integration/pipelines/](integration/pipelines) |
| 中断、续跑、结果复用和计量恢复 | [integration/recovery/](integration/recovery)，例如 [内核提交窗口](integration/recovery/test_kernel_runtime.py) |
| 运行中的受管执行、并发和日志传播 | [integration/runtime/](integration/runtime) |
| Recipe、注册组件及声明的资源 | [integration/assembly/](integration/assembly) |
| 命令入口与产物 | [integration/cli/](integration/cli) |
| 独立安装后的加载、执行与恢复 | [integration/packaging/](integration/packaging) |
| 试验配置到基线、演进或冻结评估 | [integration/experiments/](integration/experiments) |
| Harness 从公开入口运行 | [integration/harness/](integration/harness) |
| 容器、代理和 Broker 的交互 | [integration/sandbox/](integration/sandbox) |
| 由插件配置发起运行和导出 | [integration/rsi_lab/](integration/rsi_lab) |

### Paper 验证入口

材料解析与评分在 [Benchmark](adapters/benchmarks/paper)，快照交付在 [Target](adapters/targets/paper)。过滤、诊断、修改与准入在各自的 [算子阶段](library/operators)。完整配方和成对评估调用由 [Paper Recipe](integration/pipelines/test_paper_recipe.py) 与 [pairwise 流程](integration/pipelines/test_pairwise_hook.py) 验证。

## 共享组件和 fixture

测试文件保存场景、行为与断言。普通共享工厂及子进程加载的组件放入 [support/](support)，材料放入 [fixtures/](fixtures)。给受管组件使用完整模块名，例如 `tests.support.kernel_runtime`。需要定位仓库资源时使用 `tests.support.paths.PROJECT`。

单文件 fixture 留在文件中，同目录共享的 pytest fixture 放入该目录的 `conftest.py`。显式请求根 `conftest.py` 中的公共 fixture。保持自动 fixture 的作用范围，例如计量测试自己的工作目录和价格配置。

历史迁移样本固定了部分支持模块的源码摘要。新增场景组件放入独立模块。已有组件需要改变时按迁移契约处理。

## 运行与验证范围

在仓库根目录使用既有框架环境。若独立框架环境尚未创建，可先运行 `UV_PROJECT_ENVIRONMENT=.venvs/framework uv sync --locked`。真实进程与恢复用例需要 POSIX、回环网络和 `ps` 查询；模型使用确定性的本地替身。原生后端和容器的可选环境见[支持清单](../docs/zh/reference/supported-components.md)。

```bash
export PYTHONPATH="$PWD/src:$PWD"
python -m pytest -q -m unit
python -m pytest -q tests/adapters/workers/continuous_session/
python -m pytest -q tests/adapters/benchmarks/paper/
python -m pytest -q tests/integration/recovery/
python -m pytest -q
node --test tests/plugins/rsi_lab/rsi_lab_frontend.cjs
```

`unit` 由测试显式声明。迁移测试位置时保留 marker、参数 ID、fixture 作用域和原有故障注入。交付回归还要执行受影响的装配、恢复和可选环境检查，并更新现行 Spec、命令和链接。历史记录保留当时的路径与结果。

`configuration_checks` 用于配置语义，执行组件检查并略过重复主机自检。`local_component_checks` 保留主机自检，将组件检查放入当前进程。`direct_evaluation` 使用真实 Evaluator 的直接调用路径，保留评分、HTTP、计量与持久化。进程死亡、取消和 supervisor 错误传输由真实受管执行用例验证。

按[安装指南](../docs/zh/how-to/install.md#使用-pip-安装)在仓外安装 wheel，再从源码根目录验证已安装的 CLI、资源加载、运行和恢复。

```bash
CORSI_INSTALLED_PYTHON=/absolute/path/to/installed/bin/python \
  python -m pytest -q tests/integration/packaging/test_agent_package.py
```
