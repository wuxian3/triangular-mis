"""Executable contracts for the independently certified physical cell data."""

import hashlib
import importlib
import importlib.util
from importlib.resources import files
from itertools import product

import pytest

from crossing_lattice.lattice import induced_graph
from crossing_lattice.solver import solve_mis

PINS = ("p1", "p2", "p3", "p4")
PROFILES = ("compact", "baseline")
BASELINE_SHA256 = "c644dc490b62c466ff9053a3aeb1bf1c617cc0fe933f2d2aaa369b65d5499a22"


def catalog():
    assert importlib.util.find_spec("crossing_lattice.gadgets") is not None, (
        "the certified gadget catalog has not been implemented"
    )
    return importlib.import_module("crossing_lattice.gadgets")


def test_catalog_constants_and_profile_defaults():
    gadgets = catalog()
    assert gadgets.KINDS == ("X25", "CE9")
    assert gadgets.PINS == ("p1", "p2", "p3", "p4")
    assert gadgets.DEFAULT_PROFILE == "compact"
    assert gadgets.PROFILES == PROFILES
    assert gadgets.radius("baseline") == 32
    assert gadgets.pitch("baseline") == 66
    assert gadgets.RADIUS == gadgets.radius() == gadgets.radius("compact") < 32
    assert gadgets.PITCH == gadgets.pitch() == 2 * gadgets.RADIUS + 2
    assert gadgets.core("X25") == gadgets.core("X25", profile="compact")
    assert gadgets.arms("CE9") == gadgets.arms("CE9", profile="compact")
    assert gadgets.turn_path() == gadgets.turn_path(profile="compact")
    assert gadgets.data_hash() == gadgets.data_hash(profile="compact")


@pytest.mark.parametrize("profile", PROFILES)
def test_packaged_data_hash_and_unchanged_legacy_bytes(profile):
    gadgets = catalog()
    filename = "cells.json" if profile == "baseline" else "cells-compact.json"
    payload = files("crossing_lattice").joinpath("data", filename).read_bytes()
    assert gadgets.data_hash(profile=profile) == hashlib.sha256(payload).hexdigest()
    if profile == "baseline":
        assert gadgets.data_hash(profile=profile) == BASELINE_SHA256


@pytest.mark.parametrize(
    ("profile", "algorithm"), [("compact", "crossing-grid-v2"), ("baseline", "crossing-grid-v1")]
)
def test_mapping_algorithm_resolves_the_exact_profile(profile, algorithm):
    gadgets = catalog()
    assert gadgets.profile_algorithm(profile) == algorithm
    assert gadgets.algorithm_profile(algorithm) == profile


@pytest.mark.parametrize(
    ("kind", "vertices", "edges", "delta"), [("X25", 25, 41, 7), ("CE9", 9, 13, 1)]
)
@pytest.mark.parametrize("profile", PROFILES)
def test_core_graph_and_logical_target(kind, vertices, edges, delta, profile):
    gadgets = catalog()
    graph = induced_graph(gadgets.core(kind, profile=profile))
    assert len(graph.nodes) == vertices
    assert len(graph.edges) == edges
    assert set(PINS) <= set(graph.nodes)
    target = gadgets.target(kind)
    assert set(target.nodes) == {*PINS, "a", "b"}
    expected = {("a", "p1"), ("a", "p3"), ("b", "p2"), ("b", "p4")}
    if kind == "CE9":
        expected.add(("p1", "p4"))
    assert set(target.edges) == expected
    assert gadgets.offset(kind) == delta
    assert graph == induced_graph(gadgets.core(kind, profile="baseline"))


@pytest.mark.parametrize("kind", ["X25", "CE9"])
@pytest.mark.parametrize("allowed", range(16))
@pytest.mark.parametrize("profile", PROFILES)
def test_every_allowed_boundary_preserves_exact_objective_offset(kind, allowed, profile):
    gadgets = catalog()
    fixed = {pin: 0 for i, pin in enumerate(PINS) if not (allowed >> i & 1)}
    physical = solve_mis(induced_graph(gadgets.core(kind, profile=profile)), fixed=fixed)
    logical = solve_mis(gadgets.target(kind), fixed=fixed)
    assert physical is not None and logical is not None
    assert physical.size == logical.size + gadgets.offset(kind)


@pytest.mark.parametrize("kind", ["X25", "CE9"])
@pytest.mark.parametrize("profile", PROFILES)
def test_arms_have_even_length_and_only_intended_induced_edges(kind, profile):
    gadgets = catalog()
    core = gadgets.core(kind, profile=profile)
    paths = gadgets.arms(kind, profile=profile)
    assert set(paths) == set(PINS)
    radius = gadgets.radius(profile)
    endpoints = {"p1": (0, radius), "p2": (-radius, 0), "p3": (0, -radius), "p4": (radius, 0)}
    coords = dict(core)
    expected = set(induced_graph(core).edges)
    for pin, path in paths.items():
        assert path[0] == core[pin]
        assert path[-1] == endpoints[pin]
        assert (len(path) - 1) % 2 == 0
        assert len(path) > 1
        previous = pin
        for i, point in enumerate(path[1:], 1):
            node = f"arm:{pin}:{i}"
            coords[node] = point
            expected.add(tuple(sorted((previous, node))))
            previous = node
    assert all(type(value) is int for coord in coords.values() for value in coord)
    assert all(abs(value) <= radius for point in coords.values() for value in point)
    assert set(induced_graph(coords).edges) == expected


@pytest.mark.parametrize("kind", ["X25", "CE9"])
@pytest.mark.parametrize("profile", PROFILES)
def test_exposed_catalog_geometry_is_deeply_immutable(kind, profile):
    gadgets = catalog()
    core = gadgets.core(kind, profile=profile)
    paths = gadgets.arms(kind, profile=profile)
    with pytest.raises(TypeError):
        core["p1"] = (100, 100)
    with pytest.raises(TypeError):
        core["p1"][0] = 100
    with pytest.raises(TypeError):
        paths["p1"] = ()
    with pytest.raises(TypeError):
        paths["p1"][0] = (100, 100)
    with pytest.raises(TypeError):
        paths["p1"][0][0] = 100
    assert gadgets.core(kind, profile=profile)["p1"] == paths["p1"][0]


@pytest.mark.parametrize("function", ["core", "arms", "target", "offset"])
@pytest.mark.parametrize("kind", ["cross", "X23", "", None, []])
def test_unknown_kind_is_rejected(function, kind):
    gadgets = catalog()
    with pytest.raises(ValueError, match="unknown gadget kind"):
        getattr(gadgets, function)(kind)


@pytest.mark.parametrize("profile", PROFILES)
def test_diagonal_turn_is_an_induced_even_length_path(profile):
    gadgets = catalog()
    path = gadgets.turn_path(profile=profile)
    radius = gadgets.radius(profile)
    assert isinstance(path, tuple)
    assert path[0] == (0, radius)
    assert path[-1] == (radius, 0)
    assert len(path) == 2 * radius - 1
    coords = {str(i): point for i, point in enumerate(path)}
    expected = {tuple(sorted((str(i), str(i + 1)))) for i in range(len(path) - 1)}
    assert set(induced_graph(coords).edges) == expected


@pytest.mark.parametrize(
    "function", ["core", "arms", "data_hash", "turn_path", "radius", "pitch", "profile_algorithm"]
)
@pytest.mark.parametrize("profile", ["future", "", None, []])
def test_unknown_profile_is_rejected_without_falling_back(function, profile):
    gadgets = catalog()
    args = ("X25",) if function in ("core", "arms") else ()
    with pytest.raises(ValueError, match="unknown layout profile"):
        getattr(gadgets, function)(*args, profile=profile)


@pytest.mark.parametrize("algorithm", ["crossing-grid-v3", "", None, []])
def test_unknown_mapping_algorithm_is_rejected(algorithm):
    gadgets = catalog()
    with pytest.raises(ValueError, match="unsupported mapping algorithm"):
        gadgets.algorithm_profile(algorithm)


def cell_shape(gadgets, kind, profile):
    if kind == "turn":
        coords = {f"t{i}": point for i, point in enumerate(gadgets.turn_path(profile=profile))}
        return coords, {"p1": "t0", "p4": f"t{len(coords) - 1}"}
    coords = dict(gadgets.core(kind, profile=profile))
    ports = {}
    for pin, path in gadgets.arms(kind, profile=profile).items():
        for i, point in enumerate(path[1:], 1):
            coords[f"{pin}:w{i}"] = point
        ports[pin] = f"{pin}:w{len(path) - 1}"
    return coords, ports


def lattice_neighbors(left, right):
    dq, dr = left[0] - right[0], left[1] - right[1]
    return dq * dq + dq * dr + dr * dr == 1


@pytest.mark.parametrize("profile", PROFILES)
@pytest.mark.parametrize(
    ("left_kind", "right_kind"), tuple(product(("X25", "CE9", "turn"), repeat=2))
)
def test_adjacent_cells_and_turns_only_connect_through_their_intended_bridge(
    profile, left_kind, right_kind
):
    gadgets = catalog()
    spacing = gadgets.pitch(profile)
    left, left_ports = cell_shape(gadgets, left_kind, profile)
    right, right_ports = cell_shape(gadgets, right_kind, profile)
    directions = {
        (1, 0): ("p4", "p2"),
        (-1, 0): ("p2", "p4"),
        (0, 1): ("p1", "p3"),
        (0, -1): ("p3", "p1"),
    }
    for dx, dy in product((-1, 0, 1), repeat=2):
        if dx == dy == 0:
            continue
        translated = {v: (q + spacing * dx, r + spacing * dy) for v, (q, r) in right.items()}
        assert not set(left.values()).intersection(translated.values())
        assert not any(lattice_neighbors(a, b) for a in left.values() for b in translated.values())
        if (dx, dy) not in directions:
            continue
        pin_a, pin_b = directions[dx, dy]
        if pin_a not in left_ports or pin_b not in right_ports:
            continue
        a, b = left[left_ports[pin_a]], translated[right_ports[pin_b]]
        bridge = ((a[0] + b[0]) // 2, (a[1] + b[1]) // 2)
        assert bridge not in set(left.values()) | set(translated.values())
        touched_left = {v for v, point in left.items() if lattice_neighbors(bridge, point)}
        touched_right = {v for v, point in translated.items() if lattice_neighbors(bridge, point)}
        assert touched_left == {left_ports[pin_a]}
        assert touched_right == {right_ports[pin_b]}
