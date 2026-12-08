# CO-RSI 开发

按[组件接入指南](docs/zh/how-to/develop-corsi.md)定位实现，从[模块地图](.agents/agent-docs/README.md)查找行为契约。职责、行为和兼容方式明确时直接开发；存在需要维护者决定的取舍时先讨论。

具体 Benchmark、Target 和 Worker 实现分别由 `adapters/benchmarks/`、`adapters/targets/` 和 `adapters/workers/` 维护。共享的绑定、派发和工作区交接由 `src/corsi/adapters/` 维护。

检视保持只读。修改后沿真实消费者选择[验证用例](tests/README.md)，交付时说明行为变化、验证结果及对旧配置和已有运行的影响。

开发文档的章节引用可用 `uv run --no-sync python scripts/agent_lint/check.py` 核对。

独立 RSI Lab 页面、共享产品 API、Agent 服务与用户运行工作区由 `apps/rsi_lab/` 维护；WorkSwarm 宿主接入和插件发布包组装由 `plugins/rsi-lab/` 维护。
