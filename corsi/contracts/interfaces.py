# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Six operator ABCs and stage-scoped capability interfaces.

Capabilities express an ownership boundary, not an OS sandbox. Implementations
must enforce Scope rules and account for worker usage.
"""

from abc import ABC, abstractmethod
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass, replace
from functools import partial
from typing import ClassVar, Literal, Protocol, TypeVar, runtime_checkable

from corsi.contracts.model_rsi import ModelCatalogReadPort, TrainerPort
from corsi.contracts.models import (
    AttemptSummary,
    CachedRollout,
    ChangeSummary,
    Decision,
    DiagnosisReport,
    EditReceipt,
    EditTask,
    EvalReport,
    ExperienceInput,
    ExperienceSummary,
    FileChange,
    OperatorContext,
    ParentSelection,
    RolloutPlan,
    ScopeSpec,
    ScopeView,
    Selection,
    TrainTask,
    VersionSummary,
)


class StatePermissionError(PermissionError):
    """Raised when an operator accesses RunState data outside its role boundary."""


class InvalidInsightError(ValueError):
    """Raised when a proposed Insight violates schema, evidence or plain-text locks."""


class LLMClient(Protocol):
    """Unified LLM reasoning port consolidating model invocation and text prompts."""

    async def invoke(self, **kwargs) -> object:
        ...

    def ask(self, prompt: str) -> str:
        ...


class ModelCalls(Protocol):
    """Model access already bound to substrate-owned usage attribution."""

    async def invoke(self, **kwargs) -> object:
        """Invoke the bound model and attribute usage to this operation."""
        ...

    def stream(self, **kwargs) -> AsyncIterator[object]:
        """Stream output from the model bound to this operation."""
        ...


class CandidateWorkspace(Protocol):
    """Scope-visible candidate files; the implementation enforces every write.

    Reads are limited to Editable/Readonly files. Writes and deletions are
    limited to Editable paths, including newly created files. The substrate
    additionally checks the actual diff after the call, even for read-only files.
    No parent directory or permission-rule mutation API is exposed.
    """

    @property
    def parent_id(self) -> str:
        """Return the snapshot ID used to materialize this candidate workspace."""
        ...

    def list_paths(self) -> tuple[str, ...]:
        """Return the paths currently visible under Scope."""
        ...

    def access(self, path: str) -> str:
        """Report editable, readonly or no_access for a project-relative path."""
        ...

    def read_bytes(self, path: str) -> bytes:
        """Read a visible file; inaccessible paths are rejected."""
        ...

    def write_bytes(self, path: str, content: bytes) -> None:
        """Stage bytes at an Editable path for the current attempt."""
        ...

    def delete(self, path: str) -> None:
        """Stage removal of an existing Editable path."""
        ...


@runtime_checkable
class AgentWorker(Protocol):
    """Directory-scoped coding Agent worker port injected via ``ctx.agent``."""

    def run(self, task: str, *, workspace: CandidateWorkspace, **kwargs) -> object:
        ...


ReqT = TypeVar("ReqT", contravariant=True)
ResT = TypeVar("ResT", covariant=True)


class ReadOperator(Protocol[ReqT, ResT]):
    """Physical base protocol for all readonly operators (5 standard + extensions)."""

    permission: ClassVar[Literal["readonly"]] = "readonly"
    execution_mode: ClassVar[Literal["in_process", "subprocess"]] = "in_process"
    required_capabilities: ClassVar[tuple[str, ...]] = ()
    writes_insights: ClassVar[bool] = False
    input_type: ClassVar[type] = object
    output_type: ClassVar[type] = object

    def run(self, request: ReqT, ctx: OperatorContext) -> ResT:
        ...


class EditOperator(Protocol[ReqT, ResT]):
    """Physical base protocol for the sole workspace-mutating operator family."""

    permission: ClassVar[Literal["workspace_write"]] = "workspace_write"
    execution_mode: ClassVar[Literal["subprocess"]] = "subprocess"
    required_capabilities: ClassVar[tuple[str, ...]] = ()
    input_type: ClassVar[type] = object
    output_type: ClassVar[type] = object

    def edit(self, workspace: CandidateWorkspace, request: ReqT, ctx: OperatorContext) -> ResT:
        ...


@dataclass(frozen=True, kw_only=True)
class DiagnoseContext(OperatorContext):
    experiences: tuple[dict, ...] = ()
    record: Callable[[str, object], None] | None = None
    model: ModelCalls | None = None
    ask: Callable[[str], str] | None = None
    history: "HistoryQuery | None" = None
    model_catalog: ModelCatalogReadPort | None = None


class HistoryQuery(Protocol):
    """Read existing run evidence through the current Scope and feedback rules.

    Queries never execute targets, grade artifacts or expose Test evidence.
    """

    def query(self, request: dict) -> dict:
        """Read the requested evidence visible to this operator."""
        ...


@dataclass(frozen=True, kw_only=True)
class OptimizeContext(OperatorContext):
    experiences: tuple[dict, ...] = ()
    history: tuple[AttemptSummary, ...] = ()
    record: Callable[[str, object], None] | None = None
    model: ModelCalls | None = None
    ask: Callable[[str], str] | None = None
    model_catalog: ModelCatalogReadPort | None = None
    trainer: TrainerPort | None = None
    history_query: HistoryQuery | None = None


@dataclass(frozen=True, kw_only=True)
class ExperienceContext(OperatorContext):
    record: Callable[[str, object], None] | None = None
    model: ModelCalls | None = None


class ExperienceOperator(ABC):
    @abstractmethod
    def summarize(self, evidence: ExperienceInput, ctx: ExperienceContext) -> ExperienceSummary:
        """Summarize public evidence; the platform owns persistence and decisions."""


@dataclass(frozen=True, kw_only=True)
class FilterContext(OperatorContext):
    scope: ScopeSpec | None = None
    history: tuple[ChangeSummary, ...] = ()
    record: Callable[[str, object], None] | None = None
    model: ModelCalls | None = None


@dataclass(frozen=True, kw_only=True)
class GateContext(OperatorContext):
    record: Callable[[str, object], None] | None = None


class SelectOperator(ABC):
    permission: ClassVar[Literal["readonly"]] = "readonly"
    execution_mode: ClassVar[Literal["in_process", "subprocess"]] = "in_process"
    writes_insights: ClassVar[bool] = False
    required_capabilities: ClassVar[tuple[str, ...]] = ()

    @abstractmethod
    def select(
        self,
        versions: tuple[VersionSummary, ...],
        history: tuple[AttemptSummary, ...],
        ctx: OperatorContext,
    ) -> Selection | ParentSelection:
        """Choose an eligible parent; history may also describe failed attempts."""

    def run(self, request: object, ctx: OperatorContext) -> Selection | ParentSelection:
        """Bridge orthogonal ``rt.compute`` calls to legacy ``select()`` implementations."""
        explicit_versions = getattr(request, "versions", None)
        if explicit_versions is not None:
            versions = tuple(explicit_versions)
        else:
            derived: list[VersionSummary] = []
            if ctx.state is not None:
                primary_metric = ctx.config.get("primary_metric") if ctx.config else None
                for idx, rec in enumerate(ctx.state.records(tiers=("retained",))):
                    val = ctx.state.val_score(rec.snapshot_id)
                    if val is None or not val.metrics:
                        primary = None
                    elif isinstance(primary_metric, str):
                        primary = val.metrics.get(primary_metric)
                    else:
                        primary = next(iter(val.metrics.values()), None)
                    derived.append(
                        VersionSummary(
                            snapshot_id=rec.snapshot_id,
                            val_score=primary,
                            accepted_order=idx,
                            metrics=dict(val.metrics) if val is not None else {},
                            conditions_id=val.conditions_id if val is not None else None,
                            per_task=dict(val.per_task_scores) if val is not None else {},
                        )
                    )
            versions = tuple(derived)
        history = tuple(getattr(request, "history", ()) or ())
        extra = getattr(request, "extra", None)
        merged_inputs = {**dict(ctx.inputs or {}), **dict(extra)} if extra else ctx.inputs
        if getattr(self, "multiple_parents", False):
            ctx = OptimizeContext(
                call_id=ctx.call_id,
                config=ctx.config,
                inputs=merged_inputs,
                state=ctx.state,
                slot_state=ctx.slot_state,
                llm=ctx.llm,
                agent=ctx.agent,
                trainer=ctx.trainer,
                model_catalog=ctx.model_catalog,
                record=ctx.record,
                model=ctx.llm,
                ask=getattr(ctx.llm, "ask", None),
            )
        elif extra:
            ctx = replace(ctx, inputs=merged_inputs)
        return self.select(versions, history, ctx)


class RolloutOperator(ABC):
    """Plan Train execution or request compatible recorded evidence."""

    permission: ClassVar[Literal["readonly"]] = "readonly"
    execution_mode: ClassVar[Literal["in_process", "subprocess"]] = "in_process"
    writes_insights: ClassVar[bool] = False
    required_capabilities: ClassVar[tuple[str, ...]] = ()

    @abstractmethod
    def plan_rollout(
        self,
        parent: VersionSummary,
        train_tasks: tuple[TrainTask, ...],
        cached_results: tuple[CachedRollout, ...],
        ctx: OperatorContext,
    ) -> RolloutPlan:
        """Request Train tasks or reuse; the substrate executes the valid plan."""

    def run(self, request: object, ctx: OperatorContext) -> RolloutPlan:
        """Bridge orthogonal ``rt.compute`` calls to legacy ``plan_rollout()`` implementations."""
        parent_id = getattr(request, "parent_id", "")
        explicit_tasks = getattr(request, "tasks", None)
        if explicit_tasks is not None:
            tasks = tuple(explicit_tasks)
        else:
            task_ids = tuple(getattr(request, "task_ids", ()) or ())
            tasks = tuple(TrainTask(task_id=tid, prompt="") for tid in task_ids)
        cached = tuple(getattr(request, "cached_results", None) or ())
        extra = getattr(request, "extra", None)
        if extra:
            ctx = replace(ctx, inputs={**dict(ctx.inputs or {}), **dict(extra)})
        return self.plan_rollout(VersionSummary(snapshot_id=parent_id), tasks, cached, ctx)


class DiagnoseOperator(ABC):
    """Interpret public Train evidence for the selected parent."""

    permission: ClassVar[Literal["readonly"]] = "readonly"
    execution_mode: ClassVar[Literal["in_process", "subprocess"]] = "subprocess"
    writes_insights: ClassVar[bool] = False
    required_capabilities: ClassVar[tuple[str, ...]] = ()

    # Formats this operator guarantees for DiagnosisReport.plan on success.
    provided_plan_formats: tuple[str, ...] = ()

    @abstractmethod
    def diagnose(
        self,
        parent: ScopeView,
        rollout: EvalReport,
        ctx: DiagnoseContext,
    ) -> DiagnosisReport:
        """Explain Train feedback using only the visible parent files."""

    def run(self, request: object, ctx: OperatorContext) -> DiagnosisReport:
        """Bridge orthogonal ``rt.compute`` calls to legacy ``diagnose()`` implementations."""
        parent = request.parent  # type: ignore[attr-defined]
        rollout = getattr(request, "rollout", None)
        report = getattr(rollout, "report", rollout)
        extra = getattr(request, "extra", None)
        merged_inputs = {**dict(ctx.inputs or {}), **dict(extra)} if extra else ctx.inputs
        if isinstance(ctx, DiagnoseContext):
            if extra:
                ctx = replace(ctx, inputs=merged_inputs)
        else:
            ctx = DiagnoseContext(
                call_id=ctx.call_id,
                config=ctx.config,
                inputs=merged_inputs,
                state=ctx.state,
                slot_state=ctx.slot_state,
                llm=ctx.llm,
                agent=ctx.agent,
                trainer=ctx.trainer,
                model_catalog=ctx.model_catalog,
                record=ctx.record,
                model=ctx.llm,
                ask=getattr(ctx.llm, "ask", None),
            )
        return self.diagnose(parent, report, ctx)


class OptimizeOperator(ABC):
    """Modify the candidate through Scope-checked file capabilities."""

    permission: ClassVar[Literal["workspace_write"]] = "workspace_write"
    execution_mode: ClassVar[Literal["subprocess"]] = "subprocess"
    required_capabilities: ClassVar[tuple[str, ...]] = ()

    @abstractmethod
    def optimize(
        self,
        candidate: CandidateWorkspace,
        diagnosis: DiagnosisReport,
        ctx: OptimizeContext,
    ) -> None:
        """Edit candidate files; the substrate determines all actual changes."""

    def edit(
        self,
        workspace: CandidateWorkspace,
        request: EditTask | DiagnosisReport,
        ctx: OperatorContext,
    ) -> EditReceipt:
        """Bridge orthogonal ``rt.edit`` calls to legacy ``optimize()`` implementations."""
        if isinstance(request, EditTask):
            feedback = "\n".join(request.feedback)
            summary = f"{request.instruction}\n{feedback}".strip()
            diagnosis = DiagnosisReport(parent_snapshot_id=workspace.parent_id, summary=summary)
        else:
            diagnosis = request
        if not isinstance(ctx, OptimizeContext):
            ctx = OptimizeContext(
                call_id=ctx.call_id,
                config=ctx.config,
                inputs=ctx.inputs,
                state=ctx.state,
                slot_state=ctx.slot_state,
                llm=ctx.llm,
                agent=ctx.agent,
                trainer=ctx.trainer,
                model_catalog=ctx.model_catalog,
                record=ctx.record,
                model=ctx.llm,
                ask=getattr(ctx.llm, "ask", None),
            )
        self.optimize(workspace, diagnosis, ctx)
        return EditReceipt(summary=diagnosis.summary[:200])


class FilterOperator(ABC):
    """Check whether a candidate may proceed to formal evaluation."""

    permission: ClassVar[Literal["readonly"]] = "readonly"
    execution_mode: ClassVar[Literal["in_process", "subprocess"]] = "in_process"
    writes_insights: ClassVar[bool] = False
    required_capabilities: ClassVar[tuple[str, ...]] = ()

    @abstractmethod
    def check(
        self,
        parent: ScopeView,
        candidate: ScopeView,
        diff: tuple[FileChange, ...],
        rollout: EvalReport,
        ctx: FilterContext,
    ) -> Decision:
        """Decide whether the candidate may proceed to formal evaluation."""

    def run(self, request: object, ctx: OperatorContext) -> Decision:
        """Bridge orthogonal ``rt.compute`` calls to legacy ``check()`` implementations."""
        parent = request.parent  # type: ignore[attr-defined]
        candidate = request.candidate  # type: ignore[attr-defined]
        diff_obj = getattr(request, "diff", ())
        diff = getattr(diff_obj, "files", diff_obj)
        rollout = getattr(request, "rollout", None)
        report = getattr(rollout, "report", rollout)
        extra = getattr(request, "extra", None)
        merged_inputs = {**dict(ctx.inputs or {}), **dict(extra)} if extra else ctx.inputs
        if isinstance(ctx, FilterContext):
            if extra:
                ctx = replace(ctx, inputs=merged_inputs)
        else:
            ctx = FilterContext(
                call_id=ctx.call_id,
                config=ctx.config,
                inputs=merged_inputs,
                state=ctx.state,
                slot_state=ctx.slot_state,
                llm=ctx.llm,
                agent=ctx.agent,
                trainer=ctx.trainer,
                model_catalog=ctx.model_catalog,
                record=ctx.record,
                scope=getattr(getattr(ctx, "state", None), "scope_spec", None),
                model=ctx.llm,
            )
        return self.check(parent, candidate, diff, report, ctx)


class GateOperator(ABC):
    """Admit candidates using comparable formal evaluation results."""

    permission: ClassVar[Literal["readonly"]] = "readonly"
    execution_mode: ClassVar[Literal["in_process", "subprocess"]] = "in_process"
    writes_insights: ClassVar[bool] = False
    required_capabilities: ClassVar[tuple[str, ...]] = ()

    @abstractmethod
    def decide(
        self,
        candidate_val: EvalReport,
        parent_val: EvalReport,
        ctx: OperatorContext,
    ) -> Decision:
        """Decide using validated comparable reports; never write formal state."""

    def run(self, request: object, ctx: OperatorContext) -> Decision:
        """Bridge orthogonal ``rt.compute`` calls to legacy ``decide()`` implementations."""
        from corsi.contracts.models import ValScore
        from corsi.contracts.validation import InvalidEvaluationResult

        cand_val = request.candidate_val  # type: ignore[attr-defined]
        parent_val = request.parent_val  # type: ignore[attr-defined]
        if isinstance(cand_val, ValScore) and isinstance(parent_val, ValScore):
            has_cond = bool(cand_val.conditions_id or parent_val.conditions_id)
            if has_cond and cand_val.conditions_id != parent_val.conditions_id:
                raise InvalidEvaluationResult("Candidate and parent validation conditions_id mismatch")

        def _as_report(value: object) -> object:
            if not isinstance(value, ValScore):
                return value
            primary = ctx.config.get("primary_metric") if ctx.config else None
            conditions = {"conditions_id": value.conditions_id}
            if primary is not None:
                conditions["primary_metric"] = primary
            return {
                "snapshot_id": value.snapshot_id,
                "evaluation_id": value.evaluation_id,
                "split": "val",
                "complete": True,
                "metrics": dict(value.metrics),
                "conditions": conditions,
                "items": [],
            }

        extra = getattr(request, "extra", None)
        merged_inputs = {**dict(ctx.inputs or {}), **dict(extra)} if extra else ctx.inputs
        if isinstance(ctx, GateContext):
            gate_ctx = replace(ctx, inputs=merged_inputs) if extra else ctx
        else:
            gate_ctx = GateContext(
                call_id=ctx.call_id,
                config=ctx.config,
                inputs=merged_inputs,
                state=ctx.state,
                slot_state=ctx.slot_state,
                llm=ctx.llm,
                agent=ctx.agent,
                trainer=ctx.trainer,
                model_catalog=ctx.model_catalog,
                record=ctx.record,
            )
        cand_report = _as_report(cand_val)
        parent_report = _as_report(parent_val)
        pairwise_report = getattr(request, "pairwise_report", None)
        decide_paired = getattr(self, "decide_paired", None)
        if pairwise_report is not None and callable(decide_paired):
            return decide_paired(cand_report, parent_report, pairwise_report, gate_ctx)
        return self.decide(cand_report, parent_report, gate_ctx)  # type: ignore[arg-type]


class PairwiseEvaluator(ABC):
    """Optional evaluation port (``evaluation.pairwise``): compare candidate with parent directly.

    Receives the frozen Benchmark preparation in its own runtime binding. Returns a JSON object
    with a
    string ``outcome``; an optional ``token_usage`` object ``{usage, provider, model}`` is metered
    as ``grading_usage``. The kernel archives the report and passes it to the Gate.
    """

    @abstractmethod
    def compare(self, parent: str, candidate: str, *, context: dict) -> dict:
        """Compare two recorded snapshot IDs of this run; never write formal state."""


class PairedGateOperator(Protocol):
    """Optional Gate protocol used when a pairwise evaluator is configured; otherwise ``decide``."""

    def decide_paired(
        self,
        candidate_gate: EvalReport,
        parent_gate: EvalReport,
        pairwise: dict,
        ctx: OperatorContext,
    ) -> Decision:
        """Decide admission using both gate reports and their pairwise comparison."""
        ...


def resolve_operator_method(operator: object, method_name: str) -> Callable[..., object] | None:
    """Resolve a direct operator method or bridge a duck-typed legacy six-operator method."""
    direct = getattr(operator, method_name, None)
    if callable(direct):
        return direct
    if method_name == "edit" and callable(getattr(operator, "optimize", None)):
        return partial(OptimizeOperator.edit, operator)
    if method_name == "run":
        for attr, bridge in (
            ("select", SelectOperator.run),
            ("plan_rollout", RolloutOperator.run),
            ("diagnose", DiagnoseOperator.run),
            ("check", FilterOperator.run),
            ("decide", GateOperator.run),
            ("decide_paired", GateOperator.run),
        ):
            if callable(getattr(operator, attr, None)):
                return partial(bridge, operator)
    return None
