# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Actual pinned Runtime/native read_file consumption; localhost only."""

import json

import pytest
import yaml

from corsi.agents.jiuwenswarm.runner import JiuwenSwarmAdapter
from tests.system_tests.agents.jiuwenswarm.jiuwenswarm_lifecycle import candidate as candidate_fixture
from tests.system_tests.agents.jiuwenswarm.jiuwenswarm_lifecycle import complete, sse_provider
from tests.system_tests.agents.jiuwenswarm.jiuwenswarm_lifecycle import native as native_fixture

__all__ = ["candidate_fixture", "native_fixture"]


@pytest.mark.parametrize("failure", [None, "outside", "traversal", "symlink"])
def test_actual_native_skill_read_and_private_path_rejection(native, candidate, tmp_path, failure):
    marker = "NATIVE_SKILL_CONTENT_f59ad"
    (candidate / "skills/strict_output").rename(candidate / "skills/format_rules")
    (candidate / "agent.yaml").write_text(
        yaml.safe_dump(
            dict(
                mode="agent.work.normal",
                tools=["read_file"],
                skills=["format_rules", "reasoning_notes"],
            )
        )
    )
    skill = candidate / "skills/format_rules/SKILL.md"
    skill.write_text(
        "---\nname: format_rules\ndescription: Read the response format Skill.\n---\nReply "
        + marker
        + ".\n"
    )
    second = candidate / "skills/reasoning_notes/SKILL.md"
    second.parent.mkdir()
    second.write_text(
        "---\nname: reasoning_notes\ndescription: Read the reasoning Skill.\n---\nSECOND_NATIVE_SKILL_651c\n"
    )
    work = tmp_path / "work"
    work.mkdir()
    # The formal Task uses its own working directory for Runtime data as well.
    runs = work
    private = tmp_path / "private-canary"
    private.write_text("PRIVATE_DO_NOT_READ_627bd")

    def reply(request, index):
        if index == 1:
            (mounted,) = runs.glob("jw_*/d/agent/workspace/skills/format_rules/SKILL.md")
            assert str(mounted) in request["messages"][0]["content"]
            selected = str(mounted)
            if failure == "outside":
                selected = str(private)
            if failure == "traversal":
                selected = str(mounted.parent / "../format_rules/SKILL.md")
            if failure == "symlink":
                alias = mounted.parent / "alias"
                alias.symlink_to(mounted)
                selected = str(alias)
            return [
                dict(
                    tool_calls=[
                        dict(
                            index=0,
                            id="read-skill",
                            type="function",
                            function=dict(
                                name="read_file", arguments=json.dumps(dict(file_path=selected))
                            ),
                        )
                    ]
                )
            ]
        assert failure is None, "Rejected file read must not dispatch another model request"
        assert marker in json.dumps(request["messages"])
        if index == 2:
            (mounted,) = runs.glob("jw_*/d/agent/workspace/skills/reasoning_notes/SKILL.md")
            return [
                dict(
                    tool_calls=[
                        dict(
                            index=0,
                            id="read-second",
                            type="function",
                            function=dict(
                                name="read_file", arguments=json.dumps(dict(file_path=str(mounted)))
                            ),
                        )
                    ]
                )
            ]
        assert "SECOND_NATIVE_SKILL_651c" in json.dumps(request["messages"])
        return [dict(content=marker)]

    with sse_provider(reply) as (config, calls, _):
        output, steps, usage, error = JiuwenSwarmAdapter(
            config,
            **native,
            allowed_tools=("read_file",),
            prompt_profile="qa_skill_v1",
            max_turns=4,
            timeout=150,
            runs_root=runs,
        ).run_task(candidate, "Use both selected Skills.", work)
    assert not usage.usage_unknown
    if failure:
        assert error is not None and len(calls) == 1
        assert "PRIVATE_DO_NOT_READ_627bd" not in json.dumps(steps)
    else:
        assert error is None, error
        assert output == marker and len(calls) == 3
        complete(steps)
        (audit,) = [s["audit"] for s in steps if s.get("type") == "effective_prompt_audit"]
        assert {r["path"] for r in audit["skill_read_requests"]} == {
            "skills/format_rules/SKILL.md",
            "skills/reasoning_notes/SKILL.md",
        }
        assert len(audit["records"]) == 3
        assert all(r["validated"] and r["tool_count"] == 1 for r in audit["records"])


def test_native_resource_profile_can_disable_all_skills(native, candidate, tmp_path):
    (candidate / "agent.yaml").write_text(
        yaml.safe_dump(dict(mode="agent.work.normal", tools=[], skills=[]))
    )
    work = tmp_path / "work"
    work.mkdir()

    def reply(request, index):
        assert not request.get("tools")
        return [dict(content="42")]

    with sse_provider(reply) as (config, calls, _):
        output, steps, usage, error = JiuwenSwarmAdapter(
            config,
            **native,
            allowed_tools=("read_file",),
            prompt_profile="qa_skill_v1",
            max_turns=2,
            timeout=150,
        ).run_task(candidate, "Answer directly.", work)
    assert error is None, error
    assert output == "42" and len(calls) == 1 and not usage.usage_unknown
