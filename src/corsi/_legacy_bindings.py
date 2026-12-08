# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Interpret historical component bindings outside Benchmark selection."""

# Accept historical sessions only for a known, fully hashed successor.
# Checked before reuse so a later driver or framework change still fails closed.
_MANAGED_SEARCH_SESSION_DIGEST = "1e6ffc635820c275df9bbee5937c11d933a44eede2796f21113a300d867c011e"
_PRE_REBASE_SEARCH_SESSION_DIGEST = "928f79bb659c82a53f3f92cfa9af5328ae51bfbf0e7a849eaa4cc72fa5b4e56a"
_CURRENT_SESSION_DIGEST = "46ca8ae37ded0b6f04d08188dbc70074d3c137a0027a70fd89c38dacf6d8f1a4"
_UPSTREAM_SESSION_DIGEST = "8cb1e5bf18444c3a2f05d047526958cb44183373dfcc11b1b861e2b27de3cea8"
_PUBLISHED_UPSTREAM_SESSION_DIGEST = "e384ed16df26f630422bfec8d26c29fe2cdaf25bb31934cffc8ba36386b1313c"
_RELOCATED_DIGEST = "5f2ea218e01b003921f03e15624410fb6c8a43b908e5cdcd99a00fcbc956ceab"
_SWEBENCH_SESSION_DIGEST = "7bc00ce3e12204a3093143807248e1ebdd5e12ef7744be1ce69dc9e4ffb16a25"
_WORKSPACE_SESSION_DIGEST = "604c6656a0d7d8fd2774a97a92511a905adccf4bbfde38d7718d44670f4715a2"
_DRIVER = "adapters.workers.continuous_session.drivers.jiuwenswarm"
_DRIVER_NAME = "JiuwenSwarmSessionDriver"
_PRE_RELOCATION_DIGEST = "f54de572270d36b816966059b6cf0f252db2999893b3c56db8f0831d32fd7822"
_RELOCATION_PREDECESSORS = (
    "8725c1d787f4481902fc02d54d566ca73485f74c93370a270dd506b09f640671",
    "e315cbb338589abacbd89427f18ddd4a6efb028e1fb4034db3b82e0f3c476648",
)
_UPSTREAM_PREDECESSORS = (*_RELOCATION_PREDECESSORS, _RELOCATED_DIGEST)
_PRE_RUFF_ALIASED_DIGEST = "4df6dab6c53b53b9702ad5c2a4ae95b53cc93319414377d623751b77461ecfcc"
_UPSTREAM_ALIASES = (_PRE_RELOCATION_DIGEST, _PRE_RUFF_ALIASED_DIGEST)
_SWEBENCH_PREDECESSORS = (
    *_UPSTREAM_PREDECESSORS,
    "0f49831602b64bd09b036f2d4fa2b45c7bac9f9836b90d8a37f597bf9a40d4e0",
)
_SWEBENCH_ALIASES = (
    _PRE_RELOCATION_DIGEST,
    "b6482f9dc3f532bc05c408116fd341547c9634eb0d3eeadf3fbb056bd8eb7d17",
)
_WORKSPACE_PREDECESSORS = (*_SWEBENCH_PREDECESSORS, _SWEBENCH_SESSION_DIGEST)
_CURRENT_PREDECESSORS = (
    *_WORKSPACE_PREDECESSORS,
    _WORKSPACE_SESSION_DIGEST,
    _UPSTREAM_SESSION_DIGEST,
    _PUBLISHED_UPSTREAM_SESSION_DIGEST,
)
# Broker options apply to benchmark launches. Both search bundles run native sessions without trace compaction.
_MANAGED_SEARCH_PREDECESSORS = (
    *_CURRENT_PREDECESSORS,
    _CURRENT_SESSION_DIGEST,
    _PRE_REBASE_SEARCH_SESSION_DIGEST,
)
SESSION_RELOCATION_DIGESTS = {
    (_RELOCATED_DIGEST, _DRIVER, _DRIVER_NAME): _RELOCATION_PREDECESSORS,
    (_RELOCATED_DIGEST, f"corsi.{_DRIVER}", _DRIVER_NAME): (*_RELOCATION_PREDECESSORS, _PRE_RELOCATION_DIGEST),
    (_UPSTREAM_SESSION_DIGEST, _DRIVER, _DRIVER_NAME): _UPSTREAM_PREDECESSORS,
    (_UPSTREAM_SESSION_DIGEST, f"corsi.{_DRIVER}", _DRIVER_NAME): (*_UPSTREAM_PREDECESSORS, *_UPSTREAM_ALIASES),
    (_SWEBENCH_SESSION_DIGEST, _DRIVER, _DRIVER_NAME): _SWEBENCH_PREDECESSORS,
    (_SWEBENCH_SESSION_DIGEST, f"corsi.{_DRIVER}", _DRIVER_NAME): (*_SWEBENCH_PREDECESSORS, *_SWEBENCH_ALIASES),
    (_WORKSPACE_SESSION_DIGEST, _DRIVER, _DRIVER_NAME): _WORKSPACE_PREDECESSORS,
    (_WORKSPACE_SESSION_DIGEST, f"corsi.{_DRIVER}", _DRIVER_NAME): (*_WORKSPACE_PREDECESSORS, *_SWEBENCH_ALIASES),
    (_CURRENT_SESSION_DIGEST, _DRIVER, _DRIVER_NAME): _CURRENT_PREDECESSORS,
    (_CURRENT_SESSION_DIGEST, f"corsi.{_DRIVER}", _DRIVER_NAME): (
        *_CURRENT_PREDECESSORS,
        *_SWEBENCH_ALIASES,
        _PRE_RUFF_ALIASED_DIGEST,
    ),
    (_MANAGED_SEARCH_SESSION_DIGEST, _DRIVER, _DRIVER_NAME): _MANAGED_SEARCH_PREDECESSORS,
    (_MANAGED_SEARCH_SESSION_DIGEST, f"corsi.{_DRIVER}", _DRIVER_NAME): (
        *_MANAGED_SEARCH_PREDECESSORS,
        *_SWEBENCH_ALIASES,
        _PRE_RUFF_ALIASED_DIGEST,
    ),
}


_LAYOUT_MODULES = {
    "library.ace.playbook": "library.algorithms.ace.operators._shared.ace.playbook",
    "library.operators._ace_playbook_format": ("library.algorithms.ace.operators._shared.ace.playbook"),
    "corsi.adapters.targets.agent_target": "corsi.adapters.targets.harness.agent",
    "corsi.adapters.targets.broker_target": "corsi.adapters.shared.broker_task",
    "corsi.adapters.targets.harness.broker": "corsi.adapters.shared.broker_task",
    "corsi.adapters.targets.snapshot_harness": "corsi.adapters.targets.harness.legacy",
    "corsi.adapters.targets.cannforge_agent": "corsi.adapters.targets.cannbench.cannforge",
    "corsi.adapters.targets.cannbench_product": "corsi.adapters.targets.cannbench.product",
    "library.specialized.paper_artifact.target": "corsi.adapters.targets.paper",
    "library.specialized.paper_artifact.diagnoser": "library.domains.paper.paper_diagnose",
    "library.specialized.paper_artifact.mutator": "library.domains.paper.paper_optimize",
    "library.specialized.paper_artifact.guardrail": "library.domains.paper.paper_filter",
    "library.specialized.paper_artifact.gate": "library.domains.paper.paper_gate",
}


def normalize_legacy_jiuwen_bindings(experiment):
    """Translate empty rollout placeholders in old JiuwenSwarm QA Experiments."""
    agent = experiment.get("agent", {})
    benchmark = experiment.get("benchmark", {})
    flow = experiment.get("orchestrator")
    if (
        agent.get("backend") != "jiuwenswarm"
        or benchmark.get("name") not in ("searchqa", "hotpotqa")
        or experiment.get("training") is not None
    ):
        return
    if not isinstance(flow, dict) or not isinstance(flow.get("operators"), dict):
        return
    operators = flow["operators"]
    rollout = operators.get("rollout")
    if not isinstance(rollout, dict):
        return
    legacy_rollout = dict(module="library.common.operators.rollout.epoch_batch", name="EpochBatchSampler")
    from corsi.compatibility import reference

    if reference(rollout) not in (legacy_rollout, dict(legacy_rollout, config={})):
        return
    samplers = {
        ("ahe", "ahe"): "full_or_random_sampler",
        ("gepa", "population"): "gepa_minibatch_sampler",
        ("ace", "ace"): "ace_task_stream_sampler",
    }
    strategy = (experiment.get("evolution") or {}).get("strategy")
    sampler = samplers.get((strategy, flow.get("use")))
    if sampler is None:
        return
    operators["rollout"] = {"use": sampler}
    if strategy != "ahe":
        return
    gate = operators.get("gate")
    legacy_gate = dict(
        module="library.algorithms.ahe.operators.gate.ahe_attribution_gate",
        name="AHEAttributionGate",
    )
    fixed_gate = {"use": "ahe_attribution_gate"}
    if reference(gate) in (
        legacy_gate,
        dict(legacy_gate, config={}),
        fixed_gate,
        dict(fixed_gate, config={}),
    ):
        del operators["gate"]
