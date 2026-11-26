---
id: F_20261119_1153_jiuwenswarm-runtime-layout
title: JiuwenSwarm 运行文件归入后端包
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules:
- src/corsi/agents/jiuwenswarm
- src/corsi/adapters
files:
- src/corsi/agents/jiuwenswarm/runner.py
- src/corsi/agents/jiuwenswarm/container_entry.py
- src/corsi/agents/jiuwenswarm/runtime
- src/corsi/adapters/workers/continuous_session/drivers/jiuwenswarm.py
- src/corsi/adapters/targets/harness/broker.py
designs: []
design_note: 按任务对话中确认的后端布局和五步验收方案执行。
---

# JiuwenSwarm 运行文件归入后端包

JiuwenSwarm 的候选准备、执行入口和运行文件集中在 `corsi/agents/jiuwenswarm/`。本次承接[统一 AgentTarget 的实施记录](F_20261119_0936_harness-agent-target.md)，当前 profile 身份规则由 [S_15](../specs/corsi/S_15_agent-components.md) 维护。

## 运行契约盘点与决策

迁移前，连续会话通过旧适配模块的 `__file__` 推导入口。兼容模块返回的是 runner，实际启动文件仍在 `targets/`。在基线调用连续会话驱动的入口定位并尝试打开该文件，得到 `FileNotFoundError`。普通任务使用了另一条显式路径，因此两条启动路径可以独立出错。

| 原文件（位于 `adapters/targets/`） | 原消费方及迁移后的职责 |
|---|---|
| `_jiuwenswarm_entry.py` | runner 以 `python -B <entry> --run-json -` 启动。连续会话另用 `--query-json -` 查询历史，原先按兼容模块推导文件路径。两者现共享后端提供的 `runtime/entry.py`。 |
| `_jiuwenswarm_output.py` | 独立进程载入输出投影。迁至 `runtime/output.py` 并参与连续会话实现身份。 |
| `_jiuwenswarm_profile.py` | runner 部署 Rail，生成的 Rail 按模块名导入。生成代码从 `_jiuwenswarm_profile` 改为导入 `runtime.profile`，与独立进程使用同一包。 |
| `_jiuwenswarm_prompt_guard.py` | 进程入口安装 SDK 守卫，Rail 消费其 attestation。部署时冻结该文件的 SHA。 |
| `_jiuwenswarm_skill_tools.py` | Skill profile 生成资源清单，守卫校验真实工具读取。文件仅加入 Skill profile 的清单。 |
| `_jiuwenswarm_container.py` | Broker 经镜像中的 Python 执行引导代码，导入 `corsi.agents.jiuwenswarm.container_entry:main`。入口校验同版本身份并转发给 runner。 |

启动路径和文件列表由后端提供。独立解释器只加载随进程运行的包，可继续使用锁定的上游环境。Runner、部署清单和守卫共享 profile 文件成员定义，避免控制端与执行端各维护一套文件名。兼容适配模块继续映射到原 runner 对象。带迁移前 profile 身份的运行需使用原版本执行，新控制端和 Task 镜像需成对更新。

## 验证

- 仓库 Python 环境中，定向用例通过 360 项及 19 个子测试，跳过 60 项。公共 Target 用例覆盖 A/B 快照和显式零 Skill，连续会话离线用例检查实际命令引用的入口文件，profile 用例独立对照两个部署清单的 SHA。
- 使用仓库 Dockerfile 构建 `linux/amd64` 的 `corsi-jiuwenswarm:runtime-worktree`。镜像安装当前 worktree 的 wheel，并按原有要求锁定 JiuwenSwarm 及其依赖。原生测试和 Broker 以该镜像运行，均使用本地 HTTP 模型服务。
- `test_prompt_loading_and_session_isolation` 通过公共 AgentTarget 运行 A、B 快照。本地服务分别收到各自的提示词，返回结果保留快照及任务编号，两次进程的会话与关闭记录也分别核对。
- `test_continuous_session_starts_runtime_and_resumes_history` 通过真实进程执行两轮并查询历史，保持同一原生会话 ID。Broker 的 6 个用例覆盖新容器入口，以及 Skill 正文读取、错误和取消时的资源回收。
- 原 Experiment 集成用例在相同 Linux 环境的基线也因断言 `agent.yaml` 不存在而失败。本次将该断言改为检查文件中的显式零 Skill、零工具。
- Linux 定向验收合计覆盖 25 个原生集成用例。首轮通过其中 16 项，修正测试接线与基线已有断言后，9 项复验均通过。故障注入的 7 个用例独立核对本地模型服务收到零请求。公共 Experiment 恢复沿用原评估记录，模型请求总数没有增加。
