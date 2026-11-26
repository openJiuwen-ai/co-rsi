---
id: F_20261123_1707_rsi-lab-external-run-control
title: RSI Lab 统一脚本启动与容器接管
type: F
author: guoyork
author_email: yongkang_guo@pku.edu.cn
modules:
- plugins/rsi-lab
files:
  - plugins/rsi-lab/tools/rsi_lab_cli.cjs
  - plugins/rsi-lab/tools/rsi_lab_api.py
  - plugins/rsi-lab/tools/rsi_lab_core.py
  - plugins/rsi-lab/tools/rsi_lab_run_tool.py
  - tests/plugins/rsi_lab/test_external_run_control.py
  - tests/plugins/rsi_lab/rsi_lab_cli.cjs
designs: [D-20261123-1644-rsi-lab-external-run-control]
updated: 2026-11-23
---

# RSI Lab 统一脚本启动与容器接管

外部脚本通过 Gateway 启动作业。对已有容器，Lab 校验运行身份后按 Docker 返回的完整容器 ID 接管。

## 范围与决策

新增 Node CLI 通过现有本地 Gateway 请求 start/adopt/list/detail/stop，复用既有路由与后台流水线。选择在线 Gateway 作为唯一写入主体，避免短命脚本导入核心后丢失后台线程、外部进程竞争 jobs 文件。没有新增服务、数据库或监听端口。

adopt 只读核验正式目录，将名称解析为完整容器 ID 并登记到插件；同绑定幂等，已有运行名与容器冲突拒绝。登记时重读最新作业并原子提交，成功后发布镜像。发布失败时保留已提交的绑定，后续同步可继续。查询、停止、恢复和删除复用原 ID；接管运行删除保留外部卷与宿主源目录。单容器仅绑定一个运行，确保停止语义明确。

实现同时修复单数 container 查询遗漏、批量 inspect 仅识别名称以及无 local_runs 时提前返回三个问题。容器内复制路径使用 POSIX shell 引号，支持合法空格和标点。既有自动发现、归档与旧 jobs 兼容保留。

## 文档与偏差

当前契约见 [S_04 启动与接管](../specs/rsi-lab/S_04_run-control.md#1-启动接管与作业身份)，故障因果与测试结果见 [外部作业故障记录](../bugfix/rsi-lab/B_20261123_1707_rsi-lab-external-run-control.md#回归证据)。README 与插件操作 skill 已同步公开入口。

无方向级设计偏差。所有新接管均固定完整 ID；多个 Gateway 写同一目录仍不支持。通用外部命令不能凭接管信息生成恢复入口。

## 验证与交接

真实 Docker 验证经 API 完成接管、列表、详情、停止和删除，独立 Docker 查询确认容器退出、外部卷保留。CLI 使用假 Gateway 捕获公开请求，核对超时及断连时不会重发变更。候选、环境和结果详见 [关联 B](../bugfix/rsi-lab/B_20261123_1707_rsi-lab-external-run-control.md#回归证据)。

外部控制以 `6a7e907d` 为开发与检视基线，随 `6c0cd093` 交付。 [外部运行控制设计](../designs/archive/D-20261123-1644-rsi-lab-external-run-control/design.md)
