---
name: corsi-contribute
description: 为 Co-RSI 起草或修订 Issue、PR 和 squash message，核对 Issue 关联，并在用户要求发布时提交和验证 GitCode 结果。适用于贡献材料准备与提交。
---

# 提交 Co-RSI 贡献

按用户要求交付 Issue、PR 或可直接粘贴的 squash message。用户要求先看草稿时，在对话中交付。每个 PR 只关联一个 Issue。同一个 Issue 可以由多个 PR 分步交付，各 PR 说明自己承接的范围。编辑已有材料时保留作者提供的事实和仍然适用的验证结果。

## 起草贡献材料

从[仓内 GitCode 模板](../../../.gitcode/)选择语言和类型。沿用所选模板的字段、标题前缀及栏目。按本次材料选择下列写作指引。

- **Issue**。先查找同类问题，比较触发条件和期望结果。常规问题默认按 Bug 提交。只有用户明确指定或同意 Feature 类型时，才创建 Feature Issue；用户仅要求“创建 Issue”时，如判断应提 Feature，先说明理由并等待确认。[缺陷报告](templates/bug-report.md)用实际观察和可复现的操作支撑，[功能建议](templates/feature-request.md)交代受限的工作流和可观察的预期效果。
- **PR 正文**。确认目标仓与 base、源仓与 head，读取从共同祖先到候选 head 的完整差异。草稿若包含待提交内容，应指出其范围。从所选语言的 GitCode 模板原始 Markdown 起草，按[PR 分栏填写指南](references/pull-request.md)填写正文。核对验证证据和 Issue 的验收范围，分别说明完整解决、部分推进和背景引用。
- **[Squash message](templates/squash-message.md)**。用英文标题和正文，按最终差异撰写可粘贴的 Conventional Commit。破坏性变化写清旧用法与迁移方式。末段用 `Refs:` 引用该 PR 唯一关联的 Issue，例如 `Refs: #123`。单独索要 message 时直接交付文本。

## 发布 Issue 或 PR

用户要求发布 Issue 时，通过脚本的 `issue` 入口查重、创建或更新原单，并回读标题和正文。发布 PR 时核对实际推送的 SHA。按[脚本使用说明](references/gitcode.md)运行[GitCode 脚本](scripts/gitcode.py)，配置 squash、提交完整 message、建立并回读 Issue 关联。已有 PR 在原单上更新。是否自动关闭 Issue 取决于交付范围与授权。

交付时报告实际 URL、head、squash 设置、message、关联编号及仍需核实的项目。实际合入单独授权，社区命令 `/check-pr` 在条件满足时会合入。[社区机器人命令参考](https://gitcode.com/openJiuwen/community/blob/main/zh/content/robot/社区命令参考文档.md)
