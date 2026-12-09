# CPU训练配套

比赛仍是独立JS沙箱；训练发生在优化Worker里，使用Python、CPU PyTorch和Node。训练方式由agent决定，允许自行编写训练器；以下是可选的完整模仿学习起点，不是指定算法。

从任务工作区执行（python应选择已安装torch的运行环境解释器，默认运行镜像为/opt/corsi-env/bin/python）：

```sh
python context/learning.py collect --policy agents/collector/policy.js --role collector --episodes 2 --output "$TMPDIR/tank-samples-unique"
python context/learning.py fit --data "$TMPDIR/tank-samples-unique/dataset.json" --epochs 30 --output "$TMPDIR/tank-model-unique"
cp "$TMPDIR/tank-model-unique/policy.js" agents/collector/policy.js
cp "$TMPDIR/tank-model-unique/report.json" agents/collector/training-report.json
cp "$TMPDIR/tank-model-unique/weights.json" agents/collector/weights.json
```

目录应使用本轮唯一名称，已有训练产物不会覆盖。每个私有 Worker 的 `TMPDIR` 都是本轮独占的。模型可把导出的策略源码交给 `benchmark_practice` 进行验证。collect通过平台私有自测API使用冻结对手，默认使用随机训练种子、轮换座位，只返回自己的实际观察、动作与终局摘要，不提供其他策略或全知回放。只用该角色实际收到的观察和动作形成dataset，缓存该玩家已收到的map。未见敌人不补入特征，拒绝缺失终局或教师故障数据。不要用Validation/Test固定种子101或1009调参。

fit示例用PyTorch训练tanh隐藏层网络，预测教师命令包；JS中使用同一特征提取函数和训练后权重进行行动选择。它输出policy.js、weights.json和report.json，包含数据、教师与导出摘要、实际损失、参数变化。--hidden、--lr、--batch-size、--epochs可调。--checkpoint weights.json提供相同特征/动作词表的权重热启动，需保持hidden相同，优化器重新初始化。

示例特征和动作词表可能限制策略表现，训练损失下降不证明胜率提高。可以自行改用强化学习、蒸馏、神经进化或其他训练法，自主设计表征和动作。不得伪造训练或对局结果。提交自己的可复现训练脚本或命令、必要参数、简洁报告，导出的权重必须实际被policy.js调用；推理不能读weights.json。训练数据和临时回放留在练习目录，避免提交大型数据。

默认采样2局、每局300拍；单命令上限32局/1200拍和500训练epoch，CPU线程1..4，均受Worker总期限约束。自定义训练也要控制资源，留出真实策略验证时间。
