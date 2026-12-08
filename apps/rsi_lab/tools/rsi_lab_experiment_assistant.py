# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Plan a CO-RSI experiment with WorkSwarm, then start the reviewed plan."""

from __future__ import annotations

import json
import re
import shutil
import threading
import uuid

_ID = re.compile(r"[0-9a-f]{32}")
_ACTIVE = set()
_LOCK = threading.RLock()
_PLAN_FIELDS = {
    "base",
    "max_attempts",
    "method",
    "token_limit",
    "counts",
    "full_dataset",
    "operators",
    "editable_paths",
}


def _directory(core, root, job_id):
    if not _ID.fullmatch(job_id):
        raise ValueError("无效的实验助手任务 ID")
    directory = core.lab_state_dir(root) / "experiment-assistant" / job_id
    if directory.is_symlink():
        raise ValueError("无效的实验助手任务目录")
    return directory


def _record(core, directory):
    state = core.read_managed_json(directory / "status.json")
    if not isinstance(state, dict):
        raise ValueError("找不到这条实验助手任务")
    return state


def _save(core, directory, state):
    core.write_managed_json(directory / "status.json", state)


def _public(core, directory, state):
    visible = ("id", "status", "message", "summary", "preview", "run_name")
    result = {key: state[key] for key in visible if key in state}
    native = (
        core.read_managed_json(directory / "agent-session.json")
        or core.read_managed_json(directory / "native-session.json")
        or {}
    )
    result["native"] = {key: native[key] for key in ("project_id", "session_id", "title") if key in native}
    result["revision"] = state.get("revision", 1)
    result["can_revise"] = bool(
        state["status"] in ("review", "clarify", "failed") and native.get("project_id") and native.get("session_id")
    )
    if state["status"] == "planning":
        progress = native.get("progress")
        if isinstance(progress, str) and not progress.startswith("桌面任务已"):
            result["message"] = progress
    return {"success": True, **result}


def status(core, root, job_id, *, launcher=None, gateway_port=0):
    directory = _directory(core, root, job_id)
    with _LOCK:
        state = _record(core, directory)
        if state["status"] == "planning" and directory not in _ACTIVE:
            if launcher is not None:
                # Reattach the durable standalone task; submission is idempotent.
                return _start_planning(core, launcher, root, directory, state, gateway_port)
            state.update(status="failed", message="规划任务已中断，请重新生成方案。")
            _save(core, directory, state)
        return _public(core, directory, state)


def _catalog(core, root):
    artifacts, _ = core.list_artifact_templates(root)
    rows = core.list_experiments(root) + artifacts
    keys = (
        "path",
        "benchmark",
        "name",
        "scenario_label",
        "backend",
        "runtime_image",
        "optimization_objects",
        "counts",
        "max_attempts",
        "token_limit",
        "scoring",
        "frozen_only",
        "prompt_method",
        "harness_method",
        "method",
        "editable_files",
    )
    selected = {}
    for row in rows:
        if row.get("error") or not row.get("benchmark"):
            continue
        if row.get("backend") or "artifact" in row.get("optimization_objects", ()):
            selected[row["path"]] = {key: row[key] for key in keys if key in row}
    return selected


def _form(plan, catalog, method_ids, job_id):
    if not isinstance(plan, dict) or plan.keys() - _PLAN_FIELDS:
        raise ValueError("Agent 返回的实验方案含有未知字段，请重新描述需求。")
    if not isinstance(plan.get("base"), str) or plan["base"] not in catalog:
        raise ValueError("方案没有选中已注册的任务模板。")
    attempts = plan.get("max_attempts")
    if type(attempts) is not int or attempts < 0:
        raise ValueError("方案需要明确指定运行轮数。")
    row = catalog[plan["base"]]
    artifact = "artifact" in row.get("optimization_objects", ())
    method = plan.get("method", "")
    method_error = "所选模板不支持这个实验方法。"
    if not isinstance(method, str):
        raise ValueError(method_error)
    if method:
        method_field = "harness_method" if method == "ahe" else "prompt_method"
        supported = method == row.get("method") or row.get(method_field)
        if method not in method_ids or artifact or not supported:
            raise ValueError(method_error)
    if row.get("frozen_only") and attempts:
        raise ValueError("这个模板只支持冻结评估，请选择可演进的模板。")
    form = {
        "base": row["path"],
        "name": f"assistant-{job_id[:16]}",
        "optimization_object": "artifact" if artifact else "harness",
        "max_attempts": attempts,
        "training_mode": "attempts",
    }
    if method:
        form["method"] = method
    if "token_limit" in plan:
        limit = plan["token_limit"]
        if limit is not None and (type(limit) is not int or limit < 0):
            raise ValueError("Token 预算须为非负整数。")
        form["token_limit"] = limit
    if "full_dataset" in plan and not isinstance(plan["full_dataset"], bool):
        raise ValueError("数据规模选项无效。")
    if plan.get("full_dataset"):
        if artifact or "counts" in plan:
            raise ValueError("全量数据模式与当前方案的划分冲突。")
        form["counts_mode"] = "full"
    if "counts" in plan:
        counts = plan["counts"]
        splits = ("train", "val", "test") if "val" in (row.get("counts") or {}) else ("train", "gate", "sealed")
        count_error = "样本数须包含模板的三个划分，并且均为正整数。"
        if artifact or not isinstance(counts, dict) or counts.keys() != set(splits):
            raise ValueError(count_error)
        if any(type(value) is not int or value < 1 for value in counts.values()):
            raise ValueError(count_error)
        form.update(counts=counts, counts_mode="sample")
    for key, expected in (("operators", dict), ("editable_paths", list)):
        if key in plan:
            choice = plan[key]
            if not isinstance(choice, expected) or any(
                not isinstance(item, str) for item in (choice.values() if key == "operators" else choice)
            ):
                raise ValueError("可编辑范围或阶段算子格式错误。")
            form[key] = choice
    return form, row


def _preview(core, root, form):
    return core.create_experiment(root, dict(form, action="preview-yaml"))["content"]


def _runtime(core, root, row, form):
    settings = core.read_settings(root)
    if form["optimization_object"] == "harness":
        return row.get("runtime_image") or settings.get("image"), settings.get("model")
    _, _, manifest = core.artifact_template(root, row["path"])
    return manifest.get("runtime_image") or core.ARTIFACT_IMAGE, settings.get("model")


def _summarize(core, preview, form, row, image, model):
    config = core.parse_experiment_yaml(preview)
    loop = config.get("loop") or {}
    budget = loop.get("budget") or {}
    return {
        "dataset": row.get("scenario_label") or row["benchmark"],
        "template": form["base"],
        "optimization_object": form["optimization_object"],
        "backend": row.get("backend"),
        "method": form.get("method") or row.get("method"),
        "max_attempts": loop.get("max_attempts", form["max_attempts"]),
        "counts": ((config.get("benchmark") or {}).get("config") or {}).get("counts"),
        "token_limit": budget.get("token_limit"),
        "cost_limit": budget.get("cost_limit"),
        "model": model,
        "image": image,
    }


def _run(core, launch_native, root, directory, gateway_port):
    state = _record(core, directory)
    workspace = directory / "workspace"
    try:
        revision = state.get("revision", 1)
        code = (
            launch_native(directory, gateway_port, action="revise")
            if revision > 1
            else launch_native(directory, gateway_port)
        )
        if code:
            raise ValueError("Agent 未完成规划，请查看对应任务日志。")
        plan_path = workspace / ("plan.json" if revision == 1 else f"plan-v{revision}.json")
        if not plan_path.is_file() or plan_path.is_symlink() or plan_path.stat().st_size > 32768:
            raise ValueError("Agent 没有生成可用的实验方案。")
        plan = json.loads(plan_path.read_text(encoding="utf-8-sig"))
        question = plan.get("question") if isinstance(plan, dict) and plan.keys() == {"question"} else None
        if isinstance(question, str) and question.strip():
            state.update(status="clarify", message=question.strip()[:500])
        else:
            catalog = _catalog(core, root)
            form, row = _form(
                plan,
                catalog,
                {method["id"] for method in core.list_method_templates(root)},
                state["id"],
            )
            if revision > 1:
                form["name"] += f"-v{revision}"
            preview = _preview(core, root, form)
            image, model = _runtime(core, root, row, form)
            summary = _summarize(core, preview, form, row, image, model)
            state.update(
                status="review",
                message="方案已生成，请核对后确认运行。",
                form=form,
                preview=preview,
                summary=summary,
            )
    except Exception as error:
        state.update(status="failed", message=str(error) or "无法生成实验方案。")
    finally:
        with _LOCK:
            _save(core, directory, state)
            _ACTIVE.discard(directory)


def _start_planning(core, launch_native, root, directory, state, gateway_port):
    with _LOCK:
        _save(core, directory, state)
        _ACTIVE.add(directory)
        threading.Thread(
            target=_run,
            args=(core, launch_native, root, directory, gateway_port),
            name=f"rsi-plan-{state['id'][:8]}",
            daemon=True,
        ).start()
        return _public(core, directory, state)


def plan_experiment(core, launch_native, root, prompt, gateway_port, job_id="", revision=None):
    if not 1 <= len(prompt) <= 6000:
        raise ValueError("请输入实验需求，最多 6000 字符。")
    if job_id:
        directory = _directory(core, root, job_id)
        with _LOCK:
            existing = _record(core, directory)
            view = _public(core, directory, existing)
            if not view["can_revise"]:
                raise ValueError("当前任务无法继续修改方案。")
            if type(revision) is not int or revision != view["revision"]:
                raise ValueError("方案已有更新，请重新打开窗口查看。")
            next_revision = revision + 1
            prior_form = existing.get("form") or {}
            previous = {key: value for key, value in prior_form.items() if key in _PLAN_FIELDS}
            if prior_form.get("counts_mode") == "full":
                previous["full_dataset"] = True
            request = (
                "这是同一个 RSI Lab "
                "实验任务的后续意见。保留未要求修改的设置，继续遵循原任务的字段和运行约束。"
                f"在项目工作目录写入新的 plan-v{next_revision}.json，然后结束会话。"
                "使用原有方案格式；需要澄清时在该文件里只写 question。"
                "\n上一版有效方案："
                + json.dumps(previous, ensure_ascii=False)
                + "\n用户修改意见："
                + json.dumps(prompt, ensure_ascii=False)
            )
            (directory / "request.txt").write_text(request, encoding="utf-8")
            existing.pop("experiment", None)
            existing.pop("preview", None)
            existing.pop("summary", None)
            existing.update(revision=next_revision, status="planning", message="Agent 正在修改实验方案。")
            return _start_planning(core, launch_native, root, directory, existing, gateway_port)
    catalog = _catalog(core, root)
    if not catalog:
        raise ValueError("当前平台没有可用于规划的任务模板。")
    skills = core.platform_skills(root)
    for name in ("corsi-experiment", "corsi-adapter"):
        if not (skills / name / "SKILL.md").is_file():
            raise ValueError(f"仓库缺少 {name} skill")
    job_id = uuid.uuid4().hex
    directory = _directory(core, root, job_id)
    workspace = directory / "workspace"
    workspace.mkdir(parents=True)
    for name in ("corsi-experiment", "corsi-adapter"):
        shutil.copytree(skills / name, workspace / ".agents" / "skills" / name)
    methods = [item["id"] for item in core.list_method_templates(root)]
    core.write_managed_json(workspace / "catalog.json", {"templates": list(catalog.values()), "methods": methods})
    request = (
        "这是 RSI Lab 的实验规划任务。先读 .agents/skills/corsi-experiment/SKILL.md 及其引用，"
        "再读 catalog.json。只根据用户需求和清单选择实验，不运行实验或访问模型凭据。"
        "只能在项目工作目录写一个 plan.json，然后结束会话。"
        "输出一个 JSON 对象，必须含 base（清单中的 path）和 max_attempts（明确的轮数整数）；"
        "可选 method（已注册方法）、token_limit（整数，明确不限时为 null）、"
        "counts（沿用所选模板的划分名，仅在用户指定样本数时提供）、full_dataset（布尔值），"
        "以及明确要求的 operators 或 editable_paths。未指定预算或样本数时保留模板默认值。"
        "Harness 的底座从任务模板确定；Artifact 的数据划分和方法由 Recipe 决定。"
        "如果数据集、优化目标或轮数无法从请求和模板唯一确定，"
        '只写 {"question":"一条简短的澄清问题"}。不写命令、路径覆盖或代码。'
        "\n\n用户需求：\n" + json.dumps(prompt, ensure_ascii=False)
    )
    (directory / "request.txt").write_text(request, encoding="utf-8")
    state = {
        "id": job_id,
        "slug": "experiment",
        "kind": "experiment-assistant",
        "revision": 1,
        "status": "planning",
        "message": "Agent 正在整理实验方案。",
    }
    return _start_planning(core, launch_native, root, directory, state, gateway_port)


def start_experiment(core, root, job_id, confirm, revision=None):
    if confirm is not True:
        raise ValueError("请确认运行这份已核对的实验方案。")
    directory = _directory(core, root, job_id)
    with _LOCK:
        state = _record(core, directory)
        current_revision = state.get("revision", 1)
        approved_revision = 1 if revision is None else revision
        if type(approved_revision) is not int or approved_revision != current_revision:
            raise ValueError("方案已有更新，请核对最新方案后再运行。")
        if state["status"] == "started":
            return _public(core, directory, state)
        if state["status"] != "review":
            raise ValueError("实验方案还未准备好。")
        form = state["form"]
        run_name = form["name"]
        if run_name in core.read_jobs(root)["jobs"] and state.get("experiment"):
            state.update(status="started", run_name=run_name)
            _save(core, directory, state)
            return _public(core, directory, state)
        preview = _preview(core, root, form)
        row = _catalog(core, root).get(form["base"])
        if (
            preview != state["preview"]
            or not row
            or _runtime(core, root, row, form) != (state["summary"]["image"], state["summary"]["model"])
        ):
            raise ValueError("模板或运行配置已变化，请重新生成方案。")
        if not state.get("experiment"):
            state["experiment"] = core.create_experiment(root, form)["path"]
            _save(core, directory, state)
        core.start_run(
            root,
            {
                "run_name": run_name,
                "experiment": state["experiment"],
                "image": state["summary"]["image"],
                "dry_run": False,
                "confirm": True,
            },
        )
        state.update(status="started", run_name=run_name, message="实验已启动。")
        _save(core, directory, state)
        return _public(core, directory, state)
