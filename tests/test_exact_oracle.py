"""Calibrate the independent verification oracle against direct subset enumeration."""

import importlib
import importlib.util
from itertools import combinations, product

import pytest


def oracle():
    assert importlib.util.find_spec("tools._exact_oracle") is not None, (
        "the independent verification oracle has not been implemented"
    )
    return importlib.import_module("tools._exact_oracle")


def enumerate_best(nodes, edges, fixed):
    candidates = []
    for bits in product((0, 1), repeat=len(nodes)):
        occupied = {node for node, bit in zip(nodes, bits, strict=True) if bit}
        if any((node in occupied) != bool(value) for node, value in fixed.items()):
            continue
        if any(a in occupied and b in occupied for a, b in edges):
            continue
        candidates.append(tuple(sorted(occupied)))
    return min(candidates, key=lambda chosen: (-len(chosen), chosen), default=None)


def test_all_graphs_through_four_vertices_and_every_fixed_state_match_subset_enumeration():
    solve = oracle().maximum_independent_set
    for n in range(5):
        nodes = tuple(str(i) for i in range(n))
        pairs = tuple(combinations(nodes, 2))
        for mask in range(1 << len(pairs)):
            edges = tuple(edge for i, edge in enumerate(pairs) if mask >> i & 1)
            for values in product((None, 0, 1), repeat=n):
                fixed = {
                    node: value
                    for node, value in zip(nodes, values, strict=True)
                    if value is not None
                }
                expected = enumerate_best(nodes, edges, fixed)
                assert solve(nodes, edges, fixed=fixed) == expected, (nodes, edges, fixed)


def test_disconnected_components_and_permuted_inputs_have_a_deterministic_optimum():
    solve = oracle().maximum_independent_set
    nodes = tuple("abcdefg")
    edges = (("a", "b"), ("b", "c"), ("d", "e"), ("e", "f"))
    expected = ("a", "c", "d", "f", "g")
    assert solve(nodes, edges) == expected
    assert solve(tuple(reversed(nodes)), tuple((b, a) for a, b in reversed(edges))) == expected
    assert solve(nodes, edges, fixed={"b": 1, "g": 0}) == ("b", "d", "f")


def test_coordinate_oracle_measures_the_integer_metric_including_huge_translations():
    measure = oracle().edges_from_coordinates
    coordinates = {"a": (0, 0), "b": (1, 0), "c": (1, -1), "d": (2, 0)}
    expected = (("a", "b"), ("a", "c"), ("b", "c"), ("b", "d"))
    assert measure(coordinates) == expected
    assert measure({v: (q + 10**100, r - 10**100) for v, (q, r) in coordinates.items()}) == expected
    assert measure({}) == ()


@pytest.mark.parametrize(
    "nodes,edges,fixed",
    [
        (("a", "a"), (), None),
        (("a",), (("a", "missing"),), None),
        (("a",), (("a", "a"),), None),
        (("a",), (), {"missing": 0}),
        (("a",), (), {"a": 2}),
        (("a",), (), {"a": True}),
    ],
)
def test_oracle_rejects_invalid_graphs_and_fixed_states(nodes, edges, fixed):
    with pytest.raises(ValueError):
        oracle().maximum_independent_set(nodes, edges, fixed=fixed)


def test_oracle_enforces_an_explicit_vertex_bound_before_solving():
    with pytest.raises(ValueError, match="vertex limit"):
        oracle().maximum_independent_set(("a", "b"), (), max_vertices=1)
    assert oracle().maximum_independent_set((), (), max_vertices=0) == ()


@pytest.mark.parametrize(
    "coordinates",
    [{"a": (0, 0), "b": (0, 0)}, {"a": (0.0, 1)}, {"a": (0, True)}, {"a": (0,)}],
)
def test_coordinate_oracle_rejects_overlaps_and_noninteger_sites(coordinates):
    with pytest.raises(ValueError):
        oracle().edges_from_coordinates(coordinates)
