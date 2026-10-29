"""Induced-lattice, boundary, and serialization checks for the optional optimizer."""

import json
from dataclasses import replace
from itertools import combinations, permutations

import pytest

from crossing_lattice import gadgets
from crossing_lattice.cli import main
from crossing_lattice.compiler import compilation_from_dict, compile_graph
from crossing_lattice.decode import decode, encode
from crossing_lattice.graph import Graph
from crossing_lattice.lattice import induced_graph
from crossing_lattice.optimization import (
    CE_CONTACT_PATHS,
    compile_sparse,
    optimize,
    replace_terminal_ce,
    verify_mapping,
)
from crossing_lattice.solver import solve_mis
from tools._exact_oracle import edges_from_coordinates, maximum_independent_set


def test_small_graphs_preserve_exact_mis_bound_and_source_selections():
    for n in range(5):
        nodes = tuple(map(str, range(n)))
        pairs = tuple(combinations(nodes, 2))
        for mask in range(1 << len(pairs)):
            source = Graph(nodes, tuple(e for i, e in enumerate(pairs) if mask >> i & 1))
            result = optimize(source)
            assert len(result.graph.nodes) <= len(compile_graph(source).graph.nodes)
            assert verify_mapping(result) == result.offset
            assert edges_from_coordinates(result.coordinates) == result.graph.edges
            optimum = maximum_independent_set(
                result.graph.nodes, result.graph.edges, max_vertices=len(result.graph.nodes)
            )
            best = solve_mis(source)
            assert len(optimum) == best.size + result.offset
            assert decode(result, optimum).size == best.size
            for selection in range(1 << n):
                chosen = tuple(v for i, v in enumerate(nodes) if selection >> i & 1)
                if source.is_independent(chosen):
                    lifted = encode(result, chosen)
                    assert len(lifted) == len(chosen) + result.offset
                    assert decode(result, lifted).selected == chosen


def test_track_reuse_all_small_graphs_and_orders():
    for n in range(5):
        nodes = tuple(map(str, range(n)))
        pairs = tuple(combinations(nodes, 2))
        for mask in range(1 << len(pairs)):
            source = Graph(nodes, tuple(e for i, e in enumerate(pairs) if mask >> i & 1))
            for order in permutations(nodes):
                initial, ledger = compile_sparse(source, order, reuse_tracks=True)
                assert ledger["tracks"] <= n
                assert ledger["ce"] == len(source.edges)
                assert verify_mapping(initial) == initial.offset
                reduced, _ = replace_terminal_ce(initial)
                assert len(reduced.graph.nodes) <= len(initial.graph.nodes)
                assert verify_mapping(reduced) == reduced.offset
    source = Graph(("a", "b", "c", "d"), (("a", "b"), ("c", "d")))
    initial, ledger = compile_sparse(source, source.nodes, reuse_tracks=True)
    assert ledger["tracks"] == 1
    assert len({cell.center[1] for cell in initial.cells}) == 1
    final = optimize(source)
    assert len(final.graph.nodes) == 4 and final.offset == 0
    assert not final.cells


def test_terminal_ce_preserves_every_external_constraint():
    core = gadgets.core("CE9")
    original = induced_graph(core)
    assert len(CE_CONTACT_PATHS) == 15
    for boundary, paths in CE_CONTACT_PATHS.items():
        kept = set(paths[0] + paths[1])
        assert set(boundary) <= kept
        reduced = induced_graph({a: core[a] for a in kept})
        offset = 3 - sum(len(path) // 2 for path in paths)
        for mask in range(1 << len(boundary)):
            fixed = {pin: 0 for i, pin in enumerate(boundary) if mask >> i & 1}
            before = maximum_independent_set(original.nodes, original.edges, fixed=fixed)
            after = maximum_independent_set(reduced.nodes, reduced.edges, fixed=fixed)
            assert len(before) - len(after) == offset


def test_optimized_mapping_serialization_and_cli(tmp_path):
    source = Graph(("a", "b", "c"), (("a", "b"), ("b", "c")))
    result = optimize(source)
    assert optimize(source) == result
    assert compilation_from_dict(result.to_dict()) == result
    damaged = result.to_dict()
    damaged["offset"] += 1
    with pytest.raises(ValueError, match="mapping fields"):
        compilation_from_dict(damaged)
    input_path = tmp_path / "source.json"
    input_path.write_text(json.dumps(source.to_dict()))
    output = tmp_path / "compiled"
    assert main(["compile", str(input_path), "--optimize", "--out", str(output)]) == 0
    assert {p.name for p in output.iterdir()} == {"source.json", "mapped.json"}
    record = output / "mapped.json"
    assert compilation_from_dict(json.loads(record.read_text())["mapping"]) == result
    selection = tmp_path / "selected.json"
    selection.write_text(json.dumps({"selected": ["a", "c"]}))
    lifted = tmp_path / "lifted.json"
    recovered = tmp_path / "recovered.json"
    assert main(["encode", str(record), str(selection), "--out", str(lifted)]) == 0
    assert main(["decode", str(record), str(lifted), "--out", str(recovered)]) == 0
    assert json.loads(recovered.read_text())["selected"] == ["a", "c"]
    assert main(["solve", str(record), "--out", str(lifted)]) == 0
    assert main(["decode", str(record), str(lifted), "--out", str(recovered)]) == 0
    assert json.loads(recovered.read_text())["size"] == 2
    legacy = tmp_path / "mapping.json"
    legacy.write_text(json.dumps(result.to_dict()))
    assert main(["decode", str(legacy), str(lifted)]) == 0
    damaged = json.loads(record.read_text())
    damaged["atoms"][0]["q"] += 1
    record.write_text(json.dumps(damaged))
    with pytest.raises(SystemExit) as failure:
        main(["decode", str(record), str(lifted)])
    assert failure.value.code == 2
    with pytest.raises(SystemExit) as failure:
        main(
            [
                "compile",
                str(input_path),
                "--optimize",
                "--profile",
                "baseline",
                "--out",
                str(tmp_path / "invalid"),
            ]
        )
    assert failure.value.code == 2
    assert not (tmp_path / "invalid").exists()


def test_composition_certificate_rejects_wrong_offsets_and_adjacency():
    result = optimize(Graph(("a", "b"), ()))
    with pytest.raises(ValueError, match="COPY offset"):
        verify_mapping(replace(result, chain_baseline=1))
    atoms = tuple(result.coordinates)
    with pytest.raises(ValueError, match="physical graph"):
        verify_mapping(replace(result, coordinates={atoms[0]: (0, 0), atoms[1]: (1, 0)}))
