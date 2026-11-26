---
id: B_20261123_1707_rsi-lab-external-run-control
title: 外部容器漏发现与执行状态身份不一致
type: B
author: guoyork
author_email: yongkang_guo@pku.edu.cn
modules:
- plugins/rsi-lab
files:
  - plugins/rsi-lab/tools/rsi_lab_core.py
  - plugins/rsi-lab/tools/rsi_lab_api.py
  - plugins/rsi-lab/tools/rsi_lab_run_tool.py
  - plugins/rsi-lab/tools/rsi_lab_cli.cjs
  - tests/plugins/rsi_lab/test_external_run_control.py
  - tests/plugins/rsi_lab/rsi_lab_cli.cjs
designs: [D-20261123-1644-rsi-lab-external-run-control]
updated: 2026-11-23
---

# 外部容器漏发现与执行状态身份不一致

## 现象与根因

用户在插件外启动容器后，必须手工写 jobs 才能显示和控制实验。漏登记、非 corsi 前缀或非 /work 挂载会漏发现；单数 container 记录被停止入口识别，却被状态入口遗漏，可能显示 unknown。外部脚本写插件内部文件也绕过进程内锁，存在覆盖其他更新和版本耦合。

基线 6a7e907d 的 _execution_names 不识别单数 container，批量观测又仅保存 inspect Name，不能匹配完整 ID；discover_runs 在没有 local_runs 时提前返回。上述链路均与当前源码核对。

## 修复决策与契约

按用户确认的 [外部运行控制设计](../../designs/archive/D-20261123-1644-rsi-lab-external-run-control/design.md) 实现。脚本通过已有 Gateway 请求统一启动；已运行容器通过显式 adopt 核验并登记完整 ID，不依赖内部文件格式。查询与控制共用身份规则。单个 Gateway 维护状态文件；同一容器仅归一个运行，删除接管记录保留外部数据。

身份校验失败时没有新登记。接管提交重读最新作业，保留其他更新。已登记后即使镜像发布失败，仍可按原 ID 查询执行并重试同步。当前契约见 [S_04](../../specs/rsi-lab/S_04_run-control.md)，实施取舍见 [外部控制实施](../../features/F_20261123_1707_rsi-lab-external-run-control.md)。

## 回归证据

候选为本次相对 6a7e907d 的插件、测试和使用说明；2026-11-23 本机 Windows、Python 3.13、Node 24.19、Docker 29.8.2。

- 新增 Python API 回归覆盖接管→列表→详情、冷核心重载、幂等、冲突、非法路径、非 CO-RSI 目录、准备身份、并发更新、原 ID 与同名替换、同步失败、daemon 失败、停止及删除数据边界。
- 真实 Docker 使用已有 python:3.12-slim，临时容器断网；名称非 corsi 前缀，卷挂载 /storage，运行目录含空格、单引号和分号。经 API 接管、列表、详情、停止和删除，独立 Docker inspect 确认退出，volume inspect 确认外部卷保留。只清理本次唯一命名的测试容器和卷，不读取真实凭据或调用模型。首次执行 17 passed，随后补充提交失败与恢复回归。
- Node 真实 CLI 子进程对接独立假 WebSocket Gateway，检查预演/确认、公开路由、接管字段、业务失败、断连、超时及非零退出。与已有前端回归合计 13 passed。
- 本机完整旧回归先遇到沙箱 os.link 权限限制；提权后 18 passed，数据集深层复制触发 Windows 路径长度限制。该失败发生在原数据集代码及测试路径，不在本次变更路径。转入断网 Linux 镜像复验，最终插件回归为 44 passed、2 skipped；前端和 CLI 为 10 passed。

本机已完成记录目录与插件配置迁移，14 条作业路径备份后更新；活动容器的原绑定目录保留且复制记录到新位置，未中断实验。真实 Gateway 的列表读取到 42 条记录，历史 GEPA 详情为 completed。RPC 帧由独立假 Gateway 验证，容器控制由真实 Docker 验证；界面视觉与全部交互不冒充已验收。后续身份解析、Gateway 协议或控制调用变化需要重跑对应场景。

## 防错规则与遗留

公开脚本只调用公开请求；作业持久化由长期存活的唯一管理实例负责；显示执行状态与执行控制必须使用相同身份。该约束已进入所属 S_04 和插件使用说明，不扩展为全仓规则。

多 Gateway 共享目录和任意外部启动命令恢复未纳入支持范围。SDK 及宿主边界后续修复见 F_20261123_1850_rsi-lab-native-sessions；原生任务资源可列出与人工界面验收分别记录。
