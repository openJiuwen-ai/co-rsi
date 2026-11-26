# Built-in operators

Look up the name bound by a recipe under each stage.

| Stage | Registered name | Implementation |
|---|---|---|
| batch_score | `full_train_batch_scorer` | [FullTrainBatchScorer](../../../library/operators/score/full_train_batch_scorer.py) |
| diagnose | `ace_playbook_reflector` | [ACEPlaybookReflector](../../../library/operators/diagnose/ace_playbook_reflector.py) |
| diagnose | `ace_reflection` | [ACEReflectionDiagnoser](../../../library/operators/diagnose/ace_reflection_diagnoser.py) |
| diagnose | `ahe_debugger` | [AHEDebugger](../../../library/operators/diagnose/ahe_debugger.py) |
| diagnose | `artifact_agent_diagnoser` | [ArtifactAgentDiagnoser](../../../library/operators/diagnose/artifact.py) |
| diagnose | `artifact_diagnoser` | [ArtifactDiagnoser](../../../library/operators/diagnose/artifact.py) |
| diagnose | `gepa_reflection` | [GEPAReflectionDiagnoser](../../../library/operators/diagnose/gepa_reflection_diagnoser.py) |
| diagnose | `opro_history` | [OPROHistoryDiagnoser](../../../library/operators/diagnose/opro_history_diagnoser.py) |
| diagnose | `raw_passthrough` | [RawPassthrough](../../../library/operators/diagnose/raw_passthrough.py) |
| diagnose | `structured_rca_diagnoser` | [StructuredRCADiagnoser](../../../library/operators/diagnose/structured_rca_diagnoser.py) |
| experience | `facts_only` | [FactsOnlyExperience](../../../library/operators/experience/summary.py) |
| experience | `model_summary` | [ModelExperience](../../../library/operators/experience/summary.py) |
| filter | `ace_playbook_guard` | [ACEPlaybookGuard](../../../library/operators/filter/ace_playbook_guard.py) |
| filter | `ahe_manifest_guard` | [AHEManifestGuard](../../../library/operators/filter/ahe_manifest_guard.py) |
| filter | `candidate_dedup` | [CandidateDedupFilter](../../../library/operators/filter/candidate_dedup.py) |
| filter | `declared_change_paths` | [DeclaredChangePathsFilter](../../../library/operators/filter/declared_change_paths.py) |
| filter | `gepa_minibatch_guard` | [GEPAMinibatchGuard](../../../library/operators/filter/gepa_minibatch_guard.py) |
| filter | `novelty_and_minibatch_guard` | [NoveltyAndMinibatchGuard](../../../library/operators/filter/novelty_and_minibatch_guard.py) |
| filter | `rrsi_critic` | [RRSICritic](../../../library/operators/filter/rrsi_critic.py) |
| filter | `syntax_check` | [SyntaxCheck](../../../library/operators/filter/syntax_check.py) |
| filter | `task_function_filter` | [TaskFunctionFilter](../../../library/operators/filter/task_function.py) |
| gate | `ahe_attribution_gate` | [AHEAttributionGate](../../../library/operators/gate/ahe_attribution_gate.py) |
| gate | `group_lexicographic` | [GroupLexicographic](../../../library/operators/gate/group_lexicographic.py) |
| gate | `population_admission_gate` | [PopulationAdmissionGate](../../../library/operators/gate/population_admission_gate.py) |
| gate | `retention_cost_gate` | [RetentionCostGate](../../../library/operators/gate/retention_cost_gate.py) |
| gate | `rrsi_gate` | [RRSIGate](../../../library/operators/gate/rrsi_gate.py) |
| gate | `simple_hillclimb_gate` | [SimpleHillclimbGate](../../../library/operators/gate/simple_hillclimb_gate.py) |
| gate | `task_function_gate` | [TaskFunctionGate](../../../library/operators/gate/task_function.py) |
| optimize | `ace_playbook` | [ACEPlaybookMutator](../../../library/operators/optimize/ace_playbook_mutator.py) |
| optimize | `ace_playbook_updater` | [ACEPlaybookUpdater](../../../library/operators/optimize/ace_playbook_updater.py) |
| optimize | `agentic_mutator` | [AgenticMutator](../../../library/operators/optimize/agentic_mutator.py) |
| optimize | `ahe_agentic_mutator` | [AHEAgenticMutator](../../../library/operators/optimize/ahe_agentic_mutator.py) |
| optimize | `ahe_miniagent_mutator` | [AHEMiniAgentMutator](../../../library/operators/optimize/ahe_miniagent_mutator.py) |
| optimize | `artifact_agent` | [ArtifactAgent](../../../library/operators/optimize/artifact.py) |
| optimize | `artifact_patch` | [ArtifactPatch](../../../library/operators/optimize/artifact.py) |
| optimize | `artifact_single_agent` | [ArtifactSingleAgent](../../../library/operators/optimize/artifact_single.py) |
| optimize | `artifact_single_patch` | [ArtifactSinglePatch](../../../library/operators/optimize/artifact_single.py) |
| optimize | `artifact_single_session` | [ArtifactSingleSession](../../../library/operators/optimize/artifact_single.py) |
| optimize | `direct_llm_patch` | [DirectLLMPatch](../../../library/operators/optimize/direct_llm_patch.py) |
| optimize | `gepa_instruction` | [GEPAInstructionMutator](../../../library/operators/optimize/gepa_instruction_mutator.py) |
| optimize | `opro_instruction` | [OPROInstructionMutator](../../../library/operators/optimize/opro_instruction_mutator.py) |
| optimize | `rrsi_patch` | [RRSIPatch](../../../library/operators/optimize/rrsi_patch.py) |
| optimize | `targeted_component_mutator` | [TargetedComponentMutator](../../../library/operators/optimize/targeted_component_mutator.py) |
| rollout | `ace_task_stream_sampler` | [ACETaskStreamSampler](../../../library/operators/rollout/ace_task_stream_sampler.py) |
| rollout | `cached_failure_sampler` | [CachedFailureSampler](../../../library/operators/rollout/cached_failure_sampler.py) |
| rollout | `full_or_random_sampler` | [FullOrRandomSampler](../../../library/operators/rollout/full_or_random_sampler.py) |
| rollout | `gepa_minibatch_sampler` | [GEPAMinibatchSampler](../../../library/operators/rollout/gepa_minibatch_sampler.py) |
| select | `ace_current_selector` | [ACECurrentSelector](../../../library/operators/select/ace_current_selector.py) |
| select | `ahe_current_selector` | [AHECurrentSelector](../../../library/operators/select/ahe_current_selector.py) |
| select | `gepa_pareto_selector` | [GEPAParetoSelector](../../../library/operators/select/gepa_pareto_selector.py) |
| select | `greedy_best` | [GreedyBest](../../../library/operators/select/greedy_best.py) |
| select | `latest_accepted` | [LatestAccepted](../../../library/operators/select/latest_accepted.py) |
| select | `pareto_selector` | [ParetoSelector](../../../library/operators/select/pareto_selector.py) |
