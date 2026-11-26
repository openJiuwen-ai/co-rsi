---
id: D-20261105-1420-snapshot-management
title: 快照、受限视图与候选提交方案
type: D
slug: snapshot-management
status: superseded
stage: archive
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
reviewers: []
created: '2026-11-05'
updated: '2026-11-23'
domain: core
modules:
- src/corsi/substrate/storage
files:
- src/corsi/substrate/storage/snapshot_store.py
- src/corsi/substrate/storage/scope_guard.py
scope: 快照、受限视图与候选提交方案
related:
- D-20261105-1420-kernel-runtime
archived-date: '2026-11-23'
superseded-by: D-20261105-1420-kernel-runtime
---

# 快照、受限视图与候选提交方案

> 2026-11-23 维护位置调整。整理前阶段为 proposals，状态为 draft。归档保留原方案和当时的评审依据。

- 完整快照、Scope、物化及真实 Diff。[受管调用与候选提交](../../active/D-20261105-1420-kernel-runtime/design.md#受管调用与候选提交)

本文说明相关行为契约的技术实现与设计取舍。先阅读[整体架构](../../architecture.md)了解模块关系，再按本文的正常流程和失败路径核对方案。

## 1. 背景、目标与范围

候选编辑需要同时满足三个条件：父本不可变，算子只取得允许的文件视图，提交结果包含完整受管状态。仅限制写入接口不足以发现外部工具产生的越权文件；仅保存可见目录又会丢失隐藏的父本文件。

方案以完整快照作为文件事实来源，通过固定 Surface 生成编辑视图，再根据实际 Diff 校验并组装候选。本方案负责从源目录到合法候选快照的完整技术链路；接受候选由评估和编排处理。

## 2. 约束与前提

快照身份、文件格式及权限规则采用关联 Spec 中的已确认契约。捕获和提交扫描期间目录须停止并发写入，执行结束确认由受管执行模块提供。受管文件声明的配置形式由场景提供，Recipe 解析不在此方案中展开。

文件系统需支持完整文件写入后发布以及物化后的读回检查。大小写或其他路径冲突在目标平台上处理；OS 沙箱是独立的待实现能力，不由文件视图代替。

## 3. 总体方案与取舍

方案围绕完整文件状态组织：快照提供事实来源，固定权限解释所有访问，真实目录变化决定候选内容。下面分别说明身份和权限两项选择。

### 3.1 完整快照与父子关系身份

每份快照保存完整文件状态，用规范 JSON 编码和 SHA-256 计算身份，文件字节采用 Base64。加载不需要从根版本回放补丁。不同父本产生相同字节时仍保留不同身份，便于直接定位演进节点；相同父本及状态可复用存储。

内容与关系完全分离能提高跨父本去重率，但需要额外关系事实确定版本位置。当前将父本纳入身份，接受重复存储的代价。存储规模成为主要瓶颈时，可评估内部文件对象去重，同时保留既有快照身份和加载语义。

### 3.2 统一解析权限，以实际状态提交

SurfaceGuard 的同一解析逻辑用于视图筛选、文件能力和最终 Diff 校验。可写范围覆盖未来新增文件，不把当前路径清单当作全部授权。候选提交比较真实目录，Mutate 的操作列表只承担修改指令的职责。

规则顺序和路径具体程度不参与授权优先级，使规则重排保持行为稳定。首版采用有限路径模式；完整 gitignore 语法和组件映射留待独立需求。Diff 参考 Git 的新增、修改、删除行为，但快照保存不依赖 Git 工作区状态。

## 4. 详细设计

处理链路从文件捕获进入持久存储，再经视图物化交给算子，最后从实际变化构造新快照。各步骤只有完整结果才进入下一步。

### 4.1 参与对象与持有关系

SnapshotStore 持有运行的快照目录和 FileRules，负责捕获、保存、加载和物化。SurfaceGuard 持有不可变 SurfaceSpec，编译路径匹配器并返回最终权限及命中规则。CandidateDirectory 绑定物化路径、父本 ID 和 SurfaceGuard，提供候选文件能力。

这些对象分别处理文件事实、权限判断和临时编辑资源。内核创建并持有编辑上下文，调用算子后请求 `create_candidate(parent, workspace)`；函数返回 CandidateResult，包含实际 Diff 及可选的新快照。

### 4.2 捕获、编码与发布

初始捕获由 `capture(source, paths)` 接收展开后的受管路径，过滤排除项，拒绝符号链接和特殊文件，读取字节及可执行位。`build_snapshot(files, parent=None)` 规范编码哈希输入；根版本按 Spec 处理 root_id 自引用。

`save(snapshot)` 先校验对象，在存储目录写完整临时 JSON，刷新缓冲并同步文件，再以硬链接发布正式名称。正式文件已存在时加载并检查一致性；最后清理本次临时文件。该发布方式避免替换已有不可变快照，成立条件是目标文件系统支持相应语义。

`load(snapshot_id)` 校验格式、路径与字节，重算身份后返回 Snapshot。缺失或损坏报错，保留原文件供排查；不以新内容覆盖损坏记录。

### 4.3 视图与物化

`view(snapshot, surface)` 提供可见文件映射，`edit(parent, surface)` 创建独立编辑目录，`materialize(snapshot)` 提供完整运行目录。编辑目录只包含 Editable 与 Observable 文件，并对 Observable 施加只读属性；文件能力仍使用 SurfaceGuard 检查访问。

写入后读回路径、字节和可执行位，以发现路径冲突、写入不完整或属性差异。目录只有核对通过才交付。上下文结束后清理临时目录；需要长期保存的证据由调用方提前发布到运行产物目录。

### 4.4 排除、Diff 与候选组装

排除规则通过扫描过滤新增运行产物，源文件不被清理。若排除规则命中已有快照路径则报配置冲突，防止修改被隐藏。规则由底座固定，候选中的 .gitignore 不改变其行为。

```mermaid
sequenceDiagram
    participant K as Kernel
    participant S as SnapshotStore
    participant M as Mutate
    participant G as SurfaceGuard
    K->>S: edit 父本与固定 Surface
    S-->>K: 读回验证后的候选目录
    K->>M: 候选能力与诊断
    M-->>K: 文件修改完成
    K->>S: create_candidate
    S->>S: 扫描并比较实际文件状态
    S->>G: 检查完整 Diff
    G-->>S: 全部违规项或校验通过
    S->>S: 合并合法变更与父本隐藏文件
    S-->>K: 已保存候选或无修改结果
```

图中的候选组装只发生在权限校验通过且 Diff 非空时。新增文件先满足受管范围；重命名按旧路径删除和新路径新增处理。隐藏文件从父本保留，合法删除的 Editable 文件保持缺失。用于展示的文本 Diff 与用于授权的结构化 Diff 分开生成。

### 4.5 失败与并发处理

规则非法在构造 SurfaceGuard 时失败；警告通过独立提示机制发出，不改变权限。文件扫描、物化或发布失败不交付半成品。Surface 违规返回完整定位信息，整个候选被拒绝，父本保持不变。

相同快照的竞争保存通过不覆盖发布和已有内容校验收敛到同一对象。提交扫描与算子写入不并发；若执行尚未确认停止，内核不进入扫描与清理。失败目录内的部分修改不用于下一次尝试。

## 5. 影响与兼容

方案共同支撑快照和 Surface 两份契约。身份编码、完整快照格式及路径匹配保持其既有含义，临时目录和发布细节不成为算子可修改的配置。未来调整存储实现时，需要验证旧快照可加载、身份稳定以及重复保存行为。

## 6. 验证设计与通过条件

以独立源目录和快照存储构造正常、冲突及中断场景。文件往返检查原始字节和可执行位；不同扫描顺序产生相同身份，不同父本产生不同身份。验证必须读回实际目录及正式存储，不能仅检查返回对象。

- 在临时写入、发布前后注入失败，正式名称只对应完整有效快照；已有快照不被覆盖。
- 使用多类重叠规则、未知路径、合法新增和重命名，核对全部 Diff 路径的最终权限及违规报告。
- 修改可见文件并保留隐藏父本文件，核对完整候选；合法删除不被补回。
- 排除新增缓存但保留源文件；排除规则命中已有受管路径时报告冲突。

通过条件以 S_02 和 S_03 的行为断言为准。文件发布与路径冲突需在支持平台的真实文件系统验证，规则解析可独立单测。

## 7. 已知限制

完整 JSON 方案的存储量随快照和受管文件总量增长。首版不保存空目录、所有者或完整权限位；默认文件属性及排除范围见 Spec。文件接口、只读属性和提交校验不构成 OS 沙箱。

## 8. 参考、接口定位与设计修订

行为契约：[算子扩展与阶段能力规约](../../../specs/corsi/S_01_operator-contracts.md)、[受管文件快照规约](../../../specs/corsi/S_02_snapshot-management.md)、[Surface 路径权限规约](../../../specs/corsi/S_03_surface-permissions.md)。规则、默认值和错误语义由这些 Spec 分别维护。

关键实现定义：[snapshot_store.py](../../../../../src/corsi/substrate/storage/snapshot_store.py)、[surface_guard.py](../../../../../src/corsi/substrate/storage/scope_guard.py)。这些链接用于定位已有接口；验证设计规定预期通过条件，实际执行证据独立记录。

工程来源沿用原调研的固定版本及核查范围，参考项目仅作机制依据。本轮未重新执行参考项目或核验在线资料。

- [FlashRSI snapshot.py](https://github.com/RUC-NLPIR/FlashRSI/blob/9e9e6b272be70dc68e753b98befc600360f72d15/flashrsi/core/snapshot.py)：完整 JSON、Base64、父子关系哈希、完整写入后发布、视图物化与候选组装。
- [RSIHub git.py](https://github.com/simple-agent-lab/RSIHub/blob/d6554299c58bf0fe2db04ddda0277f9db67ea680/src/evolve/git.py) 与 [候选快照](https://github.com/simple-agent-lab/RSIHub/blob/d6554299c58bf0fe2db04ddda0277f9db67ea680/src/evolve/candidate/snapshot.py)：实际变化检测、未跟踪运行产物过滤与候选权限校验的分工。
- [RSIHub surface.py](https://github.com/simple-agent-lab/RSIHub/blob/d6554299c58bf0fe2db04ddda0277f9db67ea680/src/evolve/surface.py)：直接按路径判断变更权限，收集违规路径。
- [FlashRSI snapshot.py](https://github.com/RUC-NLPIR/FlashRSI/blob/9e9e6b272be70dc68e753b98befc600360f72d15/flashrsi/core/snapshot.py)：按路径段匹配通配符、生成受限视图和检查实际变更。

2026-11-05：按用户确认的语义组织调整，将关联契约的技术机制集中到本方案。保留原设计标识和既有选择；本稿等待内容复核。
