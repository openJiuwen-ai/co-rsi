---
id: F_20261118_0913_stable-document-indexes
title: 稳定文档索引生成
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules:
- .agents/skills/jw-design
files:
- .agents/skills/jw-design/scripts/generate_index.py
- .agents/skills/jw-design/scripts/sync_documents.py
designs: []
design_note: 按会话确认的索引同步方案实施，无独立设计文档。
---

# 稳定文档索引生成

本次同步 jiuwenswarm 提交 7cc474c951b3e9a54e453529c3d263d91fb6027d 的索引规则，减少执行身份、时间和模块插入导致的无关差异。

## 实施与决策

索引固定生成器署名，移除生成时间与重复模块、代码文件列。源文档作者、files、设计关联和生命周期保持原职责。初版采用字符编码锚点；随后按用户要求对齐参考提交，改用模块名派生的短横线锚点。所有索引共用索引头生成函数，并移除不再使用的渲染身份参数。

## 验证

执行文档同步行为测试，检查身份切换、模块新增、字段保留、参考锚点格式与两个生成入口一致性；同时检查实际索引重复生成的一致性。18 项测试通过；实际五份索引重复生成字节一致，模块导航无重复或失效锚点。未运行格式化或静态检查。
