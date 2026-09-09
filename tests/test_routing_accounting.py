"""Reproducible issue #3 acceptance checks on complete compact physical graphs.

The six bounded cases have at most 118 atoms. The verification-only exact oracle
uses their measured edges directly; no encoder or source answer enters its solve.
"""

import json
import subprocess
import sys
from collections import Counter
from copy import deepcopy
from itertools import combinations, pairwise

import pytest

from tools._exact_oracle import edges_from_coordinates, maximum_independent_set
from triangular_mis import compiler, gadgets
from triangular_mis.compiler import compilation_from_dict, compile_graph
from triangular_mis.graph import Graph
from triangular_mis.lattice import layout_to_dict

CASES = (
    ("empty", (), ()),
    ("singleton", ("a",), ()),
    ("empty2", ("a", "b"), ()),
    ("K2", ("a", "b"), (("a", "b"),)),
    ("P3", ("a", "b", "c"), (("a", "b"), ("b", "c"))),
    ("K3", ("a", "b", "c"), (("a", "b"), ("a", "c"), ("b", "c"))),
)


def source_alpha(source):
    return max(
        len(chosen)
        for size in range(len(source.nodes) + 1)
        for chosen in combinations(source.nodes, size)
        if not any(a in chosen and b in chosen for a, b in source.edges)
    )


def path3():
    return Graph(CASES[4][1], CASES[4][2])


def edge(left, right):
    return tuple(sorted((left, right)))


@pytest.mark.parametrize("name,nodes,edges", CASES, ids=[case[0] for case in CASES])
def test_complete_physical_graph_has_exact_objective_and_full_routing_ledger(name, nodes, edges):
    source = Graph(nodes, edges)
    result = compile_graph(source, profile="compact")
    assert set(result.coordinates) == set(result.graph.nodes)
    assert len(set(result.coordinates.values())) == len(result.coordinates)
    assert all(atom["weight"] == 1 for atom in layout_to_dict(result.coordinates)["atoms"])
    measured = edges_from_coordinates(result.coordinates)
    assert measured == result.graph.edges

    pairs = tuple(combinations(range(len(nodes)), 2))
    assert tuple(cell.pair for cell in result.cells) == pairs
    assert [cell.kind for cell in result.cells] == [
        "CE9" if (source.nodes[i], source.nodes[j]) in edges else "X25" for i, j in pairs
    ]
    if name == "P3":
        assert Counter(cell.kind for cell in result.cells) == {"CE9": 2, "X25": 1}
    if name == "K3":
        assert Counter(cell.kind for cell in result.cells) == {"CE9": 3}

    owners = {}
    expected_physical = set()
    expected_logical = set()
    for source_node, chain in result.chains.items():
        assert len(chain) % 2 == 1
        for index, atom in enumerate(chain):
            assert atom not in owners
            owners[atom] = (source_node, index)
        expected_logical.update(edge(a, b) for a, b in pairwise(chain))
        expected_physical.update(
            edge(a, b)
            for a, b in pairwise(chain)
            if a in result.coordinates and b in result.coordinates
        )
    assert set(result.chains) == set(source.nodes)
    assert set(owners) == set(result.logical_graph.nodes)
    for cell in result.cells:
        core = gadgets.core(cell.kind, profile="compact")
        expected_physical.update(
            edge(cell.prefix + a, cell.prefix + b) for a, b in edges_from_coordinates(core)
        )
        i, j = cell.pair
        for pin, points in gadgets.arms(cell.kind, profile="compact").items():
            assert points[0] == core[pin] and (len(points) - 1) % 2 == 0
            source_node, index = owners[cell.prefix + pin]
            assert source_node == source.nodes[j if pin in ("p1", "p3") else i]
            assert index % 2 == 0
        if cell.kind == "CE9":
            expected_logical.add(edge(cell.prefix + "p1", cell.prefix + "p4"))
    assert expected_physical == set(measured)
    assert expected_logical == set(result.logical_graph.edges)
    chain_baseline = sum((len(chain) - 1) // 2 for chain in result.chains.values())
    core_offset = sum({"X25": 7, "CE9": 1}[cell.kind] for cell in result.cells)
    assert result.chain_baseline == chain_baseline
    assert result.gadget_offset == core_offset
    assert result.offset == chain_baseline + core_offset

    selected = maximum_independent_set(result.graph.nodes, measured, max_vertices=118)
    assert selected is not None
    assert all(not (a in selected and b in selected) for a, b in measured)
    assert len(selected) == source_alpha(source) + result.offset


@pytest.mark.parametrize("profile", ["compact", "baseline"])
def test_router_rejects_a_single_port_parity_flip(monkeypatch, profile):
    original = gadgets.arms
    changed = False

    def flipped(kind, *, profile):
        nonlocal changed
        paths = dict(original(kind, profile=profile))
        if not changed:
            paths["p1"] = paths["p1"][:-1]
            changed = True
        return paths

    monkeypatch.setattr(gadgets, "arms", flipped)
    with pytest.raises(ValueError, match="even edge length"):
        compile_graph(path3(), profile=profile)
    assert changed


@pytest.mark.parametrize("profile", ["compact", "baseline"])
def test_router_rejects_an_unintended_cross_cell_neighbor(monkeypatch, profile):
    original = compiler.translate
    valid = compile_graph(path3(), profile=profile)
    cell, other = valid.cells[:2]
    core = gadgets.core(cell.kind, profile=profile)
    interior = next(atom for atom in core if atom not in gadgets.PINS)
    q, r = valid.coordinates[other.prefix + "p1"]
    occupied = set(valid.coordinates.values())
    new_point = next(
        (q + dq, r + dr)
        for dq, dr in ((1, 0), (0, 1), (-1, 1), (-1, 0), (0, -1), (1, -1))
        if (q + dq, r + dr) not in occupied
    )
    mutated = dict(valid.coordinates)
    mutated[cell.prefix + interior] = new_point
    new_edges = set(edges_from_coordinates(mutated)) - set(valid.graph.edges)
    assert edge(cell.prefix + interior, other.prefix + "p1") in new_edges

    def displaced(point, center):
        if point == core[interior] and center == cell.center:
            return new_point
        return original(point, center)

    monkeypatch.setattr(compiler, "translate", displaced)
    with pytest.raises(ValueError, match=r"unintended adjacency: [1-9]\d* extra"):
        compile_graph(path3(), profile=profile)


@pytest.mark.parametrize("profile", ["compact", "baseline"])
def test_router_rejects_a_ledger_increased_by_one(profile):
    payload = deepcopy(compile_graph(path3(), profile=profile).to_dict())
    payload["offset"] += 1
    with pytest.raises(ValueError, match="mapping fields"):
        compilation_from_dict(payload)


def test_p3_cli_emits_a_deterministic_coordinates_ledger_svg_package(tmp_path):
    source = tmp_path / "source.json"
    source.write_text(json.dumps(path3().to_dict()), encoding="utf-8")
    destinations = [tmp_path / "first", tmp_path / "second"]
    for destination in destinations:
        completed = subprocess.run(
            [
                sys.executable,
                "-m",
                "triangular_mis",
                "compile",
                str(source),
                "--out",
                str(destination),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=False,
        )
        assert completed.returncode == 0, completed.stderr
    expected_files = {
        "graph.json",
        "logical-graph.json",
        "layout.json",
        "mapping.json",
        "layout.svg",
    }
    for destination in destinations:
        assert {path.name for path in destination.iterdir()} == expected_files
    for name in expected_files:
        assert (destinations[0] / name).read_bytes() == (destinations[1] / name).read_bytes()
    mapping = json.loads((destinations[0] / "mapping.json").read_text())
    assert mapping["physical_atoms"] == 118
    assert mapping["offset"] == 54 == mapping["chain_baseline"] + mapping["gadget_offset"]
