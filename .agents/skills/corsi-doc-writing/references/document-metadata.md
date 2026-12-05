# 受管文档的路径、元数据与引用

受管文档位于 `.agents/agent-docs/`。从[模块地图](../../../agent-docs/README.md)查找归属，模块键使用稳定的 kebab-case 名称。

文档类型统一简写为 **D（Design，模块设计）**、**S（Spec，行为规约）**、**N（Note，决策与经验记录）**。元数据 `type` 使用 D、S、N；正文、导航和交接中也可沿用这些简写，首次出现时说明对应含义。

| 类型 | 路径（相对文档根目录） | 元数据 |
| --- | --- | --- |
| Design | `designs/D-YYYYMMDD-<module>/design.md` | `type: D`，`id` 与目录名一致，`modules: [<module>]` |
| Spec | `specs/S-NN-<topic>.md` | `type: S`，编号在整个 specs 目录唯一，`id` 取文件名去掉扩展名 |
| Note | `notes/N-YYYYMMDD-<topic>.md` | `type: N`，`id` 取文件名去掉扩展名，冻结时可写 `status: frozen` |
| 说明 | 如 `README.md` | `type: reference`，可省略 `id`、`modules` 和 `files` |

D 和 N 的日期表示首次建立日期，采用 Asia/Singapore 日期，普通修订不改名。迁移沿用原主文档日期，拆分沿用被承接设计的日期；日期与作者分别保留，不使用迁移当天覆盖历史日期。D 的模块名与 `modules` 中唯一的模块键对应。S 平铺存放，通过 `modules` 和 Design 链接表达归属。迁移尽量保留原编号，冲突项从现有最大编号后顺延；新增同样顺延，不复用退役编号、不整体重排。N 平铺存放，`modules` 可列多个相关模块，由各模块 Design 链接同一份 Note；不为跨模块主题复制文档，也不新增 Note INDEX。

在 YAML frontmatter 显式填写 `title`、`type`、`author` 和 `author_email`。Design、Spec、Note 还应填写 `id`、`modules` 和 `files`。创建时可用 `git config --get user.name` 和 `git config --get user.email` 核对实际署名，普通修订保留原署名。邮箱无依据时写 `author_email: null`。作者无法追溯时写 `author: null`，并在 `author_note` 说明原因。

迁移、拆分或改名时沿用源文档的 `author`、`author_email`，不以执行迁移的 Git 用户覆盖。多份来源合并时，保留主文档原署名，并在正文的来源关系中逐项注明其他来源及其原作者、邮箱；不得丢失已有来源署名。原值缺失时保留缺失及原有说明，不推断补写。

迁移前的阶段式 Design、F/B 与 INDEX 已由模块 D/S/N 承接，历史正文通过 Git 追溯。承接文档的来源记录保留原标识、路径与署名；Spec 的原始标识在来源记录和 Git 历史中保留。校验器保留旧格式兼容能力，供检视历史版本使用，不作为新建旧分类的入口。

## 引用

正文链接相对于文档解析，`files` 相对于仓库根目录解析；目录用文件树展示，导航链接落到具体文件。新文档互相引用时，先将源文件及目标纳入本仓 Git 跟踪。未随仓的原始材料需说明其可用性。

## 逐文件校验

完成开发环境初始化后，在仓根执行。重复 `--document` 可检查多个文件。工具以只读方式核对 Spec 编号与同目录其他文件（包括未暂存草稿）是否冲突，以及元数据、Markdown 链接和图片、HTML 的 `href` 与 `src`，以及 `files` 中的本地引用。作者或必填字段有缺失时，由作者或负责修订的 Agent 修改后重验。

```bash
uv run --no-sync python .agents/skills/corsi-doc-writing/scripts/validate_document.py --document .agents/agent-docs/README.md
```

开发和检视使用同一入口。校验拒绝不存在、未跟踪、仓外、非相对的本地文件引用及 Git 忽略目录中的引用。代码块和普通文本中的路径、章锚、外部 URL 的可用性与长期稳定性，以及内容事实一致性由作者和检视者核对。每次显式选择本次修改的文档；全量刷新时选择全部受管源文档。模块地图与各 D 维护导航，不生成 INDEX。
