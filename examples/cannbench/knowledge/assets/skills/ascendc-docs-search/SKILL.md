---
name: ascendc-docs-search
description: 为 Ascend950DT 查询准确 Ascend C API、版本与工程接口，先查已筛选知识卡，再查平台提供的匹配版本文档。
---
# 950DT API 检索

1. 用资源根的 `knowledge_query.py` 按准确 API 标识搜索，阅读全文并核对 sources、platforms、版本和参数变体。
2. 在平台实际提供的 SDK 文档/头文件中核对完整声明；不假定编码容器有 `$ASC_DEVKIT_DIR`。
3. 同名 API 有多个数字后缀变体时逐项核对，不能以第一个命中代替实际调用签名。
4. 平台只确认 950 系列而没有 DT/SDK 证据时，区分机制参考与待验证实现。没有匹配资料则在 DELIVERY.md 明示缺口。

资料不预设 A3、CANN 8.5 或 950PR。不要为查资料安装依赖、SSH 到验证机或运行编译探针。只读知识检索允许执行。
