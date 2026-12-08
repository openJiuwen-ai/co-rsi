"""Constrained automatic repair, real hotfix consumption, and crash reconciliation."""

import copy
import json

import pytest

from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.recipe import normalize_recipe
from corsi.run import hotfix
from corsi.run.meta_agent.controller import Monitor
from corsi.run.meta_agent.policy import check_patch


@pytest.fixture
def setup(recipe_config, tmp_path, local_component_checks):
    recipe_config["loop"]["max_attempts"] = 10
    recipe = normalize_recipe(recipe_config, base_dir=tmp_path)
    run = tmp_path / "run"
    with create_run(recipe, run_dir=run):
        pass
    config = dict(
        metric="score",
        direction="maximize",
        plateau_rounds=2,
        observe_rounds=2,
        stall_seconds=30,
        queued_seconds=30,
        allow={"loop.stage_timeout": dict(group="timeouts", min=1, max=120, max_relative=0.2)},
    )
    # The canonical stage timeout is a float after Recipe normalization.
    config["allow"]["loop.stage_timeout"]["step"] = 1
    observed = dict(
        cursor=1,
        failures=[],
        rounds=[],
        successful_rounds=[],
        scores=[],
        active=False,
        overdue=False,
        uncertain=False,
        terminal=False,
    )

    def read(path, metric, now):
        directory, identity = hotfix.locate(path)
        control = hotfix.inspect(path)
        effective, _, _ = hotfix._effective(identity, control["revisions"])
        return dict(
            observed,
            run_id=identity["run_id"],
            effective=effective,
            revision=len(control["revisions"]),
            requests=control["revisions"],
            pins=control["rounds"],
        )

    proposal = dict(
        hypothesis="Stage timeout is too small", expected_effect="Fewer timeouts", patch={"loop": {"stage_timeout": 66}}
    )
    calls = []

    def diagnose(observation, trigger):
        calls.append(trigger)
        return copy.deepcopy(proposal)

    monitor = Monitor(run, tmp_path / "meta", config, read=read, diagnose=diagnose)
    return monitor, observed, calls, proposal


def test_next_round_pin_and_effect_window(setup):
    monitor, obs, calls, _ = setup
    obs["scores"] = [dict(round=0, score=1)]
    assert monitor.tick(now=0)["status"] == "healthy"
    obs["active"] = True
    assert monitor.tick(now=60)["status"] == "healthy"
    obs["active"] = False
    result = monitor.tick(now=61)
    assert result["status"] == "queued", result
    assert calls == ["stalled"]
    assert monitor.tick(now=92)["status"] == "queued_stalled"
    assert len(hotfix.inspect(monitor.run)["revisions"]) == 1
    from corsi.orchestration.runtime import OrchestrationRuntime

    with resume_run(monitor.run) as run:
        runtime = OrchestrationRuntime(run._kernel)
        runtime.begin_round("default", 0)
        assert run._kernel.config["stage_timeout"] == 66
    assert monitor.tick(now=93)["status"] == "applied"
    obs["rounds"] = [1]
    obs["scores"] = [dict(round=1, score=2)]
    assert monitor.tick(now=94)["status"] == "observing"
    obs["rounds"] = [1, 2]
    obs["scores"].append(dict(round=2, score=3))
    assert monitor.tick(now=95)["status"] == "improved"
    assert calls == ["stalled"]


def test_submit_crash_reconciles_without_duplicate(setup):
    monitor, obs, calls, _ = setup
    monitor.tick(now=0)

    def crash(*args, **kwargs):
        hotfix.submit(*args, **kwargs)
        raise KeyboardInterrupt()

    monitor.submit = crash
    with pytest.raises(KeyboardInterrupt):
        monitor.tick(now=40)
    monitor.submit = hotfix.submit
    assert monitor.tick(now=41)["status"] == "queued"
    assert len(hotfix.inspect(monitor.run)["revisions"]) == 1
    assert calls == ["stalled"]


@pytest.mark.parametrize(
    "change, expected",
    [
        ({"cursor": 3}, "queued"),
        ({"cursor": 3, "rounds": [1]}, "queued"),
        ({"cursor": 3, "rounds": [1], "successful_rounds": [1]}, "conflict"),
        ({"uncertain": True}, "conflict"),
        ({"terminal": True}, "conflict"),
        ({"manual_revision": True}, "conflict"),
    ],
)
def test_exception_diagnosis_allows_intermediate_progress_only(setup, change, expected):
    monitor, obs, calls, _ = setup
    monitor.tick(now=0)
    obs["failures"] = ["failure-1"]
    diagnose = monitor.diagnose

    def advancing(observation, trigger):
        proposal = diagnose(observation, trigger)
        if change.get("manual_revision"):
            hotfix.submit(monitor.run, {"loop": {"max_retries": 3}}, expected_revision=0)
        else:
            obs.update(change)
        return proposal

    monitor.diagnose = advancing
    assert monitor.tick(now=1)["status"] == expected
    assert calls == ["exception"]
    requests = hotfix.inspect(monitor.run)["revisions"]
    assert len(requests) == int(expected == "queued" or change.get("manual_revision", False))


def test_terminal_only_diagnoses_and_other_workspace_rejected(setup, tmp_path):
    monitor, obs, calls, _ = setup
    obs["terminal"] = True
    assert monitor.tick(now=0)["status"] == "terminal"
    monitor.tick(now=100)
    assert calls == ["terminal"]
    assert not hotfix.inspect(monitor.run)["revisions"]
    other = Monitor(monitor.run, tmp_path / "other", monitor.config, read=monitor.read)
    with pytest.raises(ValueError, match="another meta"):
        other.tick(now=100)


def test_plateau_rejection_and_failure_dedup(setup):
    monitor, obs, calls, proposal = setup
    obs["scores"] = [dict(round=i, score=1) for i in range(3)]
    obs["rounds"] = [1, 2]
    proposal["patch"] = {"loop": {"budget": {"token_limit": 100}}}
    assert monitor.tick(now=0)["status"] == "diagnosis_failed"
    assert monitor.tick(now=1)["status"] == "healthy"
    assert calls == ["plateau"]
    obs["failures"] = ["failure-1"]
    monitor.tick(now=2)
    monitor.tick(now=3)
    assert calls == ["plateau", "exception"]
    assert not hotfix.inspect(monitor.run)["revisions"]


@pytest.mark.parametrize(
    "patch",
    [
        {"loop": {"stage_timeout": 90}},
        {"loop": {"stage_timeout": True}},
        {"loop": {"max_retries": 3}},
        {"worker": {"model_name": "replacement"}},
    ],
)
def test_policy_rejects_large_or_unauthorized_changes(patch):
    before = dict(loop=dict(stage_timeout=60, max_retries=2), worker=dict(model_name="original"))
    after = hotfix.merge(before, patch)
    policy = {"loop.stage_timeout": dict(group="time", min=1, max=120, step=1)}
    with pytest.raises(ValueError):
        check_patch(before, after, patch, policy)


def test_managed_diagnosis_uses_local_text_worker_and_retains_usage(setup, tmp_path, monkeypatch):
    from corsi.run.meta_agent.diagnosis import diagnose
    from tests.support.liteagent_http import provider

    monitor, _, _, _ = setup

    def reply(response):
        response["choices"][0]["message"]["content"] = json.dumps(
            dict(hypothesis="Insufficient evidence", expected_effect="Continue observing", patch={})
        )

    with provider(transform=reply) as (model, calls):
        monkeypatch.setenv("META_TEST_KEY", model["api_key"])
        worker = dict(
            provider="openai",
            model_name=model["model_name"],
            client=dict(
                module="corsi.substrate.metering.model_client",
                name="AgentCoreClient",
                config=dict(
                    model=model["model_name"],
                    client_provider="OpenAI",
                    api_base=model["base_url"],
                    api_key_env="META_TEST_KEY",
                    max_tokens=128,
                    timeout=10,
                ),
            ),
        )
        config = dict(monitor.config, diagnosis=dict(worker=worker, timeout=45, token_limit=1024))
        observation = monitor.read(monitor.run, "score", 0)
        out = tmp_path / "diagnostic"
        assert diagnose(out, config, observation, "stalled")["patch"] == {}
        assert len(calls) == 1
        assert list(out.glob("*/usage/*.json"))
        assert not any("local-test-key" in p.read_text(errors="replace") for p in out.rglob("*.json"))


def test_manual_revision_ends_attribution_and_pending_exception_blocks(setup):
    monitor, obs, calls, _ = setup
    monitor.tick(now=0)
    monitor.tick(now=40)
    from corsi.orchestration.runtime import OrchestrationRuntime

    with resume_run(monitor.run) as run:
        OrchestrationRuntime(run._kernel).begin_round("default", 0)
    assert monitor.tick(now=41)["status"] == "applied"
    obs["failures"] = ["new-failure"]
    assert monitor.tick(now=42)["status"] == "repair_blocked"
    assert monitor.tick(now=43)["status"] == "repair_blocked"
    hotfix.submit(monitor.run, {"loop": {"max_retries": 3}}, expected_revision=1)
    result = monitor.tick(now=44)
    assert result["status"] == "inconclusive" and result["pending"] is None
    assert calls == ["stalled"]


def test_policy_effective_delta_group_and_integer_step():
    before = dict(loop=dict(stage_timeout=60, max_retries=0))
    policy = {
        "loop.stage_timeout": dict(group="time", min=1, max=100, step=1),
        "loop.max_retries": dict(group="retry", min=0, max=2, step=1),
    }
    patch = {"loop": {"max_retries": 1}}
    assert check_patch(before, hotfix.merge(before, patch), patch, policy)
    patch = {"loop": {"max_retries": 1, "stage_timeout": 66}}
    with pytest.raises(ValueError, match="group"):
        check_patch(before, hotfix.merge(before, patch), patch, policy)
    patch = {"loop": {"stage_timeout": 66}}
    after = hotfix.merge(before, patch)
    after["loop"]["max_retries"] = 1
    with pytest.raises(ValueError, match="implicit"):
        check_patch(before, after, patch, policy)


def test_flat_model_proposal_is_canonicalized_without_aliases():
    from corsi.run.meta_agent.policy import canonical_patch

    policy = {"loop.max_retries": dict(group="retry", min=0, max=1, step=1)}
    patch = canonical_patch({"loop.max_retries": 1}, policy)
    assert patch == {"loop": {"max_retries": 1}}
    before = dict(loop=dict(max_retries=0))
    assert check_patch(before, hotfix.merge(before, patch), patch, policy)
    for invalid in (
        {"loop.max_retries": 1, "loop": {"max_retries": 0}},
        {"worker.model_name": "replacement"},
        {"loop.max_retries": {"x": 1}},
    ):
        with pytest.raises(ValueError):
            canonical_patch(invalid, policy)


def test_real_archive_observation_and_cli_status(setup, tmp_path, capsys):
    import yaml

    from corsi.cli import main
    from corsi.run.meta_agent.observation import observe

    monitor, _, _, _ = setup
    value = observe(monitor.run, "score", 0)
    assert value["cursor"] == 0 and not value["terminal"] and not value["uncertain"]
    request = monitor.run / "executions" / "active-check"
    request.mkdir(parents=True)
    (request / "request.json").write_text(json.dumps(dict(deadline=100)))
    assert observe(monitor.run, "score", 1)["active"]
    assert observe(monitor.run, "score", 101)["overdue"]
    (request / "finished.json").write_text("{}")
    assert not observe(monitor.run, "score", 101)["overdue"]
    config = tmp_path / "meta.yaml"
    config.write_text(yaml.safe_dump(monitor.config))
    assert (
        main(
            [
                "meta-agent",
                "tick",
                "--output",
                str(monitor.run),
                "--workspace",
                str(monitor.directory),
                "--config",
                str(config),
            ]
        )
        == 0
    )
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "healthy"
    assert (
        main(
            [
                "meta-agent",
                "status",
                "--output",
                str(monitor.run),
                "--workspace",
                str(monitor.directory),
                "--config",
                str(config),
            ]
        )
        == 0
    )
    assert json.loads(capsys.readouterr().out)["status"] == "healthy"


def test_unreadable_evidence_is_recorded_and_later_tick_recovers(setup):
    monitor, _, calls, _ = setup
    read = monitor.read

    def unavailable(*args):
        raise OSError("partial archive")

    monitor.read = unavailable
    assert monitor.tick(now=0)["status"] == "evidence_unavailable"
    monitor.read = read
    assert monitor.tick(now=1)["status"] == "healthy"
    assert calls == []


def test_manual_queued_patch_is_not_stacked_with_automatic_patch(setup):
    monitor, obs, calls, _ = setup
    monitor.tick(now=0)
    hotfix.submit(monitor.run, {"loop": {"max_retries": 3}}, expected_revision=0)
    obs["failures"] = ["new-failure"]
    assert monitor.tick(now=40)["status"] == "external_revision_queued"
    assert calls == []


def test_final_test_and_raw_target_failures_are_not_tuning_feedback():
    from corsi.run.meta_agent.observation import failure_events

    events = [
        dict(event=dict(kind=kind, purpose=purpose, status="failed", record_id=str(i)))
        for i, (kind, purpose) in enumerate(
            [
                ("call_result", "test"),
                ("stage_result", "test"),
                ("evaluation_recorded", "test"),
                ("stage_result", "val"),
            ]
        )
    ]
    assert [e["record_id"] for e in failure_events(events)] == ["3"]


def test_failures_use_their_own_round_revision():
    from corsi.run.meta_agent.observation import failure_revisions

    failures = [
        dict(record_id="old", attempt_id="attempt-0"),
        dict(record_id="new", attempt_id="attempt-1"),
        dict(record_id="unknown", attempt_id="missing"),
    ]
    rounds = [
        dict(round=1, branches=[dict(attempt_id="attempt-0")]),
        dict(round=2, branches=[dict(attempt_id="attempt-1")]),
    ]
    pins = [dict(key="hotfix:round:default:0", revisions=[]), dict(key="hotfix:round:default:1", revisions=[1])]
    assert failure_revisions(failures, rounds, pins) == dict(old=[], new=[1], unknown=None)


def test_pre_patch_failure_does_not_block_observation(setup):
    monitor, obs, _, _ = setup
    monitor.tick(now=0)
    monitor.tick(now=40)
    from corsi.orchestration.runtime import OrchestrationRuntime

    with resume_run(monitor.run) as run:
        OrchestrationRuntime(run._kernel).begin_round("default", 1)
    assert monitor.tick(now=41)["status"] == "applied"
    obs.update(failures=["old-failure"], failure_revisions={"old-failure": []})
    assert monitor.tick(now=42)["status"] == "observing"
    obs.update(failures=["old-failure", "new-failure"], failure_revisions={"old-failure": [], "new-failure": [1]})
    assert monitor.tick(now=43)["status"] == "repair_blocked"


def test_hotfix_preview_is_read_only_and_checks_revision(setup):
    monitor, _, _, proposal = setup
    before = hotfix.configuration(monitor.run)
    preview = hotfix.preview(monitor.run, proposal["patch"], expected_revision=0)
    assert preview["before"] == before
    assert preview["after"]["loop"]["stage_timeout"] == 66
    assert hotfix.configuration(monitor.run) == before
    assert not hotfix.inspect(monitor.run)["revisions"]
    hotfix.submit(monitor.run, proposal["patch"], expected_revision=0)
    assert hotfix.configuration(monitor.run)["loop"]["stage_timeout"] == 66
    with pytest.raises(ValueError, match="revision changed"):
        hotfix.preview(monitor.run, {"loop": {"stage_timeout": 67}}, expected_revision=0)
