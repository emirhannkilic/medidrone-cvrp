import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("demo_m2", Path("scripts/demo_m2.py"))
demo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(demo)


def test_demo_runs_and_ga_is_feasible(capsys):
    out = demo.main(["data/benchmarks/A-n32-k5.vrp", "--time", "1"])
    assert out["ga_errors"] == [] and out["ga"] <= out["cw"]
    text = capsys.readouterr().out
    assert "Clarke-Wright" in text and "check: OK" in text
