---
id: D-20261110-0937-corsi-compose-entry
title: Compose 实验入口
type: D
slug: corsi-compose-entry
status: superseded
stage: archive
author: longyongliu
author_email: longyongliu@huawei.com
reviewers: []
created: '2026-11-10'
updated: '2026-11-23'
approved-date: '2026-11-10'
domain: tooling
modules:
- src/corsi/run
- experiments
related:
- D-20261106-1015-corsi-agent-integration
- D-20261105-1541-recipe-assembly
scope: 一份 Compose 配置替代手工 Docker 启动参数；复用现有 CLI 与 Runner
files: []
archived-date: '2026-11-23'
superseded-by: D-20261105-1541-recipe-assembly
---

# Compose 实验入口

> 2026-11-23 维护位置调整。整理前阶段为 active，状态为 in-development。归档保留原方案和当时的评审依据。

- Compose 装配、挂载和缓存。[CLI、Compose、Doctor 与使用 Skill](../../active/D-20261105-1541-recipe-assembly/design.md#clicomposedoctor-与使用-skill)

用户确认“同意，按此实施”，授权固定环境、只读凭据挂载、数据缓存和结果目录，README 改为构建一次/一条命令运行。不新增 Python 包装层、下载脚本或执行循环。实际实施与验证续写 C 开发记录。

## 方案

项目根 compose.yaml 提供单个 corsi 服务，复用 containers/agents/Dockerfile 的 framework target，固定 qa extra 和已验证的 Linux amd64 环境。入口为 uv 加载只读 /run/secrets/model.env 后执行现有 corsi；command 默认 HotpotQA 两题独立评测。覆盖 command 可使用全部公共 CLI（evaluate/run/prepare/check/report/resume），不增加业务别名。

只读挂载 experiments/，结果映射 local_runs/→/work，仓库根 .env 通过 Compose file secret 只读提供、不使用 Compose env_file 以避免 config 展开凭据。宿主 .cache/datasets 以 bind 挂载到 /root/.cache/corsi，与现有默认缓存路径一致，不修改应用默认值或 HOME。缓存按来源版本/摘要检查，跨一次性容器复用；缓存与结果都留在宿主机，缓存从 Git 和镜像构建上下文排除。

README 默认流程统一跨 shell：docker compose build → docker compose run --rm corsi；直接查看实验自动生成 README。其他基准/演进使用原生参数，不再要求进入容器 shell、手工建立目录或 prepare/index。固定默认输出存在时仍显式 --resume 或换目录，不隐式覆盖、恢复或重置预算。保留原生 Linux 与可选 JiuwenSwarm 说明。

## 取舍与失败路径

保留已核验 Dockerfile/uv.lock，不再维护 Bash、PowerShell、Python 三种启动器。本地缓存挂载避免每批重复缓存参数，便于查看、备份和复用；不以自动改配置/命名掩盖恢复身份要求。启动前要求仓库根 .env 已是普通文件；缺少或类型错误必须失败，不继续调用模型。模型变量通过 uv 加载且不打印。不可达模型仍按既有错误契约处理，不在启动配置中隐藏重试。

## 验证计划

使用 Docker Compose 实际构建和单次容器命令验证，检查配置渲染不含凭据、挂载只读/结果可写、帮助与 plan 零模型。通过默认缓存准备固定数据，第二容器 --offline 复用；跨容器/项目目录定位不依赖宿主 shell。先离线核验，再最小真实评测与无新请求恢复；原始数据源、评分、权限、计量和 Runner 不变。不打印/修改根 .env，不提交/推送，不动保护设计或 figures。

## 2026-11-10 缓存位置确认

用户明确选择宿主可见目录，局部替代最初 named volume 决定。采用 .cache/datasets bind；保留现有默认容器路径与来源校验，不增加下载步骤或新 Python 层。现有卷可只读复制到本地，不能覆盖已有不同文件或直接删除旧卷。
