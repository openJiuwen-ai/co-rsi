# 受管文档的来源与校验

从[模块地图](../../../agent-docs/README.md)查找归属，按[生命周期](lifecycle.md)决定新建、修订或迁移。

D 和 N 以首次建立当天的 Asia/Singapore 日期命名。迁移或拆分沿用来源日期。新增 Spec 在现有最大编号后顺延，迁移时尽量保留原编号。退役编号不复用。

创建时核对实际作者，普通修订保留原署名。无法追溯作者时记录原因，邮箱未知时填 null。拆分或改名沿用来源署名；合并时保留主文档署名，逐项记录其他来源的标识、路径、作者与邮箱。

## 逐文件校验

在仓根运行，重复传入 `--document` 可检查多个文件。

```bash
uv run --no-sync python .agents/skills/corsi-doc-writing/scripts/validate_document.py --current-schema --document .agents/agent-docs/README.md
```

正文事实、代码块中的路径、章节锚点和外部来源由作者结合对应版本核实。
