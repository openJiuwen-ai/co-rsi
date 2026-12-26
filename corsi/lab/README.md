# RSI Lab 网页端

RSI Lab 是 CO-RSI 的独立网页界面，用于通过 Agent 首页规划实验、选择模板、配置和启动实验、查看归档、比较结果及恢复运行。默认在本机回环地址使用，并与 WorkSwarm 插件共用同一套前端基线与 `/api/experiment-assistant` 业务契约。

## 交互助手（统一 `/api/experiment-assistant` + ACP 规划驱动）

- 独立版与 WorkSwarm 插件共用 `corsi/lab/static/` 前端（`agent-view.{js,css}` + `agent.js` + `assistant-store.js`）与 `corsi/lab/tools/rsi_lab_experiment_assistant.py` 领域编排层（零 `import corsi`）。
- 独立版通过单进程 `AcpPlannerDriver`（复用 `InteractiveHost` + 只读 `planner_mcp.py`，零 `openjiuwen` 依赖，无需端口 8081 守护进程）提供 `/api/experiment-assistant` 与 SSE `/api/experiment-assistant/stream`。
- WorkSwarm 插件在 Gateway 侧复用宿主原生 `NativeSessions` 与 `rsi_lab_native.cjs` 对接同一 `/api/experiment-assistant` 契约，不嵌套启动 LiteAgent ACP。
- 新建页（`#/new`）右下角悬浮小蜜蜂入口仅在 WorkSwarm 插件显示，在独立版 `#/new` 隐藏；小蜜蜂与 `#/agent` 首页共享 `assistant-store.js` 会话状态。

## 快速启动

```sh
python -m corsi.lab.server --root /absolute/path/to/co-rsi --port 8080
```

| 参数 | 默认值 | 用途 |
| --- | --- | --- |
| `--root` | 当前目录 | CO-RSI 工作区及其 `local_runs/` |
| `--port` | `8080` | 浏览器访问端口 |
| `--no-agent` | 否 | 显式禁用实验助手（空路由默认进 `#/runs`） |
| `--agent-command` | 空 | 为 `codex` 规划后端指定外部 ACP 命令覆盖 |

## 源码职责

| 路径 | 职责 |
| --- | --- |
| `static/` | 唯一页面、样式、共享 `assistant-store.js`、`agent-view.{js,css}` 与插件小蜜蜂入口 |
| `tools/` | 独立版与 WorkSwarm 插件共用的 API、实验助手编排、实验管理与归档读取 |
| `acp_planner.py` | 复用 `InteractiveHost` 的单进程 ACP 规划驱动与 SSE 事件映射 |
| `planner_mcp.py` | 仅暴露 4 个只读规划工具的受限 FastMCP stdio 服务 |
| `server.py`、`http.py` | 本地 HTTP、SSE 与静态资源入口 |
| `harnesses.py` | Harness 注册与本地 ACP 命令检测 |
