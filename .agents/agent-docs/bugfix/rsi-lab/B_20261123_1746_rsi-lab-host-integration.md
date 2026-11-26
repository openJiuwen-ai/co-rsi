---
id: B_20261123_1746_rsi-lab-host-integration
title: RSI Lab 安装配置与模块生命周期边界修复
type: B
author: guoyork
author_email: yongkang_guo@pku.edu.cn
modules:
- plugins/rsi-lab
files:
  - plugins/rsi-lab/deploy.py
  - plugins/rsi-lab/extension.py
  - plugins/rsi-lab/tools/rsi_lab_api.py
  - plugins/rsi-lab/tools/rsi_lab_run_tool.py
  - plugins/rsi-lab/tools/rsi_lab_monitor_tool.py
  - plugins/rsi-lab/tools/rsi_lab_catalog_tool.py
  - tests/plugins/rsi_lab/test_plugin_integration.py
designs: []
design_note: 恢复已有 Jiuwen 应用插件安装与生命周期语义，不新增公开能力。原生任务服务替换另待设计确认。
updated: 2026-11-23
---

# RSI Lab 安装配置与模块生命周期边界修复

## 问题、依据与修复

对照本机 WorkSwarm 0.2.9.beta3 的 ApplicationPluginExtension、ApplicationPluginServices、ExtensionRegistry、ExtensionManager 源码核对。插件使用公开 SDK 注册应用和 RPC，在此故障候选中，原生项目和会话经公开 Gateway 请求创建；未发现生产代码修改 Jiuwen 宿主源码、全局环境或会话数据库。读取本插件内部状态及管理本插件的 Docker 执行属于自身职责。

安装时默认目录多出 domain 层，宿主在 application_plugins 下找不到插件。升级又把发行版空配置复制到实例目录，覆盖连接设置。修复后默认安装路径与宿主一致，升级保留 `config.yaml` 并备份原包，同版本重装返回 `unchanged`。

extension 的 API 缓存改为实例所有，shutdown 释放引用。核心与辅助模块按安装路径及源文件内容区分，页面与三项对话工具在同安装内共享核心，独立安装互不覆盖；只发布完全初始化后的模块，避免并发读到部分导入状态。没有修改 sys.path 或替换第三方模块。缓存隔离不等于支持在线升级，已运行后端仍需按宿主生命周期重载。

## 测试精简

保留用户操作、正式记录展示、执行身份和数据保护、方案确认、宿主集成与可选 Docker 验收。删除重复的 4 万行归档压力、事件尾部组合、专用 Codex Scope、旧 Runner 参数分支、导入格式排列和冻结迁移前端重复案例。具体范围及运行命令见 tests/plugins/rsi_lab/README.md。

精简后的完整 Linux 插件回归为 40 passed、2 skipped（源码只读、断网、无 Docker socket；Pytest 离线安装）。随后模块隔离改动由定向测试复验：9 passed、1 skipped。Node CLI 与前端为 10 passed。所有 skip 为显式可选 Docker 场景；真实接管此前已在 Windows Docker 29.8.2 验证，细节见 B_20261123_1707_rsi-lab-external-run-control。

## 后续设计与修复

用户明确同意 SDK 尝试并要求桌面可见，方案为 D-20261123-1840-rsi-lab-native-sessions。项目与持久会话已改由注入 SDK 创建；公开 Gateway 继续负责原生聊天、审批、取消与续接。GEPA 的 prepare 后补写已删除。实际实施和可见性证据见 [原生会话实施](../../features/F_20261123_1850_rsi-lab-native-sessions.md#验证)，创建和方案确认的当前行为见 [S_03](../../specs/rsi-lab/S_03_experiment-assistant.md#原生会话与方案确认)。

最终完整插件回归为 44 passed、2 skipped；GEPA 正式编译现有测试 2 passed；前端与 CLI 10 passed。真实 SDK 任务已创建，原生项目及会话列表均可读取，方案最终为 review，未启动实验。本机安装已更新并正常重启宿主加载，旧配置保留。界面视觉与人工审批实测不冒充已验证。

## 交接

提交范围限定插件、核心测试及关联 D/F/B/S，不夹带 werewolf 场景、日志、凭据或其他并行开发。具体检视与提交 SHA 以最终交付为准。
