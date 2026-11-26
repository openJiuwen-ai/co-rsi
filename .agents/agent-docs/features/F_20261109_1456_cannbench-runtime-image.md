---
id: F_20261109_1456_cannbench-runtime-image
title: CANNBench 统一镜像与 cannforge 优化方向补齐
type: F
author: guoyork
author_email: yongkang_guo@pku.edu.cn
modules:
- containers/cannbench
- library/operators
- src/corsi/adapters/benchmarks/cannbench
files:
- containers/cannbench/Dockerfile
- containers/cannbench/compose.yaml
- containers/cannbench/entrypoint.sh
- containers/cannbench/agent.sh
- containers/cannbench/agent_dispatch.sh
- library/operators/optimize/cannforge_delivery.mjs
- library/operators/optimize/cannforge_guidance.mjs
- examples/cannbench_operator/cannbench_product.py
designs: []
design_note: 用户明确要求建立挂载代码并运行完整链路的镜像，同时核对原 cannforge 优化方向覆盖；在已确认的交付式调优链路上补充部署和指引，不改变 Kernel 六步契约。
---

# CANNBench 统一镜像与 cannforge 优化方向补齐

## 与既有实现的关系

本记录承接 F_20261109_1222_cannforge-product-loop 的宿主组件验收，新增统一镜像与完整 CLI 验收。旧宿主/Docker Agent 路径保留，官方评分继续遵循 S_16，产物职责与新 local 执行约束见 S_17。

新增 execution=local：复用同一个 createWorkswarmAdapter，关闭 DockerRuntime，不再在容器中启动 Docker。平台为 root，Agent 为 UID 10001。通过 env -i 清空平台继承环境，模型配置从只读宿主挂载复制到容器临时 Agent home；验证机密码不传给 Agent。运行根目录可遍历，runs 子目录 0700，临时交付目录按轮次 chown；Agent 不可读取平台根进程环境。启动前实际验证 UID 和环境隔离，不只凭配置声称隔离。

镜像固定 rsi-cannbench 基础摘要与 Paramiko 相关依赖版本，挂载平台 src/library/config、RSIagent src/kb/node_modules/package.json、skills、框架 examples，均只读；任务数据在 root 私有目录，仅选中规格副本进入 Agent 工作区。Linux 命名卷存储快照和归档。没有 Docker socket、NPU 设备或验证机 venv 挂载，正式评测仍通过 SSH 复用既有验证机环境。

## 优化方向审计与补齐

旧交付入口已挂全部知识卡，但仅以泛化指示选择改进，没有完整映射原提示词的方向要求。本次从原 perf-ladder.md 候选空间读取十类正文，明确框架路由、输入分类、资源预算及覆盖推广，并保留八类补充机制和 ArgMax 静态语义。

本机实际卡片审计为 10 类主方向、10 张必需相关卡片、8 类补充全部存在，记录在 local_runs/cannforge-guidance-audit.json，含卡片 SHA-256。指引与知识卡内容加入后端身份摘要；缺失卡片明确失败。

这是机制候选和资源可见性补齐，不是复制旧自测流程。编译探针、checker、性能对照与 KEEP/REVERT 仍属平台；旧实验 certified、完整 profiler 与逐例历史数据未自动迁移，当前公开反馈主要是评分。不得把缺失证据用提示词编造。

## 运行验证

- 镜像名：corsi-cannbench-runtime:local，Compose 配置与用法见 containers/cannbench/README.md。
- 权限预检：UID 10001，grading_secret_present=false、platform_env_readable=false。
- 短模型请求在最终权限配置下返回 READY，证明 Agent home 日志写入及模型配置读取可用；没有调用工具或 NPU。
- 最终镜像内相关回归 55 passed（92.82 秒），包含方向覆盖、实际降权 local 桥与产物收集、源码产物状态机和旧评分接入；Windows 子集 14 passed、1 POSIX skipped。
- 首次完整 CLI 的基线与 Train 正常，但 Mutate 因只读挂载自动创建的 home 父目录不可写而失败，记录在命名卷的 exp-container-real-20261109-01。修复为镜像预建独立 home 并复制模型配置，宿主配置仍只读。
- 最小 capabilities 下 install 的 chown/chmod 次序会触发权限错误；运行时改为复制、chmod 后再 chown，不扩大到 FOWNER。
- 修复后完整 CLI 运行名 exp-container-real-20261109-02，基线 20/20、score=56.82853262628517，Train 20/20、score=56.99374137311705，进程列表确认真实 Workswarm 为独立用户。该次运行的交付收集失败，原因和修复如下。

该第二次运行的真实 Agent 正常交付了常量折叠方案，但 Node 导入阶段因为预创建目标目录与 errorOnExist 冲突而失败，不能记为完整链路通过。新增不调用模型/NPU、实际执行 local 桥的回归，先复现 EEXIST，再验证修复。进一步定位跨 UID 文件复制的 EPERM，收集动作改为通过同一个降权 wrapper 在文件所属 UID 下执行 copytree，平台再按 Surface 校验字节；没有扩大 capabilities。该完整分支回归已通过。

第二次 Agent 在交付说明里还报告了 CPU 数值采样，虽不作为正式评分依据，但不符合用户“只交付”的目标。本次进一步明确禁止 CPU/Numpy/Torch 仿真、生成样本和前后采样比较，全部验证交给平台。第三次真实 CLI 运行名为 exp-container-real-20261109-03。

第三次完整 CLI 于 2026-11-09 15:26（Asia/Singapore）完成，真实 Workswarm 交付、源码收集、Guardrail、远端官方 Gate、拒绝与最终导出全部通过。基线 score=56.62116549710501，Train=56.7769036969208；同轮父本 Gate=56.807873856102134，候选 Gate=56.987016194943706，均正确。候选官方 final 报告为 20/20，性能结果完整，复用指定 venv（torch 2.10.0+cpu、torch_npu 2.10.0.post4），设备 npu:6。相对评分增益 0.003153477267875769，低于 0.015 门槛，终态 rejected_gate，最终版本保留父本。不能将本次单轮评分差异解读为稳定性能收益。

本地证据：local_runs/container-e2e-03-result.json、container-e2e-03-archive.jsonl、container-e2e-03-candidate-grading.json、container-e2e-03-selected/；完整实验保存在 corsi-cannbench_runs 命名卷。独立逐字节核对最终导出 17 个 project 文件均匹配父本快照，selected_version 等于终态 parent.snapshot_id。结果中的 stopped/attempt_limit 表示配置的一轮结束，实际尝试终态为 rejected_gate，并非 Mutate 失败。

本次新镜像及执行路径不需要前次被自动审批拒绝的 Docker socket。没有提交代码、推送镜像或运行格式化/静态检查。
