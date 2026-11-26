---
id: B_20261119_2046_codex-merge-compatibility
title: Codex远端合入与本地中性命名及Windows固定资源兼容
type: B
author: longyongliu
author_email: longyongliu@huawei.com
created: '2026-11-19'
updated: '2026-11-19'
designs: [D-20261119-1107-codex-python-harness, D-20261119-1507-neutral-runtime-names]
modules:
- src/corsi/adapters
- src/corsi/agents
files:
- .gitattributes
- src/corsi/substrate/sandbox/responses_gateway.py
- src/corsi/agents/miniagent/profiles/benchmark_runtime/model_gateway.py
- tests/agents/codex/test_codex_harness.py
---

# 合并背景与决策

用户授权拉取并解决冲突，不授权提交或推送。分支co-rsi-architecture从2ab8b2f快进至corsi远端81a419b，新增Codex Python Harness。合并前对117项本地修改/未跟踪文件做独立字节备份并记录冻结运行输入、镜像身份；自动暂存3a709fc保留为回退备份。

冲突涉及四份生成索引、S_15两段内容及旧model_gateway路径的modify/delete。S_15保留Codex新增规约与本地Jiuwen诊断/超时规约、两份design引用；索引由既有工具重建。远端Responses所需的request_path/terminal_events分支迁入本地已重命名benchmark_runtime/model_gateway.py，新Responses网关及测试改为导入该路径；旧路径继续删除，不恢复空壳。新测试Worker类名随本地中性命名改为EvolutionTextClient。Broker自动合并后同时保留Responses能力与本地执行恢复修复。

不修改Codex候选核心实现，不因合并重建/重启当前实验镜像或控制器，不修改根.env、旧运行输入、数据、预算或终态。

# Windows字节问题

远端upstream.json逐文件固定seed摘要，而Windows检出将82份非Python资源转换为CRLF，导致摘要不符。逐文件核对Git HEAD对象摘要等于upstream.json，且工作区仅换行不同后，恢复原始Git对象字节。在.gitattributes仅对Codex seed/**添加-text，禁止这些受摘要约束的资产自动换行转换；所有seed内容仍与HEAD一致，无候选核心补丁。

# 验证与环境

首次离线回归暴露旧Worker断言、固定资源摘要，以及Responses工具回传aborted。后者归档事件明确为No module named tree_sitter：旧Jiuwen验证镜像缺Codex可选依赖，而非合并丢失工具执行逻辑。在独立corsi-merge-validation:20261119-01镜像按uv.lock补齐tree-sitter0.25.2和tree-sitter-bash0.25.1；不修改原实验镜像。

最终源码只读、禁网、无Docker socket回归151 passed、19 subtests passed、6 skipped，123.79秒。含Codex实际候选子进程和本地模拟Responses工具往返/失败终态、公共Harness、Broker、MiniAgent SSE、Jiuwen runner、命名兼容、报告和本地执行恢复。6项yaml_resources测试因未提供配套Task镜像与socket跳过，不宣称通过。新依赖构建允许下载锁定包，所有测试零付费模型调用；未运行格式化或静态检查。

证据根local_runs/20261119-remote-codex-merge：manifest.json、working-tree.patch、preservation.json、pinned-bytes.json、merged-final-regression.xml及前轮失败收据。冻结镜像身份与smoke/joint输入哈希均未改变，未丢失本地文件，无unmerged或staged条目。网关新文件的计划内差异为迁入远端Responses分支。

合并期间旧冻结Jiuwen联合组自行结束，final_complete=true但usage_context有3条不完整用量，阶段验收停止；它仍运行旧timeout镜像，不把该结果归因于本次源码合入。后续实验验收和迁移另行处理，不为本次合并重跑付费调用。
