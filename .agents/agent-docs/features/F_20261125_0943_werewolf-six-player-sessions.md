---
id: F_20261125_0943_werewolf-six-player-sessions
title: 狼人杀六人守卫局与三框架玩家连续会话
type: F
author: guoyork
author_email: yongkang_guo@pku.edu.cn
modules: [examples/werewolf_arena, src/corsi/agents, src/corsi/adapters/workers]
files: [examples/werewolf_arena, src/corsi/agents/miniagent/conversation.py, src/corsi/agents/miniagent/__init__.py, src/corsi/agents/miniagent/resources/runtime/agent.py, src/corsi/agents/codex/conversation.py, src/corsi/adapters/workers/native_edit.py, src/corsi/adapters/workers/continuous_session/drivers/jiuwenswarm.py, tests/integration/test_werewolf_six.py, tests/integration/test_werewolf_sessions.py, tests/agents/miniagent/test_conversation.py, tests/agents/codex/test_conversation.py]
designs: [D-20261123-1607-werewolf-harness]
design_note: 用户明确要求直接开发，并将目标改为每位玩家整局同一session，游玩与修改Harness的agent隔离，阵容改为三框架各两人并以守卫替换女巫。部分替代旧八席设计，不伪造新设计批准。
---

# 狼人杀六人守卫局与三框架玩家连续会话

## 问题与结果

旧玩家每次决策都独立调用后端，仅靠任务记忆传递上下文。现在每位玩家一局内维护同一连续会话；阵容改为2 Jiuwen、2 Mini、2 Codex，每个框架分别有证据推理与策略规划方向。角色为2狼、1预言家、1守卫、2村民；守卫可自守、不连守。

任务规则、角色、提示与方向仍位于task文件；通用群体编排未引入狼人杀分支。新Recipe默认4路rollout、6路优化，每阵容6局轮转，最多每轮42局，相对原最多72局减少约42%的评估局数。这不等价于已测得实网提速。

## 会话及角色边界

Jiuwen复用平台原生连续驱动，显式空工具文本profile和玩家指令，验证同一session ID和消息数增长。默认优化驱动指令与工具保持不变；未显式配置instructions时不把新增默认键写入既有绑定。

Mini在内置原生运行时接续完整user/assistant消息，生成独立session ID，失败、取消和关闭后拒绝派发。默认无历史的Mini调用行为不变，连续文本模式不能启用文件工具或Responses。

Codex使用平台已有Python core的原生History/Client缓存，按玩家采用独立模块命名空间，文本profile不注册工具处理器；close释放原生资源与缓存。此实现不是桌面Codex聊天或独立Codex CLI。原生会话连续不承诺固定PID：Jiuwen/Mini仍可能逐次启动进程续接，未完成跨三框架的固定进程优化。

所有Player在arena的finally中关闭。优化Worker与玩家不共享session ID、缓存或工作目录。Codex优化器使用独立原生调用，可提交完整中间文件；游戏玩家没有文件编辑工具。本地probe仅输出去除传输证据的训练记录，临时会话树在返回优化器前删除，不输出replay路径。此处验证逻辑会话隔离，不将普通目录分离宣称为独立OS沙箱。

## 验证

基线为a46122a8及本次未提交工作区，保留其他任务已有改动。没有运行格式化或静态检查，没有提交代码。

- Mini原生本地HTTP替身：同一玩家连续请求含前文与上一答案，另一玩家无私有内容，关闭后拒绝调用；取消后不换session。定向测试通过。
- Codex原生Responses替身：同一History缓存续接、另一玩家隔离、请求无工具、关闭后拒绝调用。通过。
- Jiuwen固定原生后端：两次调用同一session ID，原生消息数增加，第二玩家不包含第一玩家私有信息，无文件工具、无优化器系统指令。与Codex/六人规则合计一次5项通过，211.18秒；没有付费模型请求。
- 狼人杀规则、通用群体与插件回归第一次28项通过、1项失败；失败原因是旧训练回放硬编码两后端，改为按任务声明核对。修复后定向8项通过，含18局preview、晋升拒绝及恢复、中间产物和Mini会话；不把初次失败记为通过。
- 最终六人规则、等权评分、probe清理/信息隔离、Jiuwen驱动回归与狼人杀插件预览39项通过，7项非本任务测试未执行；RSI Lab前端现有11项通过。
- 新增Codex优化器使用固定模型目录中有apply_patch能力的gpt-5.2配置及本地Responses替身，原生工具实际修改harness.json，独立调用返回，1项通过。此前未知目录模型gpt-5.1未写入文件，未把其finished状态当成修改成功。工具能力和模型/接口兼容性在实跑前仍须核对。

验证容器限制1CPU、2GiB，复用已有镜像与pytest依赖。测试仅使用本地替身和规则预览，正式实验继续停止。

## 迁移和遗留

新评分/运行身份为werewolf-balanced-v2和werewolf-six-guard-session-v2，任务内容标识为v2。旧八人归档和冻结源码不改，新规则必须新目录。源码保留显式旧八人角色输入的裁判回归，不把六人分数与旧八人分数混用。

已更新任务Recipe、CLI、启动脚本、案例前端、README、正式支持说明与S_23/S_15。轮转人数与阵营权重由任务配置计算。RSI Lab保持Harness分类。

尚未验证当前真实模型服务的Responses兼容性、三个框架实网延迟和8GiB下完整正式实验峰值；不宣称胜率提升或固定进程加速。没有新开正式实验。前端本次未做浏览器视觉验收。未做独立人工检视或用户验收。
2026-11-25后续官方Codex兼容集成已替代本文的Python-core接入方式；当前契约见S_23_werewolf-arena，实际实施与验证续记F_20261125_1031_shared-rollouts-incremental-context，不将本文旧实网/本地证据外推到新SDK。
