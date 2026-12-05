---
name: corsi-dev
description: 在 CO-RSI 实现已确认的功能、修复或重构，验证受影响的行为并同步文档。
---

# corsi-dev

从实际调用入口找到所属模块和直接消费者。按路径读取适用的 AGENTS.md，从[模块地图](../../agent-docs/README.md)定位 Design 和 Spec，核对职责、失败条件和副作用。修复故障时，若同一现象有多个可能原因，先用能区分这些原因的证据核实根因。开发和检视共用[仓库源码规范](../../../AGENTS.md#4-代码风格与命名)；修改 Harness 时另读[模块规范](../../../src/corsi/agents/AGENTS.md)。

```text
定位契约和调用方 → 在所属模块实现 → 从受影响入口验证
                                      ├─ 恢复已有保证 → 核实现有说明仍准确
                                      └─ 已确认的保证变化 → 同步 Spec 和受影响的使用说明
```

- 实现中遇到尚待决定的职责、行为或兼容取舍，向 [corsi-design](../corsi-design/SKILL.md) 交代具体场景和选项。
- 依据[全仓测试规范](../../../docs/testing.md)，按 [corsi-test](../corsi-test/SKILL.md) 检查现有断言能否捕获目标错误，补足缺口并运行受影响的用例。
- 由开发者同步本次变更影响的文档。机制或职责变化时修订模块 Design，确认的对外保证变化时修订 Spec，用户操作变化时更新对应指南。写作与事实核查见 [corsi-doc-writing](../corsi-doc-writing/SKILL.md)。

交付时说明实际行为、契约影响、验证结果和仍待核实之处。
