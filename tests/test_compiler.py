import json
from copy import deepcopy
from itertools import combinations
from pathlib import Path

import pytest

from crossing_lattice.compiler import compilation_from_dict, compile_graph
from crossing_lattice.graph import Graph


@pytest.mark.parametrize("profile", ["compact", "baseline"])
def test_empty_and_singleton_have_no_gadget_overhead(profile):
    empty = compile_graph(Graph((), ()), profile=profile)
    assert not empty.coordinates and not empty.graph.nodes
    assert empty.offset == 0 and empty.to_dict() == compilation_from_dict(empty.to_dict()).to_dict()
    single = compile_graph(Graph(("isolated",), ()), profile=profile)
    assert len(single.graph.nodes) == 1 and single.offset == 0
    assert len(single.chains["isolated"]) == 1


@pytest.mark.parametrize(
    "profile,edge,atoms,offset",
    [
        ("compact", False, 41, 17),
        ("compact", True, 31, 14),
        ("baseline", False, 153, 73),
        ("baseline", True, 135, 66),
    ],
)
def test_two_vertex_layout_independently_checks_every_distance(profile, edge, atoms, offset):
    source = Graph(("u", "v"), (("u", "v"),) if edge else ())
    result = compile_graph(source, profile=profile)
    assert len(result.coordinates) == atoms
    assert result.offset == offset
    expected = set()
    for a, b in combinations(result.coordinates, 2):
        dq = result.coordinates[a][0] - result.coordinates[b][0]
        dr = result.coordinates[a][1] - result.coordinates[b][1]
        if dq * dq + dq * dr + dr * dr == 1:
            expected.add(tuple(sorted((a, b))))
    assert set(result.graph.edges) == expected


@pytest.mark.parametrize("profile", ["compact", "baseline"])
def test_all_labeled_graphs_through_four_vertices_have_complete_odd_chains(profile):
    for n in range(5):
        nodes = tuple(map(str, range(n)))
        pairs = tuple(combinations(nodes, 2))
        for mask in range(1 << len(pairs)):
            source = Graph(nodes, tuple(p for k, p in enumerate(pairs) if mask >> k & 1))
            result = compile_graph(source, profile=profile)
            flattened = [v for chain in result.chains.values() for v in chain]
            assert len(flattened) == len(set(flattened)) == len(result.logical_graph.nodes)
            assert set(flattened) == set(result.logical_graph.nodes)
            assert all(len(chain) % 2 == 1 for chain in result.chains.values())
            assert result.chain_baseline == sum(len(p) // 2 for p in result.chains.values())
            assert len(result.cells) == len(pairs)
            if n >= 2:
                ce = len(source.edges)
                cross = len(pairs) - ce
                if profile == "baseline":
                    assert len(result.graph.nodes) == 155 * cross + 137 * ce + 63 * n - 128
                    assert result.offset == 75 * cross + 68 * ce + 31 * n - 64
                else:
                    assert len(result.graph.nodes) == 43 * cross + 33 * ce + 11 * n - 24
                    assert result.offset == 19 * cross + 16 * ce + 5 * n - 12
            assert result.gadget_offset == sum(1 if c.kind == "CE9" else 7 for c in result.cells)


@pytest.mark.parametrize("profile", ["compact", "baseline"])
def test_mapping_is_deterministic_and_detects_altered_records(profile):
    source = Graph(("z", "a", "v:0"), (("a", "z"),))
    result = compile_graph(source, profile=profile)
    assert result.to_dict() == compile_graph(source, profile=profile).to_dict()
    assert compilation_from_dict(result.to_dict()).to_dict() == result.to_dict()
    for key, value in [("offset", result.offset + 1), ("algorithm", "future"), ("extra", 1)]:
        bad = deepcopy(result.to_dict())
        bad[key] = value
        with pytest.raises(ValueError, match="mapping"):
            compilation_from_dict(bad)
    with pytest.raises(TypeError):
        result.coordinates["bad"] = (0, 0)


def test_default_compacts_path3_without_changing_its_gadget_network():
    source = Graph(("a", "b", "c"), (("a", "b"), ("b", "c")))
    compact = compile_graph(source)
    baseline = compile_graph(source, profile="baseline")
    assert compact.profile == "compact"
    assert len(compact.graph.nodes) == 118 and compact.offset == 54
    assert len(baseline.graph.nodes) == 490 and baseline.offset == 240
    assert [(c.kind, c.pair) for c in compact.cells] == [(c.kind, c.pair) for c in baseline.cells]
    assert compact.to_dict()["algorithm"] == "crossing-grid-v2"
    assert baseline.to_dict()["algorithm"] == "crossing-grid-v1"
    changed_profile = deepcopy(baseline.to_dict())
    changed_profile["algorithm"] = "crossing-grid-v2"
    with pytest.raises(ValueError, match="mapping"):
        compilation_from_dict(changed_profile)


def test_saved_v1_mapping_and_physical_selection_remain_usable():
    from crossing_lattice.decode import decode, encode

    data = Path(__file__).parent / "data"
    payload = json.loads((data / "path3-baseline-mapping.json").read_text())
    selected = json.loads((data / "path3-baseline-selection.json").read_text())["selected"]
    restored = compilation_from_dict(payload)
    assert restored.profile == "baseline" and restored.to_dict() == payload
    assert decode(restored, selected).selected == ("a", "c")
    assert list(encode(restored, ("a", "c"))) == selected


@pytest.mark.parametrize("profile", ["future", "", None, [], {}])
def test_compile_rejects_unknown_profiles(profile):
    with pytest.raises(ValueError, match="profile"):
        compile_graph(Graph((), ()), profile=profile)
