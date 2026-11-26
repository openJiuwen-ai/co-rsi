# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Read and narrow a Task Harness's effective Experiment editing scope."""

from copy import deepcopy
from pathlib import Path

from corsi.agents.components import component_for, read_component_file
from corsi.agents.registry import harness, resolve
from corsi.compatibility import experiment as canonical_experiment
from corsi.contracts.models import ScopeSpec
from corsi.run.evolution import ahe_path_allowed, compile_policy
from corsi.run.harness import resource_declaration, validate_evolution_profile, worker_selection
from corsi.run.native_methods import METHODS
from corsi.substrate.storage.scope_guard import ScopeGuard


def _guard(scope):
    return ScopeGuard(ScopeSpec(scope["editable"], scope["readonly"], scope["no_access"]))


def _entries(paths, declarations, modules):
    membership = {}
    for name, members in modules.items():
        for path in members:
            membership.setdefault(path, []).append(name)
    entries = []
    for path in paths:
        category = component_for(path, declarations)
        entries.append(
            dict(
                path=path,
                component=category,
                modules=membership.get(path, [category] if category else []),
            )
        )
    return entries


def _selected_policy(preset, entries, template_policy):
    modules = {}
    for entry in entries:
        for name in entry["modules"]:
            modules.setdefault(name, []).append(entry["path"])
    return dict(
        deepcopy(preset["evolution"]),
        modules=modules,
        editable_components=list(dict.fromkeys(entry["component"] for entry in entries)),
        readonly_components=list(template_policy.get("readonly_components", [])),
    )


def _compile(template, selected, declarations):
    backend = template["agent"]["backend"]
    from corsi.orchestration.assembly import operator_slots
    from corsi.run.native_methods import METHOD_FLOWS, configure

    template = deepcopy(template)
    method = (template.get("evolution") or {}).get("strategy")
    flow = template.get("orchestrator", {})
    if (template.get("loop") or {}).get("max_attempts") == 0:
        template["evolution"] = None
        template["orchestrator"] = flow = dict(use="evaluation", config={}, operators={})
        method = None
    defaults = (
        configure(template)
        if method in METHOD_FLOWS and flow.get("use") != METHOD_FLOWS[method]
        else None
    )
    scope, operators = compile_policy(
        template,
        selected.no_access,
        declarations,
        instruction_file=selected.instruction_file,
        evolution_paths=selected.evolution_paths,
        backend=backend,
        method_operators=defaults,
        explicit_bindings=template.get("schema_version") == 3 and defaults is None,
    )
    flow = template["orchestrator"]
    _, fixed = operator_slots(flow.get("use", "default"))
    effective = {**operators, **fixed}
    if template.get("schema_version") == 3:
        from corsi.kernel.recipe import _operator_reference
        from corsi.kernel.registry import builtin_registry
        from corsi.orchestration.assembly import load

        registry = builtin_registry()
        kinds = getattr(load(flow.get("use", "default")), "operator_kinds", {})
        for stage, binding in effective.items():
            kind = kinds.get(stage, stage)
            effective[stage] = _operator_reference(binding, kind, registry)
    return dict(
        scope=scope,
        operators=effective,
        fixed_operator_stages=list(fixed),
        orchestrator_use=flow.get("use", "default"),
        orchestrator_config=flow.get("config", {}),
        loop=template["loop"],
    )


def _selected_method(template, selected, declarations, policy, preset):
    active_loop = dict(template["loop"], max_attempts=template["loop"].get("max_attempts") or 1)
    active_loop.update(deepcopy(preset.get("loop", {})))
    active = dict(
        template, evolution=policy, loop=active_loop,
        orchestrator=deepcopy(preset.get("orchestrator", {})), training=None,
    )
    active.pop("recipe", None)
    compiled = _compile(active, selected, declarations)
    if policy["strategy"] == "ahe":
        worker = dict(template["agent"].get("worker") or {})
        if worker.get("backend", template["agent"]["backend"]) != "miniagent":
            for key in (
                "execution", "environment", "container_image", "runtime_identity",
                "model_only_network", "trusted_model_gateway",
            ):
                worker.pop(key, None)
            worker["model_api"] = harness("miniagent").wire_api
        worker["backend"] = "miniagent"
        worker["operations"] = ["ask", "edit"]
        compiled["worker"] = worker_selection(
            dict(template["agent"], worker=worker), compiled["operators"]
        )
    return compiled


def frozen_evaluation_reason(template):
    """Identify templates dedicated to evaluation independently of the attempt budget."""
    if template.get("transfer_from"):
        return "transfer"
    if (template.get("benchmark") or {}).get("name") == "hello_world":
        return "initial"
    if (template.get("agent") or {}).get("resources") == "benchmark-initial":
        return "initial"
    return None


def _method_scope(
    template, selected, declarations, scope, rules, preset, *, expand, picked, frozen_reason
):
    if frozen_reason:
        raise ValueError("该模板只评估冻结资源")
    method = preset["evolution"]["strategy"]
    if method == "ahe" and not selected.resource_inventory:
        raise ValueError("当前 Harness 未提供初始文件清单，无法逐文件选择")
    validate_evolution_profile(template["agent"], preset["evolution"])
    resource_profile = template["agent"].get("resources", "text")
    template_policy = template.get("evolution") or {}
    modules = template_policy.get("modules") or {}
    guard = _guard(scope)
    if method != "ahe":
        instruction = selected.instruction_file
        if (
            not instruction
            or guard.resolve(instruction) != "editable"
            or component_for(instruction, declarations) != "prompt"
        ):
            raise ValueError("模板未开放 Target 注册的指令文件")
        if expand and selected.resource_inventory:
            if instruction not in resolve(selected.resource_inventory)(resource_profile):
                raise ValueError(f"初始资源缺少 Target 指令文件：{instruction}")
        entries = _entries([instruction], declarations, modules)
        policy = _selected_policy(preset, entries, template_policy)
        compiled = _selected_method(template, selected, declarations, policy, preset)
        return dict(available=True, kind="instruction", rules=entries, policy=policy, **compiled)

    if not any(
        entry["component"]
        and guard.resolve(entry["path"]) == "editable"
        and ahe_path_allowed(template, entry["path"])
        for entry in rules
    ):
        raise ValueError("模板没有向 AHE 开放可编辑文件规则，配置和代码资源需要可信模型网关")
    if not expand:
        return dict(available=True, kind="files", rules=rules)
    paths = resolve(selected.resource_inventory)(resource_profile)
    editable = sorted(
        {
            path
            for path in paths
            if guard.resolve(path) == "editable" and ahe_path_allowed(template, path)
        }
    )
    entries = _entries(editable, declarations, modules)
    if not entries:
        raise ValueError("初始资源中没有匹配模板规则的 AHE 可编辑文件")
    available = {entry["path"]: entry for entry in entries}
    chosen = entries
    if picked is not None:
        if (
            not isinstance(picked, list)
            or not picked
            or any(not isinstance(path, str) for path in picked)
        ):
            raise ValueError("请至少选择一个可编辑文件")
        outside = [path for path in picked if path not in available]
        if outside:
            raise ValueError("文件超出本次 AHE 编辑范围：" + ", ".join(outside))
        chosen = [available[path] for path in dict.fromkeys(picked)]
    policy = _selected_policy(preset, chosen, template_policy)
    compiled = _selected_method(template, selected, declarations, policy, preset)
    return dict(available=True, kind="files", rules=rules, files=entries, policy=policy, **compiled)


def query_experiment_scope(
    template, method_policies, *, base_dir=None, method="", expand=False, editable_paths=None
):
    """Return compiler-derived rules and method availability for a resolved template.

    A catalog can omit expansion. File-level choices are resolved against this
    profile's seed only for a selected method. Paths never come from the Worker.
    """
    template = canonical_experiment(template)
    agent = template.get("agent") or {}
    selected = harness(agent.get("backend"))
    resource_profile = agent.get("resources", "text")
    if resource_profile not in selected.resource_profiles:
        raise ValueError("Unknown harness resource profile")
    explicit = agent.get("components")
    if "components_file" in agent:
        if "components" in agent or not isinstance(agent["components_file"], str):
            raise ValueError("Use components_file OR frozen components mapping")
        declaration = Path(agent["components_file"])
        if not declaration.is_absolute():
            if base_dir is None:
                raise ValueError("Relative components_file requires the template directory")
            declaration = Path(base_dir) / declaration
        explicit, _ = read_component_file(declaration)
    declarations = resource_declaration(selected, explicit, profile=resource_profile)
    compiled = _compile(template, selected, declarations)
    scope = compiled["scope"]
    modules = (template.get("evolution") or {}).get("modules") or {}
    rules = _entries(scope["editable"], declarations, modules)
    frozen_reason = frozen_evaluation_reason(template)
    inherited = dict(available=True, kind="template", rules=rules, **compiled)
    if frozen_reason:
        inherited.update(kind="frozen", frozen_reason=frozen_reason)
    elif (
        expand
        and not method
        and selected.resource_inventory
        and any("*" in entry["path"] for entry in rules)
    ):
        paths = resolve(selected.resource_inventory)(resource_profile)
        guard = _guard(scope)
        inherited["files"] = _entries(
            sorted({path for path in paths if guard.resolve(path) == "editable"}),
            declarations,
            modules,
        )
    if editable_paths is not None and (method != "ahe" or not expand):
        raise ValueError("只有 AHE 支持选择具体编辑文件")
    if method and method not in method_policies:
        raise ValueError("该平台没有所选方法模板")
    methods = {}
    active = inherited
    for name, preset in method_policies.items():
        try:
            if (
                name not in METHODS
                or not isinstance(preset, dict)
                or (preset.get("evolution") or {}).get("strategy") != name
            ):
                raise ValueError("所选方法没有匹配的策略")
            result = _method_scope(
                template,
                selected,
                declarations,
                scope,
                rules,
                preset,
                expand=expand and name == method,
                picked=editable_paths if name == method else None,
                frozen_reason=frozen_reason,
            )
        except ValueError as error:
            result = dict(available=False, reason=str(error))
        if name == method:
            active = {**inherited, **result} if frozen_reason else result
        methods[name] = {key: result[key] for key in ("available", "reason") if key in result}
    return dict(backend=agent["backend"], methods=methods, selection=active)
