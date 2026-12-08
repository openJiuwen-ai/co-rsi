# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import pytest

from library.algorithms.ace.config import normalize_ace
from library.algorithms.ace.operators.optimize.ace_playbook_updater import add, tally

pytestmark = pytest.mark.unit


def test_ace_defaults_and_add_only_deduplication():
    config = normalize_ace({})
    assert config["batch_size"] == 1 and config["edit_budget"] == 4
    assert config["max_reflection_rounds"] == 3 and config["playbook_token_budget"] == 80000
    book = "[prob-00001] helpful=0 harmful=0 :: Keep behavior\n"
    response = dict(
        operations=[
            dict(type="ADD", section="general", content="new advice"),
            dict(type="ADD", section="general", content=" NEW  advice "),
        ]
    )
    grown = add(book, response, 4)
    assert grown.count("new advice") == 1 and "[g-00002]" in grown
    with pytest.raises(ValueError):
        add(book, dict(operations=[dict(type="DELETE", section="general", content="x")]), 4)


def test_tags_update_only_existing_helpful_harmful_counters():
    book = "[prob-00001] helpful=0 harmful=0 :: Keep behavior\n"
    assert "helpful=1" in tally(book, [dict(id="prob-00001", tag="helpful")])
    assert tally(book, [dict(id="prob-00001", tag="neutral")]) == book


def test_native_ace_tally_is_model_free_and_curation_edits_only_alternate_prompt():
    import json
    from unittest.mock import Mock

    from corsi.contracts.interfaces import OptimizeContext
    from corsi.contracts.models import DiagnosisReport
    from library.algorithms.ace.operators._shared.ace.playbook import MARKER
    from library.algorithms.ace.operators.optimize.ace_playbook_updater import ACEPlaybookUpdater
    from tests.support.structured_operator_inputs import Model, obj

    path = "prompts/alternate.md"
    candidate = Mock()
    candidate.access.return_value = "editable"
    original = ("Keep behavior" + MARKER + "[prob-00001] helpful=0 harmful=0 :: Check inputs\n").encode()
    files = {path: original, "prompts/system.md": b"Unrelated"}
    candidate.read_bytes.side_effect = files.__getitem__
    candidate.write_bytes.side_effect = files.__setitem__
    model = Model(
        *(
            dict(operations=[dict(type="ADD", section="general", content=lesson)])
            for lesson in ("Return exact format", "Validate each field")
        )
    )
    updater = ACEPlaybookUpdater("Improve", obj(paths=[path]))
    diagnosis = DiagnosisReport("root", "Formatting")
    reflection = dict(
        source_snapshot_id="root",
        bullet_tags=[dict(id="prob-00001", tag="helpful")],
        reflection="Inspect format",
        evidence="Question and failed output",
    )
    ace = json.dumps(dict(edit_budget=4, playbook_token_budget=8000))
    updater.optimize(
        candidate,
        diagnosis,
        OptimizeContext(
            call_id="tally-empty",
            model=model,
            record=lambda *_: None,
            inputs=dict(operation="tally", reflection=dict(reflection, bullet_tags=[])),
            config=dict(step=0, ace=ace),
        ),
    )
    assert not model.messages
    candidate.write_bytes.assert_not_called()

    for step in range(2):
        for phase in ("tally", "curate"):
            updater.optimize(
                candidate,
                diagnosis,
                OptimizeContext(
                    call_id=phase,
                    model=model,
                    record=lambda *_: None,
                    inputs=dict(operation=phase, reflection=reflection),
                    config=dict(step=step, ace=ace),
                ),
            )
            if phase == "tally":
                assert len(model.messages) == step
                assert f"helpful={step + 1}".encode() in files[path]
        assert len(model.messages) == step + 1
        request = model.messages[-1]
        assert "[ACE: curate]" in request[0]["content"]
        material = json.loads(request[1]["content"])
        assert material["reflection"] == "Inspect format"
        assert material["evidence"] == "Question and failed output"
        assert f"helpful={step + 1}" in material["playbook"]
        if step:
            assert "Return exact format" in material["playbook"]

    assert candidate.write_bytes.call_count == 4
    assert files[path].startswith(("Keep behavior" + MARKER).encode())
    assert b"helpful=2" in files[path]
    assert b"Return exact format" in files[path] and b"Validate each field" in files[path]
    assert files["prompts/system.md"] == b"Unrelated"
