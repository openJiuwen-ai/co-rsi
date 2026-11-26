# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
import pytest

from library.operators.optimize.ace_playbook_updater import add, tally
from library.orchestrators.ace.config import normalize_ace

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
