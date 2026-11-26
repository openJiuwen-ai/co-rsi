---
id: F_20261123_1850_rsi-lab-native-sessions
title: RSI Lab 原生桌面会话接入与核心测试收敛
type: F
author: guoyork
author_email: yongkang_guo@pku.edu.cn
modules:
- plugins/rsi-lab
files:
  - plugins/rsi-lab/extension.py
  - plugins/rsi-lab/deploy.py
  - plugins/rsi-lab/tools/rsi_lab_native.py
  - plugins/rsi-lab/tools/rsi_lab_native.cjs
  - plugins/rsi-lab/tools/rsi_lab_api.py
  - plugins/rsi-lab/tools/rsi_lab_dataset.py
  - plugins/rsi-lab/tools/rsi_lab_experiment_assistant.py
  - plugins/rsi-lab/tools/rsi_lab_core.py
  - tests/plugins/rsi_lab/test_native_sessions.py
  - tests/plugins/rsi_lab/test_plugin_integration.py
designs: [D-20261123-1840-rsi-lab-native-sessions]
updated: 2026-11-23
---

# RSI Lab 原生桌面会话接入与核心测试收敛

## 实施与取舍

用户同意尝试 SDK 原生客户端并要求桌面可见。会话与方案确认见 [S_03](../specs/rsi-lab/S_03_experiment-assistant.md#原生会话与方案确认)，首页目录就绪见 [S_01](../specs/rsi-lab/S_01_artifact-recipes.md#首页连接与目录就绪)。宿主接口和回执生命周期依据 [原生会话设计](../designs/active/D-20261123-1840-rsi-lab-native-sessions/design.md#目标链路)。插件现接收 ApplicationPluginServices 注入的 Agent 客户端，通过原生 project.create/session.create 创建持久化资源，将原生 ID 作为本地回执保存。当前连接的用户身份随 SDK 请求传递。相同任务及修订复用原生项目/会话；原生创建失败不提交聊天。

保留公开 Gateway 聊天通道，以复用桌面审批、取消与续接；Node 适配器已移除项目和会话创建逻辑。没有用 SDK 请求流冒充桌面完整事件生命周期，没有复制宿主其他插件的私有任务服务。依赖通过调用参数传递给实验助手与数据集导入，未存进程全局 SDK 客户端，未修改 Jiuwen 源码或数据库。

删除 prepare 后的 _inject_gepa_population、默认值及调用分支。框架的正式 GEPA 装配继续由 native_methods.recipe_options 和注册算子承担。插件的已知算子组合校验与旧记录展示保留，不修改已准备 Recipe。

部署和缓存修复见 [宿主集成故障记录](../bugfix/rsi-lab/B_20261123_1746_rsi-lab-host-integration.md)。测试删去压力规模、重复尾部组合、旧 Runner 与特殊导入格式等低价值案例，保留核心入口、审批确认、执行身份、状态、数据保护和可选真实 Docker；保留范围见 tests/plugins/rsi_lab/README.md。

## 验证

- 最终精简 Python 插件回归：44 passed、2 skipped；在已有框架镜像内执行，断网、源码只读、无 Docker socket。skip 为两项显式可选真实 Docker 验收。
- 原生 SDK、失败保留回执和配方字节不变：本机定向 3 passed。
- 发布前端与外部 CLI 核心回归：10 passed；最终发布代码复验仍为 10 passed。
- 已部署到本机实际 application_plugins/rsi-lab，旧包自动备份，实例 config.yaml 保留；宿主按正常应用生命周期重启加载。
- 实际 SDK 客户端创建验证任务「CO-RSI 实验助手 · 4bb6db」：project_id 为 proj_85aa821a，session_id 为 web_1a20806eb83_b7f3f7f4ae0a。桌面使用的公开 project.list 与 session.list 均返回该项目和持久化会话，证明它不是插件私有后台任务。验证只请求生成方案，未确认或启动实验。
- 实际任务最终生成方案并处于 review，未创建实验运行。GEPA 正式编译的现有测试另有 2 passed。桌面视觉和人工审批交互尚未作为已验证结果；资源可列出不冒充所有交互均已端到端验收。

## 交接

代码、原生 API 与核心回归分别验证；真实审批卡片、用户手动续接尚需相应交互才能形成证据。用户明确要求的桌面可见性以原生列表及实际界面分别记录。提交推送包含本次插件相关代码、测试和 D/F/B/S，不包含 werewolf 场景、日志、凭据、迁移副本或其他本地开发。

## 启动性能补充

用户反馈停在“读取平台配置”。本机分项测量为模板解析 9.768 秒、Docker 环境探测 2.344 秒。新增 light bootstrap 只读取连接设置，完整模板和健康检查移到后台；概览与记录导航不等待模板，新建/导入页面等待完整目录。轻量请求本机源码测量为 0.0577 秒，不代表整个宿主启动或所有记录扫描耗时。初始连接无需等待目录的前端行为回归通过；最终前端及 CLI 为 11 passed。

### 后续并行读取优化

用户指出延迟加载仍未缩短记录与模板读取。目录的健康、模板、算子与配方读取改为有界线程并行；模板合成和范围查询批次各用四个线程并保持输入顺序；Docker 状态批次并行。运行镜像写入继续沿用互斥，不并发改写同一运行。新增一个行为测试用同步屏障验证目录读取和 Docker 批次确实重叠，非计时断言。Windows 实际工作区 42 条记录，overview 冷读取约 3.88s → 2.03s；47 模板完整目录约 15.51s → 11.54s，均为单次测量，有系统负载波动，模板解析仍是主要开销。

远程 develop 保护规则拒绝直接推送；已发布同一候选至 codex/rsi-lab-native-startup-fix，未绕过保护或强推。
