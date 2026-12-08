# RSI Lab 网页端

RSI Lab 是 CO-RSI 的独立网页界面，用于选择模板、配置和启动实验、查看归档、比较结果及恢复运行。默认在本机使用。实验操作见[网页端指南](../../docs/zh/how-to/run-in-browser.md)，安装环境见[仓库首页](../../README.zh.md#安装)。

## 快速启动

完成源码安装后，从仓库根目录运行：

```sh
uv run corsi-lab --no-agent
```

在浏览器打开 <http://127.0.0.1:8080>。服务默认绑定当前项目目录，顶部显示「Lab 服务就绪」。手动表单和已有记录浏览可以使用 `--no-agent`；运行实验还需 Docker、模型设置和案例所需资源。

已激活 Python 环境时，可用 `python -m apps.rsi_lab.server --no-agent`。安装 wheel 后，可用 `corsi-lab --root /absolute/path/to/co-rsi --no-agent` 连接一份 CO-RSI 平台 checkout。

## 选择工作区和端口

```sh
uv run corsi-lab --root /absolute/path/to/co-rsi --port 8080 --no-agent
```

Windows 使用对应的绝对路径，例如 `C:\projects\co-rsi`。服务绑定一个工作区；需要切换时，退出 Web 服务后用新的 `--root` 重新启动。

| 参数 | 默认值 | 用途 |
| --- | --- | --- |
| `--root` | 当前目录 | CO-RSI 平台 checkout 及其 `local_runs/` |
| `--port` | `8080` | 浏览器访问端口 |
| `--agent-port` | `8081` | 持久化 Agent 服务端口 |
| `--no-agent` | 不设置时启用 Agent 接入 | 只使用手动表单和记录浏览 |

服务只监听本地回环地址，面向单用户可信机器；这不是已配置多用户权限的公网部署入口。

## 启用独立实验助手

需要自然语言规划或 Agent 辅助接入数据集时，先准备本机 `codex` CLI 的认证和模型设置，再去掉 `--no-agent` 启动：

```sh
uv run corsi-lab
```

Web 服务默认启动或连接独立 Agent 服务。CLI 需支持 `exec --json` 和持久会话 `exec resume`。助手凭据来自 CLI 配置，网页中的「API 与模型」设置用于实验；Worker 和 Target 继续由配方选择。

也可单独启动 Agent：

```sh
uv run corsi-lab-agent --root /absolute/path/to/co-rsi --port 8081
```

Web 启动终端需要保持运行。按 `Ctrl+C` 退出 Web 服务后，Agent 服务继续运行，可在 Web 重启后重新连接。停止空闲 Agent：

```sh
uv run corsi-lab-agent --root /absolute/path/to/co-rsi --port 8081 --stop
```

有执行中任务时，先等待完成或取消。实验容器的状态由原实验控制接口管理。

## 继承插件记录

启动时把 `--root` 指向旧插件 `config.yaml` 中的 `platform_root`。记录位于该目录的 `local_runs/`，包括 `.rsi_lab/jobs.json`、容器归档镜像和缓存，不在插件安装目录内。沿用原目录即可读取，无需导入或转换。

切换前停止原 WorkSwarm Gateway 或禁用旧插件并重启 Gateway。旧版本尚未执行工作区进程锁，不能依靠新服务检测旧版本的并发访问。升级后的插件与独立版对同一工作区互斥，第二个进程返回 `WORKSPACE_BUSY`。容器中原实验可以继续运行；浏览器记录、Docker 实际状态和归档终态按原契约分别展示。

Docker 不可达时保留已有归档，执行状态可为 unknown；只有摘要镜像时不能承诺完整快照导出或恢复。原生 WorkSwarm 助手会话仍由 WorkSwarm 管理，独立助手新建自己的会话，不转换宿主聊天历史。

## 源码和发布

| 路径 | 职责 |
| --- | --- |
| `frontend/` | 两端唯一的页面、样式、字体及交互源码 |
| `tools/` | 两端共用的 API 路由、配置、实验管理及归档读取 |
| `server.py`、`http.py` | 本地 HTTP 与静态资源入口 |
| `agent_service.py`、`agent_client.py` | 持久任务、CLI 会话及共享流程适配 |
| `../../plugins/rsi-lab/` | 宿主入口、WebSocket 桥和原生 Agent 适配 |

插件源码中的同名 Python 文件是兼容入口，禁止在这些文件复制业务逻辑。运行原部署入口，会把共享页面及业务代码组装为可独立安装的完整插件包，并保留目标实例配置：

```powershell
python plugins/rsi-lab/deploy.py --destination local_runs/plugin-release/rsi-lab
```

该目录可作为插件发布产物交接；本命令不上传插件市场。升级已安装实例加 `--upgrade`，然后重启 Gateway。

## Agent 持久化与恢复

任务状态保存在 `local_runs/.rsi_lab/agent-service/tasks.sqlite3`，认证令牌保存在同目录 `token`。任务工作区保留日志和 `agent-session.json`；Codex 维护原生会话历史。相同任务目录、动作和请求内容复用同一任务，修订恢复同一 CLI 会话。

页面刷新或 Web 服务重启后，实验助手可重新附着原任务。Agent 服务异常退出后，未确认完成的请求标记 interrupted，不自动重放；应核对原执行进程后新建任务。数据集接入的复制、检查和启用流程仍由 Lab Web 进程执行，Web 进程中断后不自动恢复整条接入流水线，应核对暂存目录后新建接入任务。

## 验证

Windows 使用 UTF-8 测试环境，临时路径保持较短：

```powershell
$env:PYTHONPATH = 'src;.'
$env:PYTHONUTF8 = '1'
python -m pytest tests/plugins/rsi_lab/ --basetemp=local_runs/lab-tests
node --test tests/plugins/rsi_lab/rsi_lab_frontend.cjs
```

独立服务测试启动真实本机 HTTP 和确定性替身进程，不调用模型。
