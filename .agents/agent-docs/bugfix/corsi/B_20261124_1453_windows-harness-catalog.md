---
id: B_20261124_1453_windows-harness-catalog
title: Windows Harness 场景及方法目录被 POSIX 提前导入阻断
type: B
author: guoyork
author_email: yongkang_guo@pku.edu.cn
created: '2026-11-24'
updated: '2026-11-24'
modules: [corsi, rsi-lab]
files:
- src/corsi/kernel/execution/supervisor.py
- src/corsi/kernel/execution/process_scope.py
- src/corsi/migration/__init__.py
- tests/plugins/rsi_lab/test_catalog_portability.py
designs: []
design_note: 配置查询导入边界修复，不改变执行协议或方法契约。
---

Windows 插件目录查询加载编排入口时，经 kernel.recipe/supervisor 导入 fcntl 失败；方法范围查询又经 migration.recipe 包入口提前导入 legacy 的 fcntl。前端过滤带 error 的模板，导致 Harness 场景为空，方法目录即使存在也无可选基底。不是缺少 pip 包，也不是任务或方法被删除。

修复将 supervisor/process_scope 的 fcntl 导入延后至实际锁操作，将 migration 包的 migrate_run 导出延迟到实际访问。POSIX 执行仍使用相同 flock，未增加 Windows 执行支持或改动运行链路。

验证：新增子进程行为测试显式禁止 fcntl 导入，仍可加载正式 Harness 配置、编排元数据并查询 GEPA/OPRO/ACE/AHE 可用性。相关 API/任务函数回归共 18 passed。真实 bootstrap 返回 45 个有效 Harness 模板、0 个 scope_error，六个方法（四种 Harness 方法及两种产物方法）。修复无需重装环境；页面重新加载目录后生效。未提交，保留其他工作区改动。

Linux 额外回归：未确认执行阻断与通信编码两个既有用例 2 passed。首轮用例本身完成，但 JUnit 写入只读挂载导致收尾失败；清空 pytest 默认输出参数后复测正常退出。
