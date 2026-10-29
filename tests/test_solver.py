from itertools import combinations, product

import pytest

from crossing_lattice.graph import Graph
from crossing_lattice.solver import solve_mis


def brute_force(graph, fixed=None):
    """Independent reference: explicit subsets and original edges, no bitmask solver."""
    fixed = fixed or {}
    feasible = []
    for size in range(len(graph.nodes) + 1):
        for selected in combinations(graph.nodes, size):
            if any((node in selected) != value for node, value in fixed.items()):
                continue
            if any(u in selected and v in selected for u, v in graph.edges):
                continue
            feasible.append(selected)
    return min(feasible, key=lambda selected: (-len(selected), selected)) if feasible else None


def test_every_simple_graph_through_five_vertices_matches_exact_oracle():
    checked = 0
    for count in range(6):
        nodes = tuple(map(str, range(count)))
        pairs = list(combinations(nodes, 2))
        for included in product((False, True), repeat=len(pairs)):
            graph = Graph(
                nodes, tuple(edge for edge, yes in zip(pairs, included, strict=True) if yes)
            )
            solution = solve_mis(graph)
            expected = brute_force(graph)
            assert solution is not None
            assert solution.selected == expected
            assert solution.size == len(expected)
            checked += 1
    assert checked == 1100


def test_all_boundary_states_match_oracle_including_infeasible_pins():
    graph = Graph(tuple("abcde"), (("a", "b"), ("b", "c"), ("c", "d"), ("d", "e"), ("e", "a")))
    for states in product((0, 1), repeat=4):
        fixed = dict(zip("abcd", states, strict=True))
        expected = brute_force(graph, fixed)
        result = solve_mis(graph, fixed=fixed)
        assert (None if result is None else result.selected) == expected


def test_limits_invalid_pins_and_large_isolated_graph():
    graph = Graph(tuple(str(i) for i in range(70)), ())
    assert solve_mis(graph).size == 70
    with pytest.raises(ValueError, match="limit"):
        solve_mis(graph, max_vertices=3)
    for pins in [{"ghost": 1}, {"1": 2}, {"1": True}]:
        with pytest.raises(ValueError):
            solve_mis(graph, fixed=pins)
