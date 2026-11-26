# CANNBench 完整链路运行镜像

## 核内微探针执行镜像

核内最小探针和消融工程由平台在**验证机**的独立容器中执行，不在编码 Agent 容器中执行。管理员需在验证机准备与 950DT/驱动匹配、包含 CANN 编译工具链、CMake、Python3 和 torch_npu 的开发镜像。默认标签为 `corsi-cannbench-probe:local`，可通过 profiling policy 的 `experiment_image` 指定已安装镜像；探针不会自动拉取或安装镜像。

可使用本目录 `probe.Dockerfile`，以验证机已有的获准开发镜像为 `BASE_IMAGE` 构建该标签。基础镜像必须包含 `/usr/local/Ascend/ascend-toolkit/set_env.sh`。平台固定映射所选 `/dev/davinciN`、必要管理设备及只读 driver；以 UID 10001 执行，关闭网络、禁用 capabilities、限制内存/CPU/进程数，只开放本次源码和结果目录。平台现有 SSH 与评分锁负责调度；不向探针挂载服务器数据、凭据或 Docker socket。缺少镜像、Docker、设备权限或 SDK 时，接口返回 `NO_VERDICT` 和不可用原因，不退回宿主直接执行。

镜像：`corsi-cannbench-runtime:local`。平台和通用产物 WorkSwarm Agent 在同一镜像内运行：平台以 root 管理归档和 SSH 评分，Agent 以 UID 10001 交付源码。无需嵌套 Docker，也不挂 Docker socket。正式编译、精度和 NPU 性能评测仍使用 verifier.example.invalid 的既有 venv。

## 挂载与权限

Compose 只读挂载平台源码、官方用例和准备好的 950DT 知识包。Diagnose 和 Optimize 使用通用产物算子，各自启动 UID 10001 的独立 WorkSwarm 会话。任务文件和完整知识包冻结到只读 context。平台在私有目录读取 `config.yaml` 及 `.env`，启动时复制到容器内 Agent home。验证机密码留在平台环境。知识准备见[资源说明](../../examples/cannbench_operator/RESOURCES.md)。

运行归档在 Linux 命名卷 `corsi-cannbench_runs`，避免 Windows bind mount 的快照硬链接和权限问题。平台 runs 目录为 0700；临时交付目录按轮次交给 Agent。Agent 启动 wrapper 使用独立 UID 并清空继承环境，再加载自己的模型配置。启动前探测 UID、验证机密码是否被继承、平台进程环境是否可读；不通过则不启动 Agent。

镜像仅保留平台必需的 CHOWN/DAC_OVERRIDE/SETUID/SETGID/KILL capabilities，启用 no-new-privileges；Agent 降权后不保留这些权限。这是正常任务的权限分离，不是任意恶意内核的强隔离保证。

## 实验配置与恢复

初始产物为 `INITIAL_PROJECT` 指定的源码 tar.gz（不是 wheel），选题由 OPERATOR 指定；MAX_ATTEMPTS、AGENT_TIMEOUT、AGENT_MODEL 控制调优。DIAGNOSIS_MODEL 省略时继承 AGENT_MODEL，DIAGNOSIS_TIMEOUT 默认 1800 秒；诊断和实现始终为独立会话。RUN_NAME 每次新实验用新名字；保留相同名字用于恢复，不能覆盖已有运行。已有单 Agent 运行不迁移为双 Agent。

实验结果保存在 Docker 命名卷中。在容器内，`/work/runs/<RUN_NAME>` 保存该实验的记录，`/work/runs/<RUN_NAME>-selected` 保存最终选中的算子源码。恢复时使用原来的命名卷、实验名、镜像、代码、知识卡和模型配置。

要从单个算子的准备和评分开始，请看[基础算子案例](../../examples/cannbench_operator/README.md)。

## 优化方向与旧 cannforge 的对应

新任务使用筛选后的 `ROUTING.md` 与 `ascendc-perf-optimize`；允许完整算法/数据流重构，优先选择全量官方综合分预期收益最大的方向。必需资源缺失时明确失败。

| 原版内容 | 新入口 |
|---|---|
| 数据流/中间结果、GM 搬运、布局/片上存储 | 保留原十类正文与相关知识卡 |
| 流水同步、多核调度、Vector、Cube 混合 | 保留 |
| 数值路径、资源权衡、shape 特化/端到端开销 | 保留 |
| L2、host 预计算、持久化调度、边界分流 | 保留补充方向，要求读 optimization-sources.md |
| spill、原地复用、局部聚合/原子、稀疏加载 | 保留补充方向 |
| dtype/shape/layout 分类、覆盖推广与资源预算 | 已加入任务要求 |
| 多后端框架选型 | 已移除；仅 Ascend C 的 Vector/Regbase、Cube 与适用 SIMT 路线 |
| ArgMax 的索引、tie/NaN、对齐等专属语义 | 保留静态核对要求 |
| 编译探针、公开用例及 A/B | Agent 提交受管请求，平台执行并返回回执；KEEP/REVERT 归平台 |
| M0～M5、双 Agent 架构交接 | 不复刻旧协议，采用通用诊断/实施两阶段，外层 Kernel 管理迭代 |
| 逐例结果与编译错误 | 专用 benchmark 显式发布公开投影，随 Train 和后续经验消费；旧 certified 与完整流水 profiler 未迁移 |

因此，“方向可见性”与“已有测量证据”分开：机制候选和知识资源已补齐，动态测量由平台产生，尚未接入的细粒度反馈不能靠提示词补造。

外部编码 Agent Token 暂未进入 Kernel 账本，平台 usage 只覆盖已接入的模型调用（包括启用的经验模型），不代表外部 Agent 的总费用；本入口使用尝试次数和时间上限控制运行。

## 每轮经验与下一轮读取

启用 `CORSI_EXPERIENCE_ENABLED=1` 后，使用现有模型配置的默认模型，在每轮终态后通过平台 ModelCalls 生成短经验，独立记录用量。设为 `0` 可保持旧六步行为。经验模型没有文件/构建/评分工具，失败时记录结构化事实摘要，原评分和接纳决定不变。

同一实验目录下 `experience/history.jsonl`、`experience/HISTORY.md` 汇总全部轮次，包括被拒绝、失败和无变更；原始依据保存在 `experience/attempt-N-input.json`，正式记录是 Archive 的 `experience_recorded`。恢复不会重复条目，历史文件丢失可从归档重建。所有文件均位于既有 runs 命名卷。

通用 Agent 通过受管上下文获得公开历史和经验摘要；实施阶段同时获得诊断报告。默认不提供旧专用 query_history 工具。历史不放在源码快照中，拒绝候选后仍可用于后续探索。当前范围为同一运行，不自动合并其他实验。

其他 benchmark 可在 Recipe 顶层配置同一能力：

```yaml
experience:
  operator:
    use: model_summary # 或 facts_only（不需要 model）
  timeout: 60
  model:
    provider: OpenAI
    model_name: your-model
    client:
      module: corsi.substrate.metering.model_client
      name: AgentCoreClient
      config:
        model: your-model
        client_provider: OpenAI
        api_base: https://your-provider.example/v1
        api_key_env: EXPERIENCE_API_KEY
```

通用 Diagnose/Optimize 适配器通过 `ctx.experiences` 消费历史；自定义适配器需要显式使用该字段。CANNBench CLI 也接受 `--experience-config` 指向上述 experience 内容的 YAML 文件。

## 已执行的真实完整链路

2026-11-09，镜像 `corsi-cannbench-runtime:local` 运行完整 CLI，选取 `level1/exp`，真实 Workswarm 交付源码后由 verifier.example.invalid 的既有 venv 自动编译、校验和测量。父本 Gate 分数 56.8078738561，候选 56.9870161949，候选 20/20 正确；评分增益约 0.315%，低于默认 1.5% 门槛，因此终态 `rejected_gate` 并导出原父本。最终导出 17 个源码项目文件已逐字节核对。

实验名 `exp-container-real-20261109-03`，完整归档在命名卷 `corsi-cannbench_runs`。宿主结果为 `local_runs/container-e2e-03-result.json`，官方候选报告为 `local_runs/container-e2e-03-candidate-grading.json`。最终镜像相关回归 55 项通过。此次证明单轮全链路运行，不代表已获得达到门槛的性能改进。

## 本地私有配置

复制 examples/cannbench_operator/grading.ssh.example.yaml 为被忽略的 grading.ssh.local.yaml，按本机部署填写连接参数，并将 GRADING_CONFIG 指向该文件。将 containers/cannbench/.env.example 复制为被忽略的 .env 后填写本地挂载路径；示例只有占位值。

验证机账号、认证材料和模型 API key 只保存在本地凭据存储或被忽略的配置中，不写入源码、镜像、受管文档或提交信息。Windows 可用 Export-Clixml 保存 PSCredential，由当前用户加密；按现有平台 password_env 接口在启动时注入。模型配置继续从本地只读挂载。

默认诊断时限30分钟、实现时限40分钟。独立核内探针仍须部署匹配950DT的隔离SDK环境；当前真实试跑尚未验证该沙箱的NPU初始化成功，失败明确返回NO_VERDICT，不降低隔离权限。
