# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Explicit operator names, resolved without importing implementations."""

import re
from dataclasses import dataclass

_STAGES = frozenset(
    {"select", "rollout", "diagnose", "optimize", "filter", "gate", "experience", "batch_score"}
)


class RegistryError(ValueError):
    """An operator registration or lookup is invalid."""


@dataclass(frozen=True)
class OperatorEntry:
    stage: str
    name: str
    module: str
    implementation: str
    scope: str = "generic"


def _check_stage(stage: str) -> None:
    if not isinstance(stage, str) or stage not in _STAGES:
        raise RegistryError(f"Unknown operator stage: {stage!r}")


def _check_name(stage: str, name: str) -> None:
    if not isinstance(name, str) or re.fullmatch(r"[a-z][a-z0-9_]*", name) is None:
        raise RegistryError(f"Invalid operator name for stage {stage!r}: {name!r}")


class OperatorRegistry:
    """Instance-owned names; populate before loading a Recipe."""

    def __init__(self) -> None:
        self._entries: dict[tuple[str, str], OperatorEntry] = {}

    def register(
        self, stage: str, name: str, *, module: str, implementation: str, scope: str = "generic"
    ) -> None:
        """Register a reference without importing or validating its implementation."""
        _check_stage(stage)
        _check_name(stage, name)
        if scope not in ("generic", "specialized"):
            raise RegistryError("scope must be generic or specialized")
        for field, value in (("module", module), ("implementation", implementation)):
            if not isinstance(value, str) or not all(p.isidentifier() for p in value.split(".")):
                raise RegistryError(f"Invalid {field} for operator {stage}/{name}")
        key = (stage, name)
        if key in self._entries:
            raise RegistryError(f"Operator already registered: {stage}/{name}")
        self._entries[key] = OperatorEntry(stage, name, module, implementation, scope)

    def resolve(self, stage: str, name: str) -> OperatorEntry:
        """Resolve within one stage; unknown names never fall back to another stage."""
        _check_stage(stage)
        _check_name(stage, name)
        try:
            return self._entries[stage, name]
        except KeyError:
            raise RegistryError(f"Unknown operator: {stage}/{name}") from None

    def list(
        self, stage: str | None = None, *, scope: str | None = None
    ) -> tuple[OperatorEntry, ...]:
        """Return immutable entries sorted by stage and name, without importing code."""
        if stage is not None:
            _check_stage(stage)
        if scope not in (None, "generic", "specialized"):
            raise RegistryError("scope must be generic or specialized")
        return tuple(
            self._entries[key]
            for key in sorted(self._entries)
            if (stage is None or key[0] == stage)
            and (scope is None or self._entries[key].scope == scope)
        )


def builtin_registry() -> OperatorRegistry:
    """Create an independent directory of the bundled operator strategies."""
    registry = OperatorRegistry()
    for stage, name, implementation in (
        ("select", "pareto_selector", "ParetoSelector"),
        ("rollout", "cached_failure_sampler", "CachedFailureSampler"),
        ("diagnose", "structured_rca_diagnoser", "StructuredRCADiagnoser"),
        ("optimize", "targeted_component_mutator", "TargetedComponentMutator"),
        ("filter", "novelty_and_minibatch_guard", "NoveltyAndMinibatchGuard"),
        ("gate", "retention_cost_gate", "RetentionCostGate"),
        ("select", "greedy_best", "GreedyBest"),
        ("select", "agent_tree_selector", "AgentTreeSelector"),
        ("rollout", "full_or_random_sampler", "FullOrRandomSampler"),
        ("diagnose", "raw_passthrough", "RawPassthrough"),
        ("optimize", "direct_llm_patch", "DirectLLMPatch"),
        ("optimize", "agentic_mutator", "AgenticMutator"),
        ("filter", "syntax_check", "SyntaxCheck"),
        ("gate", "simple_hillclimb_gate", "SimpleHillclimbGate"),
        ("select", "latest_accepted", "LatestAccepted"),
        ("optimize", "rrsi_patch", "RRSIPatch"),
        ("filter", "rrsi_critic", "RRSICritic"),
        ("gate", "rrsi_gate", "RRSIGate"),
    ):
        registry.register(
            stage, name, module=f"library.operators.{stage}.{name}", implementation=implementation
        )
    for stage, name, module, implementation in (
        ("select", "batch_function_selector", "library.operators.select.batch_function", "BatchFunctionSelector"),
        ("optimize", "artifact_single_patch", "library.operators.optimize.artifact_single", "ArtifactSinglePatch"),
        ("optimize", "artifact_single_agent", "library.operators.optimize.artifact_single", "ArtifactSingleAgent"),
        ("optimize", "artifact_single_session", "library.operators.optimize.artifact_single", "ArtifactSingleSession"),
        ("filter", "task_function_filter", "library.operators.filter.task_function", "TaskFunctionFilter"),
        ("gate", "task_function_gate", "library.operators.gate.task_function", "TaskFunctionGate"),
        ("gate", "group_lexicographic", "library.operators.gate.group_lexicographic", "GroupLexicographic"),
        ("diagnose", "artifact_diagnoser", "library.operators.diagnose.artifact", "ArtifactDiagnoser"),
        ("diagnose", "artifact_agent_diagnoser", "library.operators.diagnose.artifact", "ArtifactAgentDiagnoser"),
        ("diagnose", "artifact_joint_agent_diagnoser", "library.operators.diagnose.joint_artifact", "JointArtifactAgentDiagnoser"),
        ("optimize", "artifact_patch", "library.operators.optimize.artifact", "ArtifactPatch"),
        ("optimize", "artifact_agent", "library.operators.optimize.artifact", "ArtifactAgent"),
        ("diagnose", "gepa_reflection", "library.operators.diagnose.gepa_reflection_diagnoser", "GEPAReflectionDiagnoser"),
        ("diagnose", "ace_reflection", "library.operators.diagnose.ace_reflection_diagnoser", "ACEReflectionDiagnoser"),
        ("diagnose", "opro_history", "library.operators.diagnose.opro_history_diagnoser", "OPROHistoryDiagnoser"),
        ("optimize", "gepa_instruction", "library.operators.optimize.gepa_instruction_mutator", "GEPAInstructionMutator"),
        ("optimize", "ace_playbook", "library.operators.optimize.ace_playbook_mutator", "ACEPlaybookMutator"),
        ("optimize", "opro_instruction", "library.operators.optimize.opro_instruction_mutator", "OPROInstructionMutator"),
    ):
        registry.register(stage, name, module=module, implementation=implementation)
    for name, cls in (("model_summary", "ModelExperience"), ("facts_only", "FactsOnlyExperience")):
        registry.register(
            "experience", name, module="library.operators.experience.summary", implementation=cls
        )
    registry.register(
        "batch_score",
        "full_train_batch_scorer",
        module="library.operators.score.full_train_batch_scorer",
        implementation="FullTrainBatchScorer",
    )
    for stage, name, implementation in (
        ("select", "gepa_pareto_selector", "GEPAParetoSelector"),
        ("rollout", "gepa_minibatch_sampler", "GEPAMinibatchSampler"),
        ("filter", "gepa_minibatch_guard", "GEPAMinibatchGuard"),
        ("filter", "candidate_dedup", "CandidateDedupFilter"),
        ("gate", "population_admission_gate", "PopulationAdmissionGate"),
        ("select", "ace_current_selector", "ACECurrentSelector"),
        ("rollout", "ace_task_stream_sampler", "ACETaskStreamSampler"),
        ("diagnose", "ace_playbook_reflector", "ACEPlaybookReflector"),
        ("optimize", "ace_playbook_updater", "ACEPlaybookUpdater"),
        ("filter", "ace_playbook_guard", "ACEPlaybookGuard"),
        ("select", "ahe_current_selector", "AHECurrentSelector"),
        ("diagnose", "ahe_debugger", "AHEDebugger"),
        ("optimize", "ahe_agentic_mutator", "AHEAgenticMutator"),
        ("optimize", "ahe_miniagent_mutator", "AHEMiniAgentMutator"),
        ("filter", "ahe_manifest_guard", "AHEManifestGuard"),
        ("filter", "declared_change_paths", "DeclaredChangePathsFilter"),
        ("gate", "ahe_attribution_gate", "AHEAttributionGate"),
    ):
        registry.register(
            stage, name, module=f"library.operators.{stage}.{name}", implementation=implementation
        )
    return registry

