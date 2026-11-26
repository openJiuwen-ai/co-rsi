---
id: B_20261126_1210_duplicate-scope-inputs
title: 重复Scope输入展开导致运行文件和内存放大
type: B
author: guoyork
author_email: yongkang_guo@pku.edu.cn
created: '2026-11-26'
updated: '2026-11-26'
designs: []
design_note: 修复受管输入的重复编码与生命周期保留，不改变Operator可见Scope或重写旧运行。
modules:
- src/corsi/kernel
- plugins/rsi-lab
files:
- src/corsi/kernel/execution/supervisor.py
- plugins/rsi-lab/tools/rsi_lab_records.py
- tests/kernel/test_execution.py
---

## 现象与根因

旧IRN实验目录只读实测4,442,604,778 bytes。Filter的父本和候选Scope都展开完整只读知识库，单个请求140,376,756 bytes；同一输入另存runtime start记录。监督进程只需执行ID和截止时间，却保留整个request；调度生成器在执行期间也保留编码副本。文件增长主要是重复知识库，不是源码增长。此前cgroup既有匿名内存也有大量文件缓存；不能仅据RSS断言所有增长都是泄漏。停止前peak为8GB、oom/oom_kill均0。

## 修复

单次wire payload对>=4096字节内容按SHA256去重，使用zlib level1或raw中较小者。自包含buffer表支持归档搬迁，不依赖外部临时缓存；解码检查长度、压缩流完整性和内容摘要，同内容复用bytes对象。旧内联base64继续可读，恢复比较对args/kwargs规范化且不覆写历史。小payload保持旧格式。监督进程不再持有输入，worker解码即移除编码输入，调度器发布后释放本地编码副本。插件仅展示二进制占位，不展开内容。

不删除Scope知识，不降低可见权限，不重写当前冻结IRN实验。仍然每次调用保存独立自包含证据；跨调用/完整snapshot知识库去重不在本次修复内，文件仍随轮次增长。

## 验证

Linux容器：tests/kernel/test_execution.py、tests/integration/recovery/test_durable_concurrency.py、tests/library/test_joint_artifact_diagnosis.py，35 passed（55.58s）。新增回归覆盖大Scope同内容去重、无损往返、bytes对象复用、篡改长度拒绝、旧base64、不可压缩内容与保留标记字面量。
真实140,376,756-byte历史request的args新编码37,446,934 bytes，2886个唯一buffer，无损还原通过；处理3.852s、验证进程峰值RSS442184KiB（包含同时保留的新旧对照，非新实验长期峰值）。不得把该缩减率当成长期OOM已解决的证据。

镜像构建同时修复新增wheel资源docs/development/tree-exploration.md被.dockerignore排除及Dockerfile未提供该文件的问题，重建通过。

## 运行切换

用户授权停止旧实验，旧IRN容器2026-11-26 12:11:17（UTC+8）退出143、PID0、OOMKilled false，归档卷保留。
新Transpose运行cann-transpose-formal10-8gb-20261126-121135，8GB、4探索/4评分、10轮，使用已通过20/20公开用例的fresh baseline与原知识库。启动不等于10轮完成，需继续观察新运行的轮次内存与结果。


启动后核验：Transpose重新测评baseline正确率1.0、score30.907191644976162，已完成首轮选父本和4个Rollout。早期memory.current741318656、peak914817024 bytes，max/oom/oom_kill均0（仅准备/基线阶段，不能替代后续4-Agent峰值）。新实验已通过adopt_run注册到前端，插件已同步，未重启Gateway。旧IRN精确远端私有workspace前缀进程查询为空。插件lazy回执和summary传输测试2 passed（显式仓内basetemp避免Windows沙箱临时路径问题）。
