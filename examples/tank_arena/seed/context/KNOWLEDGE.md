Read `context/GAME_API.md` and `context/game.json` for the shared policy and testing interface.

# 本地四人坦克
目标是在固定父本对手和轮换座位下改进自己角色的策略。运行规则见 RULES.md，完整状态转移在只读 engine.py。
每席是独立 JavaScript 脚本，入口 function act(observation)，同步返回普通 JSON 对象。
只修改自己的 agents/<role>/**；对局入口仍为 policy.js。可保留自己的训练脚本、权重和简洁证据，不能修改其他角色。比赛策略没有模块、Node API、文件、网络或系统时钟，权重须内嵌JS。
全局变量跨本局调用保留。map 只在首拍或地形变化后出现，需要缓存。
四人自由混战，无队友。看不到的对手不能从 board 推断位置；board 只公开分数、命和存活。
Train/Validation/Test 种子不同；每轮父子使用同一地图种子和四种座位。
默认 Gate 先最小化本人 faults，再最小化 rank，再最大化 score。
模型用 benchmark_practice 练习，训练器用共享 Python 客户端。人工导出后仍可运行 context/probe.py。练习结果用于调试。

每轮优化由新Agent进程完成，不复用连续对话。只能看到自己的策略与训练文件；其他角色源码和历史不可见。对手由平台私有自测服务持有，probe返回自己的观察、动作和成绩，不返回全知回放或他人的对战日志。可以使用自己观察中合法可见的对手信息，不能绕过隔离寻找对手文件。
提示词提供只读的个人history目录，包含以往成功/失败尝试、自己的自测与训练证据，以及上一轮正式反馈。候选未晋升也保留记录，但本轮WORKSPACE始终是框架选中的父本。临时数据请使用TMPDIR或提示词中的私有scratch目录，不能假定共享/tmp可用。所有子任务须在交付前结束，平台会回收本轮进程及临时目录。

四个角色ID仅为兼容标识，当前研究方向由 objectives/<role>.md 决定：hunter规则、collector训练神经网络、guardian搜索、tactician期望收益。不要沿用ID字面含义限制行为。
优化环境支持CPU PyTorch；神经网络采样/训练/导出参考 LEARNING.md，可以自主更换方法。临时大文件使用独立练习目录，只将需要交付的训练代码和简洁证据保存在自己的角色目录。最终回复写明提案、实际修改、实际验证及尚未完成部分，不把计划当作完成。
