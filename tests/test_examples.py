import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("name", ["quickstart", "local_tools", "sqlite_session"])
def test_site_examples_match_actual_sdk_output(name):
    captured = json.loads((ROOT / "web/app/examples.json").read_text())[name]
    path = ROOT / "examples" / f"{name}.py"
    assert path.read_text() == captured["source"]
    output = subprocess.check_output(
        [sys.executable, str(path)], text=True, env={**os.environ, "PYTHONPATH": str(ROOT / "src")},
    )
    assert output == captured["output"]


@pytest.mark.parametrize("allowed", [True, False])
def test_calculator_permission_changes_the_result(allowed):
    import asyncio
    from runpy import run_path

    calculate = run_path(str(ROOT / "examples/local_tools.py"))["calculate"]
    result = asyncio.run(calculate(-8, 55, allow_tool=allowed))
    if allowed:
        assert result.output == "The total is 47."
        assert any(event.name == "tool.completed" for event in result.events)
    else:
        assert result.output == "Tool blocked: tool not permitted."
        assert any(event.name == "tool.denied" for event in result.events)
        assert not any(event.name == "tool.started" for event in result.events)
