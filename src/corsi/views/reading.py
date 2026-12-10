# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Human-facing projections over immutable experiment facts and snapshots."""

import difflib
import json
import re

from corsi.run.native_methods import completed as completed_search
from corsi.views.metrics import formatted_scores
from corsi.views.publication import _number, clean, md

STATUS = {
    "promoted": "接受，成为当前版本",
    "rejected_gate": "拒绝，未通过验证",
    "rejected_filter": "拒绝，未通过资源检查",
    "evaluated": "已完成训练评估",
    "no_change": "没有修改",
    "failed": "执行失败",
    "pending": "尚未结束",
    "aborted": "已中止",
    "admitted": "已加入候选池",
    "updated": "已更新当前版本",
}
GROUPS = {
    "worker_diagnose": "问题诊断",
    "worker_optimize": "资源修改",
    "worker_filter": "候选审查",
    "train": "训练试跑",
    "val": "验证（含基线）",
    "test": "最终评测",
    "unclassified": "暂未归类",
}
STOP_REASONS = {
    "budget_exhausted": "预算或用量保护触发",
    "cancelled": "已取消",
    "deadline": "运行期限已到",
    "attempt_limit": "候选次数已用完",
    "evaluation_only": "独立评测结束",
    "epoch_limit": "配置的训练遍历已结束",
    "metric_budget": "算法评测预算已用完",
    "stream_finished": "训练任务流已结束",
    "max_steps": "算法步数已用完",
    "target_score": "达到目标分数",
    "candidate_failures": "全部候选调用失败，未交付最终版本",
}


def execution_artifact_manifests(archive, record_id):
    """Return the manifests cited by one committed record for a trusted reader."""
    record = archive.get(record_id)
    if record is None:
        raise ValueError("Unknown archive record")
    manifests = []
    for ref in record["event"].get("artifacts", ()):
        path = ref["path"]
        if path.startswith("execution-artifacts/") and path.endswith("/manifest.json"):
            manifests.append(json.loads(archive.read_artifact_range(record_id, path)))
    return manifests


def decision_reason(reason):
    if reason == "No actual diff":
        return "没有产生实际文件修改"
    if str(reason).startswith("quality_ok="):
        return "未满足候选验收条件" if "False" in reason else "满足候选验收条件"
    return md(reason)


def condition(config):
    if config.get("transfer_from"):
        return "冻结迁移"
    if config["loop"]["max_attempts"] == 0:
        return "基线（未演进）"
    method = (config.get("evolution") or {}).get("strategy")
    return method.upper() + " 演进" if method in ("gepa", "ace", "opro", "ahe", "dgm", "hyperagents") else "组件演进"


def benchmark_name(config):
    binding = config.get("benchmark") or {}
    name = binding.get("use") or binding.get("name") or "Benchmark"
    variant = binding.get("variant")
    return f"{name} / {variant}" if variant else name


def benchmark_counts(report):
    counts = (report or {}).get("task_counts")
    return {role: counts.get(role, 0) if counts is not None else "—" for role in ("train", "val", "test")}


def score(evaluation, *, details=False):
    values = formatted_scores(evaluation, details=details)
    return " / ".join(f"{md(item['label'])}={md(item['value'])}" for item in values.values()) or "暂无完整成绩"


def stage_label(evaluation):
    role = evaluation.get("split")
    if role == "test":
        return "最终评测（Test）"
    if role == "train":
        return "训练试跑（Train）"
    identity = evaluation.get("evaluation_id", "")
    if role == "val" and "selection-dev" in identity:
        return "演进后选优（Validation）"
    if role == "val" and identity == "baseline":
        return "初始验证（Validation）"
    attempt = re.search(r"attempt-(\d+)", identity)
    prefix = f"第{int(attempt[1]) + 1}次尝试：" if attempt else ""
    who = "父本验证" if "parent" in identity else "候选验证"
    return prefix + who + "（Validation）" if role == "val" else str(role)


def overview(
    config,
    facts,
    final,
    state,
    attempts,
    evolution,
    recent,
    *,
    failure=None,
    pool=(),
    has_changes=True,
    usage_context=None,
    composition=None,
):
    usage = facts.get("usage", {})
    billing = usage_context if usage_context is not None else usage
    counts = benchmark_counts(facts)
    evolving = config["loop"]["max_attempts"] > 0
    if recent and recent.get("outcome") == "failed":
        state = "本次执行失败"
    elif final:
        state = "优化达到总时限，Sealed 已完成" if facts.get("reason") == "deadline" else "已完成"
    elif recent and recent.get("outcome") == "started" and not facts.get("reason"):
        state = {"prepare": "数据准备中", "init": "初始化中", "run": "运行中"}.get(recent.get("stage"), "运行中")
    elif completed_search(facts, config):
        state = "已结束，暂无完整最终成绩"
    elif not facts and "无法" not in state:
        state = "已准备，尚未开始答题" if recent and recent.get("stage") == "prepare" else "尚未开始答题"
    elif facts.get("reason"):
        reason = (
            "用量记录不完整，保护停止"
            if facts["reason"] == "budget_exhausted" and billing.get("incomplete_usage")
            else STOP_REASONS.get(facts["reason"], md(facts["reason"]))
        )
        state = "提前停止（" + reason + "）"
    lines = [
        "<!-- corsi:experiment-summary:v1 -->",
        f"# {md(config['name'])}",
        "",
        f"**{condition(config)} · {md(benchmark_name(config))} · {state}**",
        "",
        "## 最终成绩",
        "",
        f"**{score(final) if final else '暂无完整最终成绩（不记为零分）'}**",
        "",
    ]
    if composition:
        modes = {"baseline": "初始基线", "evolution": "演进", "transfer": "冻结迁移"}
        data = {
            "flashrsi_fixed_v1": "历史固定分割",
            "local": "用户提供的切分",
            "local_manifest": "用户提供的固定清单",
            "swebench_lite_v1": "SWE-bench Lite 固定实例",
        }.get((config["benchmark"].get("config") or {}).get("source"), "数据由 Benchmark 准备")
        lines += [
            f"实验选择：{modes.get(composition.get('mode'), md(composition.get('mode')))}；"
            f"方法 {md(composition.get('method_id'))}；{data}。",
            "",
        ]
    backend = (config.get("agent") or {}).get("backend")
    if backend:
        target = f"答题 Harness：{md(backend)}"
        if evolving:
            from corsi.run.harness import effective_worker

            operators = config.get("orchestrator", {}).get("operators")
            selected_worker = effective_worker(backend, config["agent"].get("worker"), operators=operators)
            worker = "LLM" if selected_worker.get("kind") == "llm" else selected_worker["backend"]
            optimize = (operators or {}).get("optimize", {})
            if optimize.get("name") == "AHEAgenticMutator" or optimize.get("use") == "ahe_agentic_mutator":
                editor = optimize.get("config", {}).get("agent", {}).get("backend", "workswarm")
                target += f"；诊断 Worker：{md(worker)}；命令编辑器：{md(editor)}"
            else:
                target += f"；诊断／修改 Worker：{md(worker)}"
        lines += [target + "。", ""]
    if final:
        denominator = final.get("denominator", final.get("planned", "—"))
        lines += [
            f"正常完成 {final.get('valid', '—')}/{final.get('planned', '—')}；"
            f"失败计分 {final.get('failure_scored', 0)}；评分分母 {denominator}。",
            "正常完成表示可评分，不代表答对。失败题保留在分母中；单次分数变化不证明稳定收益。",
            "",
        ]
    elif recent and recent.get("outcome") == "failed":
        lines += ["本次调用已失败，不能当作仍在正常运行；已保存的部分记录继续保留。", ""]
    if failure:
        lines += ["**失败原因：" + md(failure) + "**", ""]
    if config.get("transfer_from"):
        lines += [
            "冻结来源：`" + md(config["transfer_from"]) + "`。迁入资源即本次根版本，目标没有继续演进。",
            "",
        ]
    elif evolving:
        if config.get("training") and isinstance(counts["train"], int) and counts["train"] > 0:
            training = config["training"]
            batches = (counts["train"] + training["batch_size"] - 1) // training["batch_size"]
            expected = batches * training["num_epochs"]
            completed = set()
            for evaluation in facts.get("evaluations", []):
                if evaluation.get("split") != "train" or not evaluation.get("complete"):
                    continue
                if evaluation.get("not_started"):
                    continue
                evaluation_id = evaluation.get("evaluation_id", "")
                if re.fullmatch(r"attempt-\d+:train", evaluation_id):
                    completed.add(evaluation_id)
            prefix = 0
            while f"attempt-{prefix}:train" in completed and prefix < expected:
                prefix += 1
            label = "已完成配置的全部 Train epoch" if prefix == expected else "Train 遍历尚未完成"
            lines += [
                f"训练计划 {training['num_epochs']} 个 epoch，每批最多 {training['batch_size']} 题；尾批保留。",
                f"已完成训练批次 {prefix}/{expected}，完整 epoch "
                f"{prefix // batches}/{training['num_epochs']}；{label}。",
                "",
            ]
        promoted = sum(a["status"] == "promoted" for a in attempts)
        method = (config.get("evolution") or {}).get("strategy")
        if method in ("gepa", "ace", "opro", "ahe", "dgm", "hyperagents"):
            legacy = config["evolution"].get("search", {})
            options = config.get("orchestrator", {}).get("config") or legacy
            lines += [
                f"算法：{method.upper()}；实际记录 {len(attempts)} 次候选操作。",
                "",
                "算法参数：`" + md(json.dumps(options, ensure_ascii=False, sort_keys=True)) + "`。",
                "",
            ]
        else:
            lines += [
                f"最多 {config['loop']['max_attempts']} 个候选，实际记录 {len(attempts)} 次，晋升 {promoted} 次。",
                "",
            ]
        if attempts:
            lines += ["| 尝试 | 结果 | 原因 |", "| --- | --- | --- |"]
            for index, a in enumerate(attempts):
                status = (
                    "未完成（运行已停止）"
                    if a["status"] == "pending" and facts.get("status") == "stopped"
                    else STATUS.get(a["status"], md(a["status"]))
                )
                lines += [f"| {index + 1} | {status} | {decision_reason(a['reason'])} |"]
            lines += [""]
    else:
        lines += ["本实验评测初始资源，没有运行演进。", ""]
    if has_changes:
        lines += ["[查看实际资源修改与来源](changes.md)", ""]
    lines += [
        "## 用量",
        "",
        f"累计已知请求 {_number(usage.get('known_calls'))}，Token {_number(usage.get('known_tokens'))}。",
    ]
    if evolution and evolution.get("model_identities"):
        lines += [
            "实际模型："
            + "；".join(
                ("答题" if m["purpose"] == "target_usage" else "诊断／修改") + " " + md(m["model"])
                for m in evolution["model_identities"]
            )
            + "。"
        ]
    if billing.get("deterministic_grading_records"):
        lines += [
            f"确定性评分 {billing['deterministic_grading_records']} 条，不调用模型；原始账本保留为未计量评分记录。"
        ]
    if billing.get("incomplete_usage") or billing.get("unknown_call_counts"):
        lines += ["**用量记录不完整，不能视为完整成本。**"]
    if billing.get("incomplete_cost"):
        lines += ["费用记录不完整，金额可能未知。"]
    definitions = (final or {}).get("conditions") or facts.get("benchmark") or {}
    primary = definitions.get("metrics", {}).get(definitions.get("primary_metric"))
    protocol = f"主指标为 {md(primary['label'])}。{md(primary['description'])}" if primary else "暂无已提交的指标声明。"
    benchmark = facts.get("benchmark") or {}
    condition_labels = (
        ("variant", "评测模式"),
        ("fixed_operator", "固定算子"),
        ("suite_policy", "用例策略"),
    )
    benchmark_conditions = [
        f"| {label} | {md(benchmark[key])} |" for key, label in condition_labels if key in benchmark
    ]
    lines += [
        "",
        "<details>",
        "<summary>配置、阶段记录与分项用量</summary>",
        "",
        f"已准备题量 {counts['train']}/{counts['val']}/{counts['test']}（训练／验证／最终评测）。",
        "",
        "| 项目 | 配置 |",
        "| --- | --- |",
        f"| Train / Validation / Test | {counts['train']} / {counts['val']} / {counts['test']} |",
        *pool,
        *benchmark_conditions,
        "",
        protocol,
        "",
        "| 阶段 | 正常完成／计划 | 执行失败 | 未开始 | 指标 |",
        "| --- | --- | --- | --- | --- |",
    ]
    for e in facts.get("evaluations", []):
        value = score(e, details=True) if e.get("complete") else "未完成，暂无成绩"
        lines += [
            f"| {stage_label(e)} | {e.get('valid', '—')}/{e.get('planned', '—')} | "
            f"{e.get('errors', e.get('failure_scored', 0))} | {e.get('not_started', 0)} | {value} |"
        ]
    if not facts.get("evaluations"):
        lines += ["| 尚未执行评测 | — | — | — | — |"]
    lines += [
        "",
        "最终成绩只取所选版本的 Test；初始验证、父本和候选 Validation 不能当作最终考试成绩。",
        "",
    ]
    if evolution:
        lines += ["| 阶段 | 已知请求 | 已知 Token |", "| --- | --- | --- |"]
        for name, value in evolution["cost_groups"].items():
            if any(value.get(k) for k in ("known_calls", "known_tokens", "incomplete_usage", "unknown_call_counts")):
                lines += [f"| {GROUPS.get(name, md(name))} | {value['known_calls']} | {value['known_tokens']} |"]
        lines += [
            "",
            "源演进的诊断、修改、候选审查、Train/Validation 与最终 Test 分开计量；"
            "历史基线的额外 Validation 用量也保留。",
        ]
    lines += ["", "[冻结配置](reports/experiment.yaml) · [公开报告 JSON](reports/report.json)"]
    if facts.get("evaluations"):
        lines += ["[全部评测指标 CSV](reports/evaluations.csv)"]
    if attempts:
        lines += ["[候选明细 CSV](reports/attempts.csv)"]
    if any(e.get("failures") for e in facts.get("evaluations", [])):
        lines += ["[失败题明细 CSV](reports/task-failures.csv)"]
    lines += [
        "",
        "</details>",
        "",
        "## 排查与复现",
        "",
        "- logs/prepare.log、init.log、run.log：各阶段进度与异常；更底层诊断见 run/logs/runtime.log。",
        "- input/、run/：固定输入、快照、用量和恢复档案，勿移动或修改。",
        "- 本页可用 `corsi report --refresh --output 本目录` 离线刷新，不运行模型。",
        "",
    ]
    return "\n".join(lines)


def console(result):
    from pathlib import Path

    from corsi.views.publication import execution_config, metadata

    try:
        config = clean(execution_config(metadata(Path(result["directory"]))))
        lines = [f"{condition(config)} · {benchmark_name(config)}"]
        if result.get("report_error"):
            lines += ["原始运行记录无法完整读取，暂无可信成绩。"]
        elif result.get("final_complete"):
            lines += ["最终成绩：" + score({"metrics": result["metrics"], "conditions": result["metric_conditions"]})]
            try:
                for line in Path(result["readme"]).read_text(encoding="utf-8").splitlines():
                    if re.fullmatch(r"正常完成 \d+/\d+；失败计分 \d+；评分分母 \d+。", line):
                        lines += [line]
                        break
            except OSError:
                pass
        elif result.get("reason"):
            lines += ["暂无完整最终成绩；终态：" + STOP_REASONS.get(result["reason"], str(result["reason"]))]
        else:
            lines += ["暂无完整最终成绩；尚未完成最终评测。"]
        usage = result.get("usage") or {}
        billing = result.get("usage_context") or usage
        if usage:
            lines += [f"累计已知用量：{usage.get('known_calls', '—')} 请求 / {usage.get('known_tokens', '—')} Token"]
            if billing.get("incomplete_usage") or billing.get("unknown_call_counts"):
                lines += ["用量记录不完整。"]
            if billing.get("incomplete_cost"):
                lines += ["缺模型价格，金额未知。"]
        if result.get("model_calls") == 0:
            lines += ["本次准备／刷新操作模型调用：0；历史用量另计。"]
        lines += ["报告：" + result["readme"]]
        return "\n".join(lines)
    except (OSError, ValueError, KeyError, TypeError):
        return "操作已结束；报告：" + str(result.get("readme", result.get("directory", "—")))


def transfer_changes(root, config):
    import os
    from pathlib import Path
    from urllib.parse import quote

    source = Path(config["transfer_from"]).parent
    lines = [
        "# 冻结迁移资源",
        "",
        "来源：`" + md(config["transfer_from"]) + "`。",
        "",
        "迁入资源构成本次根版本；目标没有继续演进。目标根版本没有修改，不代表源版本未曾演进。",
        "",
    ]
    if (source / "changes.md").is_file():
        link = quote(os.path.relpath(source / "changes.md", root).replace("\\", "/"), safe="/")
        lines += ["[查看源版本实际修改](" + link + ")", ""]
    else:
        lines += ["源修改页暂不可访问，请保留源运行目录以供核验。", ""]
    if (root / "input/transfer-provenance.json").is_file():
        lines += ["[完整导入清单与来源凭据](input/transfer-provenance.json)", ""]
    return "\n".join(lines)


def changes(root, report, attempts):
    lines = ["# 实际资源修改", "", "> 仅比较已归档资源快照，不根据模型自述推断修改。", ""]
    lines += ["## 候选经过", "", "| 候选 | 结果 | 原因 |", "| --- | --- | --- |"]
    lines += [
        f"| {md(a['attempt_id'])} | {STATUS.get(a['status'], md(a['status']))} | {md(a['reason'])} |" for a in attempts
    ]
    if not attempts:
        lines += ["", "没有候选尝试；基线和冻结迁移通常如此。"]
    if not report or not report.get("run_id") or not report.get("selected_version"):
        return "\n".join(lines + ["", "尚无可读取的选中版本差异。", ""])
    try:
        from corsi.substrate.storage.snapshot_store import FileRules, SnapshotStore

        store = SnapshotStore(root / "run", FileRules(lambda _: True, "resource reading view"), create=False)

        def diff(before_id, after_id):
            before, after = store.load(before_id).files, store.load(after_id).files
            paths = sorted(p for p in set(before) | set(after) if before.get(p) != after.get(p))
            result = []
            for path in paths:
                left, right = before.get(path), after.get(path)
                kind = "新增" if left is None else "删除" if right is None else "修改"
                result += ["", f"### {md(path)}（{kind}）", ""]
                if left and right and left.executable != right.executable:
                    result += [f"可执行权限：{left.executable} → {right.executable}。", ""]
                blobs = [state.content if state else b"" for state in (left, right)]
                if any(b"\0" in blob for blob in blobs):
                    result += ["二进制内容不内联展示；完整内容保留在原始版本快照。"]
                    continue
                if any(len(blob) > 200000 for blob in blobs):
                    result += ["文件超过200KB，不内联生成差异；完整内容保留在原始版本快照。"]
                    continue
                texts = [clean(blob.decode("utf-8", errors="replace")).splitlines(keepends=True) for blob in blobs]
                patch = "".join(difflib.unified_diff(*texts, fromfile="before/" + path, tofile="after/" + path))
                truncated = len(patch) > 20000
                patch = patch[:20000]
                fence = "`" * max(3, 1 + max((len(m) for m in re.findall(r"`+", patch)), default=0))
                result += [fence + "diff", patch, fence]
                if truncated:
                    result += ["差异超过20000字符，已截断；完整内容保留在原始版本快照。"]
            return result or ["", "资源内容和可执行权限均无变化。"]

        lines += [
            "",
            "## 最终选中版本相对初始版本",
            *diff(report["root_id"], report["selected_version"]),
        ]
        if report["selected_version"] == report["root_id"]:
            lines += ["", "最终仍使用初始版本，候选修改没有成为最终结果。"]
        for attempt in attempts:
            if attempt["parent"] and attempt["candidate"]:
                lines += [
                    "",
                    f"## 候选 {md(attempt['attempt_id'])} 相对其父版本",
                    "",
                    f"结果：{STATUS.get(attempt['status'], md(attempt['status']))}。",
                    *diff(attempt["parent"], attempt["candidate"]),
                ]
    except (OSError, ValueError, RuntimeError, KeyError) as exc:
        lines += ["", "部分差异无法读取：" + md(clean(str(exc))), "原始运行状态和成绩不因此改写。"]
    return "\n".join(lines + ["", "[返回实验首页](README.md)", ""])
