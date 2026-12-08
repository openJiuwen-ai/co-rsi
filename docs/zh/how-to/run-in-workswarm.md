# 在 WorkSwarm 中使用 RSI Lab

WorkSwarm 是可选宿主入口。首次使用推荐按[首页快速上手](../../../README.zh.md#快速上手)直接启动独立网页版；本页保留插件的安装和连接步骤。

## 安装插件

从 CO-RSI 仓库根目录执行：

```sh
uv run python plugins/rsi-lab/deploy.py
```

部署脚本从共享页面和业务源码组装插件，默认安装到 `~/.jiuwenswarm/application_plugins/rsi-lab`。已有安装加 `--upgrade`；命名实例用 `--destination` 指向该实例实际的插件目录。不要直接复制插件源码目录作为发布包。完整参数见[插件说明](../../../plugins/rsi-lab/README.md#安装和连接)。

## 打开 CO-RSI 并确认连接

启动或重启 WorkSwarm，从侧栏进入 **CO-RSI**。输入平台根目录的绝对路径并点击「连接」；也可以预先设置插件 `config.yaml` 中的 `platform_root`。宿主就绪表示页面已连接 Gateway。

同一个工作区由一个服务管理。若独立网页版正在使用这个目录，先停止独立 Web 服务，再连接插件；从旧插件切换到独立版时也需先停止旧 Gateway。

## 使用共享实验页面

模板、模型配置、实验启动、结果对比和恢复操作见[网页操作指南](run-in-browser.md#选择-searchqa-模板)。两种入口使用同一页面和业务 API。运行实验仍需 Docker 和所选案例的环境。

插件中的实验助手与数据集接入使用 WorkSwarm 原生项目和持久会话，可从宿主任务列表查看；独立网页版使用本机 Agent 服务，两种会话不互相转换。
