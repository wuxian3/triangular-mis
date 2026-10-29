import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "benchmarks" / "planarization"))
import benchmark

EDGE = dict(nodes=["0", "1"], edges=[["0", "1"]])


def test_worker_returns_a_certified_map():
    result = benchmark.execute("compile", EDGE, 30, 60)
    assert result["status"] == "certified" and result["termination"] == "returned"
    assert result["certificate"]["offset"] == 0
    checked = benchmark.execute("exact", dict(EDGE, **result), 30, 30)
    assert checked["status"] == "passed"


def test_hard_timeout_stops_a_real_worker():
    result = benchmark.execute("compile", EDGE, 30, 0)
    assert result["status"] == "timeout"


def test_comparison_with_the_grid():
    report = {
        "0": {
            "grid": dict(atoms=40),
            "grid-optimized": dict(atoms=30),
            "scaffold@0": dict(status="certified", atoms=20),
        },
        "1": {"isolated": dict(status="certified", atoms=1)},
    }
    assert benchmark.compare(dict(component_reports=report)) == (31, 21)
