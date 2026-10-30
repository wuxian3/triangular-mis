import builtins
from itertools import combinations, product
from types import SimpleNamespace

import pytest

from crossing_lattice.graph import Graph
from crossing_lattice.highs import solve_mis_highs
from crossing_lattice.solver import solve_mis


def test_highs_matches_reference_for_every_graph_through_four_vertices():
    pytest.importorskip("scipy")
    for n in range(5):
        nodes = tuple(map(str, range(n)))
        pairs = tuple(combinations(nodes, 2))
        for bits in product((0, 1), repeat=len(pairs)):
            graph = Graph(nodes, tuple(e for e, bit in zip(pairs, bits, strict=True) if bit))
            actual = solve_mis_highs(graph)
            assert actual.size == solve_mis(graph).size
            assert graph.is_independent(actual.selected)
            if n:
                evidence = actual.to_dict()["solver_result"]
                assert evidence["objective"] == evidence["upper_bound"] == actual.size
                assert evidence["mip_gap"] == 0


@pytest.mark.parametrize("limit", [0, -1, float("inf"), float("nan"), True])
def test_highs_rejects_invalid_time_limit(limit):
    with pytest.raises(ValueError, match="time limit"):
        solve_mis_highs(Graph(("a",), ()), time_limit=limit)


def test_highs_missing_dependency_has_install_instruction(monkeypatch):
    original = builtins.__import__

    def without_scipy(name, *args, **kwargs):
        if name == "numpy" or name.startswith("scipy"):
            raise ImportError("not installed")
        return original(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", without_scipy)
    with pytest.raises(ValueError, match=r"triangular-mis\[solve\]"):
        solve_mis_highs(Graph(("a",), ()))


@pytest.mark.parametrize(
    "changes",
    [
        {"status": 1},  # A valid incumbent at a time limit is not a certified optimum.
        {"x": None},
        {"x": [1, 1]},  # Adjacent selected nodes.
        {"fun": -2},
        {"mip_dual_bound": -2},
        {"mip_gap": 0.1},
        {"mip_gap": -0.1},
        {"x": [1, float("nan")]},
        {"mip_dual_bound": None},
        {"fun": float("nan")},
    ],
)
def test_highs_rejects_unverified_solver_results(monkeypatch, changes):
    scipy = pytest.importorskip("scipy.optimize")
    payload = (
        dict(status=0, x=[1, 0], fun=-1, mip_dual_bound=-1, mip_gap=0, message="test result")
        | changes
    )
    monkeypatch.setattr(scipy, "milp", lambda *a, **kw: SimpleNamespace(**payload))
    with pytest.raises(ValueError):
        solve_mis_highs(Graph(("a", "b"), (("a", "b"),)))
