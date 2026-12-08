---
title: 快照存储设计
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
type: D
id: D-20261105-snapshot-storage
modules:
- snapshot-storage
files:
- src/corsi/substrate/storage/snapshot_store.py
- src/corsi/substrate/storage/snapshot_projection.py
sources:
- id: S_02_snapshot-management
  author: zhangzhongteng
  author_email: zhangzhongteng1@huawei.com
  git_blob: 93b4ac4dfed3808905ee0138520d65f39e26ce9f
- id: D-20261105-1420-snapshot-management
  author: zhangzhongteng
  author_email: zhangzhongteng1@huawei.com
  git_blob: ef26aef465e7d4fb8d5dd14dbd3a22ae734de375
---


# 快照存储设计

SnapshotStore 保存完整文件快照；候选工作区只展示 Scope 允许的文件，提交时按真实字节差异生成下一快照。

## 职责与代码

完整文件身份、受限工作区和候选提交。跨模块接口沿所属 Spec 维护。

```text
./
└── src/corsi/substrate/storage/
    ├── snapshot_store.py  # 快照身份、物化、差异与提交
    └── snapshot_projection.py  # 运行输入投影
```

[snapshot_store.py](../../../../src/corsi/substrate/storage/snapshot_store.py) · [snapshot_projection.py](../../../../src/corsi/substrate/storage/snapshot_projection.py)

## 机制与交接

```mermaid
flowchart TD
父本快照 --> 受限候选工作区
受限候选工作区 --> 实际差异检查
实际差异检查 --> 完整候选快照
```

文件路径、字节和可执行属性参与身份。调用方不能用 Agent 自报修改代替实际 Diff；只读与不可见文件由原快照补全。恢复读取已保存快照并校验内容，不以当前工作区重建旧结果。

选择性物化逐块读取现有快照 JSON 中的 Base64 内容。所有内容块按原编码进入身份摘要，未选中文件只校验编码，选中文件按块解码。全部文件和祖先字段验证通过后才交付工作区。写入格式和快照身份沿用现有规则。

## 行为契约与经验

- [受管文件快照规约](../../specs/S-02-snapshot-management.md)

## 来源与署名

以下为迁移前的文档标识与原署名。源文件正文可在 Git 基线 `4eff5b388bec85faad22ac7a0c592ba98893db25` 追溯；也可用 `git show <sources.git_blob>` 读取对应原文；本页描述当前机制，历史验收不作为本次验证结果。

| 来源 | 原作者 | 原邮箱 |
| --- | --- | --- |
| `S_02_snapshot-management` | zhangzhongteng | zhangzhongteng1@huawei.com |
| `D-20261105-1420-snapshot-management` | zhangzhongteng | zhangzhongteng1@huawei.com |
