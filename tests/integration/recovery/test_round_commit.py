# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Real managed processes and public Recipe assembly with a fake local Worker."""

import pytest

from corsi.kernel.assembly import create_run, resume_run
from corsi.kernel.recipe import normalize_recipe
from tests.support.rrsi import recipe


@pytest.mark.parametrize(
    "point", ["rrsi:candidate:saved", "rrsi:round:saved", "rrsi:terminal:committed"]
)
def test_resume_round_commit_windows_without_repeating_worker_calls(tmp_path, point):
    resolved = normalize_recipe(recipe(tmp_path), base_dir=tmp_path)
    directory = tmp_path / "run"

    class Interrupted(BaseException):
        pass

    def stop(boundary):
        if boundary == point:
            raise Interrupted()

    with create_run(resolved, run_dir=directory) as run:
        run._kernel.checkpoint = stop
        with pytest.raises(Interrupted):
            run.run()
    with resume_run(directory) as run:
        result = run.run()
        assert result["search"]["trajectory"] == [0.5, 0.8, 0.795]
        assert len(run._kernel.archive.query(kind="attempt_finished", status="promoted")) == 2
    assert len((tmp_path / "worker.jsonl").read_text().splitlines()) == 8
