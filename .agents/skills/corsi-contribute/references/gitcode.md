# 用 GitCode 发布贡献

## 首次认证

草稿和 preview 可离线完成。首次进行在线操作前，在仓库根目录运行：

```sh
python3 .agents/skills/corsi-contribute/scripts/gitcode.py auth
```

成功时脚本显示账号。提示缺少 Token 时，Agent 将下述步骤告知用户，等待用户在本机完成配置。用户可在 GitCode 个人设置中创建具备所需仓库权限的个人访问令牌。请在本地编辑器中填写，不在对话或日志里传递令牌。

- **已有密钥管理器或环境变量**：将 `GITCODE_TOKEN` 注入运行脚本的进程。非空环境变量优先。
- **按工作树保存**：首次配置时从仓库根目录执行以下命令，再打开生成的 `.env`，在 `GITCODE_TOKEN=` 后填写原始值，不加引号。脚本优先读取自身所在 Skill 目录的 `.env`；在 Git linked worktree 中若自身目录未配置 `.env`，会按 Git 元数据自动回退读取主检出对应 Skill 目录的 `.env`，与执行命令的位置无关。

```sh
(umask 077 && cp -n .agents/skills/corsi-contribute/.env.example .agents/skills/corsi-contribute/.env)
```

配置后重新执行 auth 核对账号，再继续原操作。若返回 401，检查优先使用的 Token 是否过期或被撤销；改用本地文件时先清除失效的环境变量。若目标仓库操作返回 403，核对账号仓库权限和 Token 授权范围。仓内提供空的 `.env.example`；本地 `.env` 由 Git 忽略。[认证指南](https://docs.gitcode.com/en/docs/guide/)

## 按任务查询命令和参数

以当前工作树脚本的 `--help` 为准。在仓库根目录逐级查询：顶层列出资源入口，资源帮助列出支持的操作，操作帮助给出必填参数、可选值、默认行为和可重复参数。帮助可离线运行。

```sh
python3 .agents/skills/corsi-contribute/scripts/gitcode.py --help
python3 .agents/skills/corsi-contribute/scripts/gitcode.py issue --help
python3 .agents/skills/corsi-contribute/scripts/gitcode.py pr --help
python3 .agents/skills/corsi-contribute/scripts/gitcode.py issue create --help
python3 .agents/skills/corsi-contribute/scripts/gitcode.py pr publish --help
```

选择其他操作时，将末两行的操作名替换为对应资源帮助列出的命令。

## 发布与恢复

Issue 先查重，使用 preview 离线核对，再按授权创建或更新。创建超时后先查找已经生成的 Issue。

PR 的 preview 和 publish 接受相同参数。先核对正文、候选 SHA 和 squash message，再按授权发布。已存在的同源同目标 PR 会在原单更新。发布后核对关联；单独补关联使用 pr link。发布不执行合入。

GitCode 创建接口接受 squash message，更新接口仅公开 squash 开关。已有 PR 需改 message、或详情未返回该字段时，脚本报告原 PR 与待核项并以非零状态退出。在页面核对或补设后再报告完成。401 检查 Token，403 检查权限；请保留已创建 PR 的编号。[创建接口](https://docs.gitcode.com/docs/apis/post-api-v-5-repos-owner-repo-pulls/) · [更新接口](https://docs.gitcode.com/docs/apis/patch-api-v-5-repos-owner-repo-pulls-number/)
