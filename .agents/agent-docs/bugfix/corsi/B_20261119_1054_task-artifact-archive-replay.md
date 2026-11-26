---
id: B_20261119_1054_task-artifact-archive-replay
title: 单题产物写入重复重放完整归档导致长时文件校验
type: B
author: longyongliu
author_email: longyongliu@huawei.com
created: '2026-11-19'
updated: '2026-11-19'
designs: []
design_note: 用户确认停止旧批、修复并重跑；C侧局部修复，不改变公开契约、持久化格式或A/B文件，无独立D。
modules:
- src/corsi/adapters/targets
- src/corsi/substrate
- src/corsi/run
- src/corsi/reports
files:
- src/corsi/adapters/targets/harness/agent.py
- src/corsi/adapters/targets/harness/legacy.py
- src/corsi/substrate/storage/archive.py
- src/corsi/reports/reading_view.py
- src/corsi/reports/publication.py
- src/corsi/reports/evolution_details.py
- src/corsi/reports/usage.py
- src/corsi/reports/comparison.py
- src/corsi/run/resource_transfer.py
- tools/verify_experiment_pair.py
- tests/reports/test_reading_view.py
- tests/integration/experiments/test_experiment_output.py
---

# 单题结果发布重复全量重放

2026-11-19合并补充：远端2ab8b2f已将公共任务执行移入AgentTarget。本修复的_TaskArtifacts随执行入口迁入agent_target.py，原SnapshotHarness兼容模块保持远端原字节，不扩大历史摘要白名单；测试改为从实际实现模块导入publisher。原归档文件、身份、评分和主Archive的独立引用校验不改。合并验证见命名迁移F记录与local_runs/20261119-neutral-runtime-names/evidence/merged-installed-final.xml。

## 2026-11-19 最终汇总的同源修复

单题提速后，最终汇总仍在 Windows bind 上分别为 public report、资源差异、用量解释重放历史；本地批次控制器还在成功 CLI 已发布最终报告后无条件再 summarize，验收期间仍占并发位置。此次仅修复 C 报告读取路径，不改变 A/B、选择、计量和评分规则。

新增 operation-scoped reading_view：在 Linux 原生临时目录复制捕获的已提交历史前缀、引用产物与公开读取器所需快照/计划，再委托原 public reader 完整校验。复制不改字节，不持久缓存；路径/符号链接/非普通文件拒绝，同一次读取固定前缀，不同操作重新捕获和验证，退出清理。报告、用量解释、差异、来源与配对读取在同一操作内复用副本。独立验收仍执行。本地 run_batch.py 成功路径复用 CLI 返回的最终 summary；非零返回、无效 JSON、失败诊断仍刷新部分结果；缺正式报告仍失败。

Linux 离线单元回归 69 passed；公共 CLI 流程 8 passed、3 skipped（Jiuwen Task 镜像与 socket 未提供，不作为通过）。初轮较宽回归 94 passed、8 failed、4 skipped，8 项在数据配置预检即失败：旧 synthetic fixture 以 schema1 继承 schema2、随后误用固定集并修改 counts。修正测试 fixture 为现有配置生成器的 sampled 合成小集后上述 8 项通过，未放宽生产预检。一次误指定不存在的测试文件导致零测试，也保留收据。

冻结旧批代码只叠加 7 个报告读取文件，构建 corsi-miniagent-reading:20261119-1520（sha256:c73050d90a9bf9a64d6b1b9ca5ea144337841f40dca83685e67f78752d814b67）。在完成的 SearchQA component 归档（1806058 字节）离线 summarize：155.663 秒；旧 summary.result.json 同归档为 940.791 秒，约减少 83.45%，非同负载严格基准、也不代表整场实验加速比例。完整 reports/report.json 结构值与原归档字节均完全一致；归档 SHA256 08747cd876da3c5c2486c1c1b0617371ccfef6b6593ab04bdbbee2bd30289b46；新增模型调用 0。记录 evidence/report-reading-benchmark.json。调度复用/失败刷新/缺报告拒绝离线探针通过，记录 evidence/summary-reuse-validation.json。

部署边界：仓库代码、新报告镜像及本地调度脚本已修复；已经启动的冻结控制器和模型进程没有热替换，因此当前批次不会自动获得全部新代码。此次没有中断模型、改写运行事实或制造新终态。完整部署需要后续受控切换控制端，不能把镜像构建完成描述为当前进程已升级。详细命令续写 local_runs/C_开发与验证记录.md。

已确认：C侧SnapshotHarness每题创建新的Archive，模型返回后在write_json_artifact→write_artifact→_ready→reload→_parse中首次加载完整主归档。历史事件校验会重复读取、校验历史产物哈希和快照；长生命周期Runner可复用的索引没有跨这些独立Task执行进程复用。并非算法训练epoch或batch配置偏离导致。

对3条SearchQA ACE正常慢调用，执行120.940/126.888/126.024秒，Broker持久记录生命周期6.425/6.457/5.432秒；Broker完成后到Target返回分别113.999/119.883/120.051秒，scope审计早已持久化。唯一模型请求耗时分别1.095/1.783/1.159秒。早期正常样本8.340秒，Broker7.421秒、后处理0.290秒。

在原Linux安装包中对已停止SearchQA ACE的正式归档执行一次read_only=True的history：10382记录，299.181秒；_ready298.521秒，_validate_artifacts276.323秒，artifact_digest11366次/275.898秒；posix.stat50601次/190.117秒。计时有cProfile开销且归档比早期样本更大，不将299秒当作每题固定耗时；其调用栈与历史边界共同确认瓶颈。

独立新文件探针未复现慢fsync：Windows bind文件/目录fsync约1.5/1.2毫秒；初始资源20文件/101475字节读取0.580秒。这不能排除负载下单次I/O变慢，但排除了“固定120秒fsync”作为本轮已证实解释。当前活跃Task工作进程曾观察到D/p9_client_rpc；它只是文件系统等待证据，单独不构成根因。

修复方向：在C侧将单题输出产物发布与主归档历史读取分离，继续复用A的持久化、路径/摘要校验与正式事件引用校验。不得删除历史校验、缓存未核实内容或跳过用量/评分保护。尚未选择并实施具体API接线；A/B及正在运行的镜像保持原样，既有收尾修复不解决本性能瓶颈。

证据统一在local_runs/20261118-miniagent-fixed-recovery/evidence：slow-call-boundaries-20261119.json、archive-replay-profile-20261119.{json,txt}、filesystem-probe-20261119.json。探针自然完成，尝试停止时已无该诊断进程，未向实验发送信号。所有探针零模型调用，无提交推送。

## 用户确认后的修复与重跑

SnapshotHarness的私有_TaskArtifacts复用原Archive.write_json_artifact，发布根限定为run/agent-outputs，返回引用仍为agent-outputs/<uuid>.json及原SHA256。该目录不创建archive.jsonl；唯一正式主归档和Runner提交时的路径/摘要/协议校验保持原样。只是不再为发布单题产物而读取主归档。未修改A/B，未调用底座私有存储函数，未缓存未经验证的历史。

Linux离线回归117 passed、4 subtests passed；共享Harness/原生算法兼容回归55 passed。新增用例验证正式主归档读回、产物篡改、路径逃逸、子目录符号链接、中段损坏历史依然拒绝，且输出目录没有第二份journal。初轮误指定不存在的测试入口、把可容忍末尾损坏当作必须失败的断言均已纠正并保留失败收据；未放宽任何生产校验。

在修复安装镜像中，对约6MB故意损坏的模拟主历史发布产物耗时约0.05秒，SHA引用可验证，主Archive读历史仍拒绝损坏。此探针证明发布不依赖主历史，不将它称为有效历史整批测评或承诺整体加速倍数。合成真实Train单题经公共CLI答题、独立评分、正式归档和计量通过，1次请求/962 Token，端到端含报告约14.25秒；原始none评分记录经正式usage_context解释后模型用量完整，价格缺失仍未知。首个合成fixture因各split题面相同被初始化守卫拒绝，零模型调用；新目录改为不同题面后通过，没有绕过去重。

用户要求停止本批所有运行：先暂停监督并向原控制器SIGINT，旧进程继续耗时汇总后仅对该控制器执行有界Docker stop；不强改原终态或补造finished.json。按16个原run身份两次核验控制器、对应容器和网络均无残留；其他窗口Jiuwen批次保持运行。新目录local_runs/20261119-miniagent-fixed-restart覆盖33项：8个已验收基线只读引用、10个源演进和最多15条迁移。相同数据、模型、Task/Worker镜像与评分；component batch20，其余保留对齐参数。冻结源相对原批仅3文件：已授权kernel收尾窗口、component batch20及本C修复，隔离其他窗口改动。

新控制镜像corsi-miniagent-artifacts:20261119-1110，ID sha256:0b480bbc8c59c650bb14d9a8896124feb30e29866a24b1fab587f0f0ec94c7c0；安装代码SHA与冻结manifest核对通过。10源输入级配对通过，正式模型和完成结果仍由原完整验收执行。准备助手原先逐项重复读旧基线历史，改用公共check_inputs核对字节/成员/协议，保留既有收据；没有替代最终完整模型/来源验收。33项--check通过。首次启动因Compose路径相对工作目录错误，在容器创建前失败；核验无同名控制器后保留原收据，用绝对路径和独占重试收据启动一次。新控制器已存活，正在接收基线引用并调度；实际进度以新批batch-status.json为准。没有提交或推送。

最终启动核验：11:43:46三源实际派发，8基线引用完成、3运行、22等待；初始真实Task样本12/13/14次，均约8秒。一次性基线验收完成后的渲染跨批路径错误已修正，完整启动构造和渲染零调用回放通过；恢复仅允许同配置/镜像且所有源均未派发的启动阶段，当前已运行后将拒绝。保留初始失败及恢复收据，没有重跑基线或隐藏原失败。监督已切新批并healthy，LastTaskResult0。完整复现续写local_runs/C_开发与验证记录.md。
