# coding: utf-8
# Copyright (c) Huawei Technologies Co., Ltd. 2026. All rights reserved.
"""Human diagnostics remain optional and cannot become execution decisions."""


def test_cli_does_not_replace_new_configuration_error_with_historical_http_error(
    tmp_path, monkeypatch, capsys
):
    from corsi import cli

    def invalid(args, cancelled):
        raise ValueError("New experiment output must be empty")

    def forbidden(*args, **kwargs):
        raise AssertionError("Historical diagnostics must not replace a configuration error")

    monkeypatch.setattr(cli, "_execute", invalid)
    monkeypatch.setattr("corsi.reports.progress.failure_reason", forbidden)
    assert cli.main(["run", "--resume", "--output", str(tmp_path), "--format", "json"]) == 1
    captured = capsys.readouterr()
    assert not captured.out and "New experiment output must be empty" in captured.err
