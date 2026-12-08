from __future__ import annotations

import sys
from types import SimpleNamespace

import pytest

from scripts import run_demo


@pytest.mark.parametrize(("extra_args", "expected_reload"), [([], True), (["--no-reload"], False)])
def test_launcher_configures_server_reload(
    monkeypatch: pytest.MonkeyPatch,
    extra_args: list[str],
    expected_reload: bool,
) -> None:
    captured: dict[str, object] = {}

    def fake_run(app: str, **kwargs: object) -> None:
        captured["app"] = app
        captured.update(kwargs)

    monkeypatch.setattr(run_demo.os, "chdir", lambda _path: None)
    monkeypatch.setitem(sys.modules, "uvicorn", SimpleNamespace(run=fake_run))

    assert run_demo.main(["--no-browser", *extra_args]) == 0
    assert captured["app"] == "app.orca_server:app"
    assert captured["reload"] is expected_reload
    assert captured["reload_dirs"] == [
        str(run_demo.ROOT / "app"),
        str(run_demo.ROOT / "src"),
        str(run_demo.ROOT / "configs"),
    ]
