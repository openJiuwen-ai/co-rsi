---
id: F_20261125_1939_corsi_run_views
title: CO-RSI 运行视图与终端进度实施
type: F
author: zhangzhongteng
author_email: zhangzhongteng1@huawei.com
modules: [src/corsi/views, src/corsi/run, plugins/rsi-lab]
files: [src/corsi/views/live.py, src/corsi/views/records.py, src/corsi/run/terminal_progress.py, plugins/rsi-lab/frontend/dist/app.js, tests/integration/cli/test_run_views_pty.py]
designs: [D-20261125-1923-corsi-run-views]
---

# CO-RSI 运行视图与终端进度实施

候选为 `feat/run-views` 上基于 `e43b35d9` 的工作树。运行数量归属及终端契约见 [CLI 规约](../specs/corsi/S_12_unified-cli.md#运行进度)。

现有 Report 实现集中到 `corsi.views`，保留原命令和导入。终端消费 `RunEvents` 的两类游标，RSI Lab 的独立部署保留原事件分页协议，随包交付共享标准库投影。CANNBench 可在原镜像挂载该投影。实验发布继续通过现有显式入口写入派生报告。只读评测数量依赖连续 plan/item，正式 report 有独立校验引用，镜像缺个别 item 时仍可显示经验证的正式数量。

## 验证与复查

- 真实 Recipe CLI 以八道不同验证题和慢评分替身执行。PTY 显示 0/8 和逐题更新，在 3/8 强制终止，清除观察分段后 RSI Lab 详情仍为 3/8，恢复从 3/8 到 8/8 后再显示编排结束。TTY 输出只含阶段与数量，JSON stdout 可独立解析。详情读取与 `corsi report` 前后逐文件哈希相同。重复采样由独立测试覆盖。八题场景可用 `uv run pytest tests/integration/cli/test_run_views_pty.py` 复现，最终用例 1 项通过。
- 同一份真实详情路由夹具分别交给基线和候选的 dist。无头 Chrome 默认尺寸下，两份截图 SHA-256 同为 `d46597817323830087ad998a36c79f59dfce0b9c93e5fdd65000b228427653ab`。浏览器同时比对节点边界、阶段、Worker、时间线、分数、控制控件、日志和同步时间。另有正式 8/8 的评测标签截图。截图和 PTY 原始记录位于 `/private/tmp/corsi-run-views-baseline`。
- 定向 Python 套件 230 项通过，1 项因未挂载 FlashRSI 跳过，基线已失败的 Scope 用例单独排除。前端 Node 14 项通过。目标用例覆盖配置入口与本地模型替身、直接 Recipe、显式 evaluate、resume、只读报告与兼容导入。配置入口与仓外 wheel 模型替身集成共 11 项通过，其中仓外装配与运行恢复 2 项。独立部署包以 `python -S` 从随附模块读取 8/8。已有 Docker 镜像以只读挂载实测 CANNBench 投影，正式 8/8 可读。完整 RSI Lab Docker adoption 用例在启动校验时因夹具缺少 schema v3 被拒。基线插件 Scope 测试已有 `instruction` 与 `instructions` 差异。
- 独立主审首轮指出 TTY 日志交错、阶段顺序、正式与观察隔离、提交报告计数、阶段去重与容器加载兼容性。返修后只读复查了上述路径及对应证据。验证使用独立运行环境和替身，未调用真实模型。


## 题量及裁决返修

阶段投影关联正式评测、算子产物及轮次终态。终端显示父本、候选、评测划分、提交成绩及裁决理由。训练采样与训练试跑使用不同标题。已评题数只累计完成全部采样且每次均有效评分的题目。有效零分计入有效采样，失败另计。正式报告和持久明细经同一计数器解释，保留已有插件字段及页面布局。

`tests/integration/cli/test_run_views_pty.py` 验证单次采样在 3/8 中断恢复，以及三次采样在已评 2/8 题、有效采样 9/24、失败 1 时中断。恢复后两端均为已评 7/8 题、有效采样 23/24、失败 1，正式报告提交前后口径一致。真实 CLI 默认编排在同一轮输出父本与候选评测，各自关联版本与划分，准入行列出对应版本、成绩及提交理由。返修证据目录为 `/private/tmp/corsi-run-views-repair-final.SyFQvz`。
