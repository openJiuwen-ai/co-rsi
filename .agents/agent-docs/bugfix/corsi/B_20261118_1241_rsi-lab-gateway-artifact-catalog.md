---
id: B_20261118_1241_rsi-lab-gateway-artifact-catalog
title: 修复 WorkSwarm 产物场景选择与概览
type: B
author: guoyork
author_email: yongkang_guo@pku.edu.cn
modules:
- plugins/rsi-lab
files:
- plugins/rsi-lab/frontend/dist/app.js
- plugins/rsi-lab/frontend/dist/index.html
- plugins/rsi-lab/tools/rsi_lab_core.py
- tests/integration/rsi_lab/test_rsi_lab_artifact.py
designs: [D-20261118-1003-rsi-lab-paper-artifact]
---

# 修复 WorkSwarm 产物场景选择与概览

侧边栏的 Gateway 从 `application_plugins/rsi-lab` 载入扩展。原部署先更新了 `plugin_packages/local/rsi-lab`，侧边栏仍使用旧产物目录。概览也按 Harness 的 Benchmark 字段识别场景，并只检查一组既有评分字段，遗漏了 Recipe 声明的 `l1_composite`。

两处安装目录已同步并备份。修改后的插件按优化对象分组，从声明发现论文与卷积任务，并从运行的 `input/artifact.json` 与固化 Recipe 恢复历史场景名和主指标。初始化与执行采用同一个运行级容器主机名，AlgoTune 因此可以复核保存的运行环境。

已验证安装目录的两项产物模板和 YAML 预览、真实 L1 基线和完整实验的概览数据，以及卷积断网基线的正确性结果。活跃 Gateway 在安装前已载入旧模块。独立无界面 Edge 直连当前 Gateway 的实测显示，新页面资源已生效，目录服务仍需重新加载。


连续轮询复现了另一个状态问题：Artifact 已写出终态结果，并发读取却短暂阻止 Windows 替换 jobs.json。写入使用独立临时文件和有界重试，修复了状态更新线程退出后列表长期显示运行中的问题。持有读取句柄的 Windows 定向回归已通过。

