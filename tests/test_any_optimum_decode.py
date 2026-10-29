"""Complete local classes and bounded replay of the arbitrary-optimum proof.

This suite does not enumerate every independent set of the large physical grid.
The exhaustive partition and why one core witness represents all its interior
degeneracy are proved in docs/any-optimum-certificate.md.
"""

import json
from copy import deepcopy
from functools import cache
from itertools import pairwise
from pathlib import Path

import pytest

from crossing_lattice import gadgets
from crossing_lattice.compiler import compilation_from_dict, compile_graph
from crossing_lattice.decode import decode
from crossing_lattice.graph import Graph

LEDGER = Path(__file__).parent / "data" / "any-optimum-fixtures.json"
PINS = ("p1", "p2", "p3", "p4")


def oracle():
    # Kept outside the installed package; no production MIS implementation is used.
    from tools._exact_oracle import edges_from_coordinates, maximum_independent_set

    return edges_from_coordinates, maximum_independent_set


def independent(nodes, edges, selected):
    chosen = set(selected)
    return (
        len(chosen) == len(selected)
        and chosen <= set(nodes)
        and all(not {a, b} <= chosen for a, b in edges)
    )


def enumerate_independent_sets(nodes, edges):
    """Enumerate every IS once using independent include/exclude recursion."""
    nodes = tuple(nodes)
    index = {node: i for i, node in enumerate(nodes)}
    adjacency = [0] * len(nodes)
    for a, b in edges:
        adjacency[index[a]] |= 1 << index[b]
        adjacency[index[b]] |= 1 << index[a]

    def visit(available, chosen):
        if not available:
            yield tuple(v for i, v in enumerate(nodes) if chosen >> i & 1)
            return
        bit = available & -available
        rest = available ^ bit
        yield from visit(rest, chosen)
        yield from visit(rest & ~adjacency[bit.bit_length() - 1], chosen | bit)

    yield from visit((1 << len(nodes)) - 1, 0)


def target_edges(kind, prefix=""):
    pairs = [("p1", "a"), ("a", "p3"), ("p2", "b"), ("b", "p4")]
    if kind == "CE9":
        pairs.append(("p1", "p4"))
    return {tuple(sorted((prefix + a, prefix + b))) for a, b in pairs}


@cache
def core_partition(kind):
    metric, _ = oracle()
    coordinates = gadgets.core(kind)
    selections = tuple(enumerate_independent_sets(coordinates, metric(coordinates)))
    raw = [None] * 16
    multiplicity = [0] * 16
    for selected in selections:
        state = sum(1 << i for i, pin in enumerate(PINS) if pin in selected)
        size = len(selected)
        if raw[state] is None or size > raw[state]:
            raw[state], multiplicity[state] = size, 1
        elif size == raw[state]:
            multiplicity[state] += 1
    envelope = tuple(
        max(raw[t] for t in range(16) if t & ~s == 0 and raw[t] is not None) for s in range(16)
    )
    eligible = tuple(s for s in range(16) if raw[s] == envelope[s])
    return selections, tuple(raw), tuple(multiplicity), envelope, eligible


@pytest.mark.parametrize("kind,expected_classes", [("X25", 16), ("CE9", 9)])
def test_complete_core_partition_includes_all_interior_degeneracy(kind, expected_classes):
    from crossing_lattice.decode import _logical_witnesses

    selections, raw, multiplicity, envelope, eligible = core_partition(kind)
    assert len(selections) == {"X25": 43196, "CE9": 52}[kind]
    logical = tuple(enumerate_independent_sets((*PINS, "a", "b"), target_edges(kind)))
    delta = {"X25": 7, "CE9": 1}[kind]
    assert len(eligible) == expected_classes
    assert any(multiplicity[s] > 1 for s in eligible)
    production_witnesses = _logical_witnesses(kind)
    for state in eligible:
        pins = {pin for i, pin in enumerate(PINS) if state >> i & 1}
        witness = next(
            (
                values
                for values in production_witnesses
                if len(values) == raw[state] - delta and set(values) & set(PINS) <= pins
            ),
            None,
        )
        assert witness is not None
        assert set(witness) in [set(values) for values in logical]
    for allowed in range(16):
        allowed_pins = {pin for i, pin in enumerate(PINS) if allowed >> i & 1}
        logical_envelope = max(
            len(values) for values in logical if set(values) & set(PINS) <= allowed_pins
        )
        assert envelope[allowed] == logical_envelope + delta

    # Every local independent set is covered, not only one solver tie choice.
    classes = {"locally_deficient": 0, "strictly_dominated": 0, "eligible": 0}
    for selected in selections:
        state = sum(1 << i for i, pin in enumerate(PINS) if pin in selected)
        if len(selected) < raw[state]:
            classes["locally_deficient"] += 1
        elif raw[state] < envelope[state]:
            classes["strictly_dominated"] += 1
        else:
            classes["eligible"] += 1
            pins = set(selected) & set(PINS)
            assert state in eligible
            assert any(
                len(values) == len(selected) - delta and set(values) & set(PINS) <= pins
                for values in logical
            )
    assert sum(classes.values()) == len(selections)
    assert classes["eligible"] == sum(multiplicity[s] for s in eligible)
    assert classes["locally_deficient"] > 0
    assert bool(classes["strictly_dominated"]) == (kind == "CE9")


@pytest.mark.parametrize("length", range(1, 16, 2))
def test_odd_path_partition_and_normalization_exhaust_all_small_patterns(length):
    nodes = tuple(f"w{i}" for i in range(length))
    edges = tuple(pairwise(nodes))
    baseline = length // 2
    full_patterns = []
    for selected in enumerate_independent_sets(nodes, edges):
        assert len(selected) <= baseline + 1
        if len(selected) == baseline + 1:
            full_patterns.append(selected)
            assert set(selected) == set(nodes[::2])
        else:
            # The odd-position replacement preserves every exterior that only
            # touches even positions, including every defective baseline state.
            replacement = nodes[1::2]
            assert independent(nodes, edges, replacement)
            assert len(replacement) >= len(selected)
            assert not (set(replacement) - set(selected)) & set(nodes[::2])
    assert len(full_patterns) == 1


def assert_trace_replays(compilation, physical_selected, result, source_alpha):
    """Replay supplied trace fields without invoking the production rewrite code."""
    metric, _ = oracle()
    current = set(physical_selected)
    nodes = set(compilation.graph.nodes)
    edges = set(metric(compilation.coordinates))
    assert independent(nodes, edges, physical_selected)
    trace = result.trace
    assert trace is not None and trace.profile == compilation.profile
    assert len(trace.rewrites) == len(compilation.cells)
    removed = 0
    for cell, record in zip(reversed(compilation.cells), trace.rewrites, strict=True):
        assert (record.cell, record.kind) == (cell.prefix, cell.kind)
        core = {cell.prefix + v for v in gadgets.core(cell.kind, profile=compilation.profile)}
        pins = {cell.prefix + v for v in PINS}
        old = current & core
        exterior = current - core
        assert set(record.physical_selected) == old
        assert set(record.pins_before) == old & pins
        new = set(record.logical_selected)
        logical_nodes = {cell.prefix + v for v in (*PINS, "a", "b")}
        new_edges = target_edges(cell.kind, cell.prefix)
        assert independent(logical_nodes, new_edges, record.logical_selected)
        assert set(record.pins_after) == new & pins
        assert new & pins <= old & pins
        delta = {"X25": 7, "CE9": 1}[cell.kind]
        assert record.offset == len(old) - len(new) == delta
        _, raw, _, _, eligible = core_partition(cell.kind)
        state = sum(1 << i for i, p in enumerate(PINS) if cell.prefix + p in old)
        assert state in eligible and len(old) == raw[state]

        # Core interiors disappear; exterior edges incident to retained pins stay.
        edges = {(a, b) for a, b in edges if not {a, b} <= core} | new_edges
        nodes = (nodes - core) | logical_nodes
        current = exterior | new
        removed += delta
        assert independent(nodes, edges, tuple(current))
        assert len(current) == len(physical_selected) - removed

    assert nodes == set(compilation.logical_graph.nodes)
    assert edges == set(compilation.logical_graph.edges)
    assert trace.logical_size == len(current)
    assert len(trace.chains) == len(compilation.source.nodes)
    seen, selected_source = set(), set()
    for (source, chain), record in zip(compilation.chains.items(), trace.chains, strict=True):
        assert record.source == source
        assert record.length == len(chain) and len(chain) % 2 == 1
        assert not seen.intersection(chain)
        seen.update(chain)
        baseline = (len(chain) - 1) // 2
        assert record.baseline == baseline
        assert record.selected == tuple(v for v in chain if v in current)
        assert record.selected_count == len(record.selected)
        assert record.selected_count in (baseline, baseline + 1)
        full = record.selected_count == baseline + 1
        assert record.decoded_selected == full
        if full:
            assert set(record.selected) == set(chain[::2])
            selected_source.add(source)
    assert seen == nodes
    assert selected_source == set(result.selected)
    assert independent(compilation.source.nodes, compilation.source.edges, result.selected)
    assert result.size == source_alpha == len(physical_selected) - compilation.offset


def assert_router_satisfies_partition_hypotheses(compilation, physical_edges):
    seen_cores = set()
    for cell in compilation.cells:
        core = {cell.prefix + v for v in gadgets.core(cell.kind, profile=compilation.profile)}
        pins = {cell.prefix + p for p in PINS}
        assert not seen_cores & core
        seen_cores.update(core)
        for a, b in physical_edges:
            if (a in core) != (b in core):
                assert (a if a in core else b) in pins
    owner, path_edges = {}, set()
    for source, chain in compilation.chains.items():
        assert len(chain) % 2 == 1
        for position, node in enumerate(chain):
            assert node not in owner
            owner[node] = (source, position)
        path_edges.update(tuple(sorted(pair)) for pair in pairwise(chain))
    assert set(owner) == set(compilation.logical_graph.nodes)
    logical_edges = set(compilation.logical_graph.edges)
    assert path_edges <= logical_edges
    source_conflicts = []
    for a, b in logical_edges - path_edges:
        (source_a, position_a), (source_b, position_b) = owner[a], owner[b]
        assert source_a != source_b and position_a % 2 == position_b % 2 == 0
        source_conflicts.append(tuple(sorted((source_a, source_b))))
    assert sorted(source_conflicts) == list(compilation.source.edges)


@pytest.mark.parametrize("name", ["empty", "singleton", "K2", "P3", "K3"])
def test_real_router_fixture_partition_has_independent_bounded_replay(name):
    metric, maximum = oracle()
    ledger = json.loads(LEDGER.read_text(encoding="utf-8"))
    record = next(item for item in ledger["fixtures"] if item["name"] == name)
    compilation = compile_graph(Graph(tuple(record["nodes"]), tuple(map(tuple, record["edges"]))))
    assert compilation.profile == ledger["profile"]
    mapping = compilation.to_dict()
    assert mapping["algorithm"] == ledger["algorithm"]
    assert mapping["cell_data_sha256"] == ledger["cell_data_sha256"]
    assert len(compilation.graph.nodes) == record["physical_atoms"]
    assert len(compilation.graph.edges) == record["physical_edges"]
    assert compilation.offset == record["offset"]
    assert {s: len(p) for s, p in compilation.chains.items()} == record["chain_lengths"]
    actual_edges = metric(compilation.coordinates)
    assert set(actual_edges) == set(compilation.graph.edges)
    assert_router_satisfies_partition_hypotheses(compilation, actual_edges)

    source_sets = tuple(
        enumerate_independent_sets(compilation.source.nodes, compilation.source.edges)
    )
    source_alpha = max(map(len, source_sets))
    source_optima = {tuple(sorted(s)) for s in source_sets if len(s) == source_alpha}
    assert source_alpha == record["source_alpha"]
    assert source_optima == set(map(tuple, record["source_optima"]))

    # No encoded witness or expected objective is supplied to this physical solve.
    first = maximum(compilation.graph.nodes, actual_edges)
    assert first is not None and len(first) == source_alpha + compilation.offset
    assert_trace_replays(
        compilation, first, decode(compilation, first, with_trace=True), source_alpha
    )
    distinct_physical = {first}
    recovered_partitions = set()
    for source_set in sorted(source_optima):
        # Pin occupations choose a terminal partition, while all actual wire and
        # interior atoms remain free for the independent physical oracle.
        fixed = {}
        for cell in compilation.cells:
            i, j = cell.pair
            for pin in ("p1", "p3"):
                fixed[cell.prefix + pin] = int(compilation.source.nodes[j] in source_set)
            for pin in ("p2", "p4"):
                fixed[cell.prefix + pin] = int(compilation.source.nodes[i] in source_set)
        witness = maximum(compilation.graph.nodes, actual_edges, fixed=fixed)
        assert witness is not None and len(witness) == len(first)
        decoded = decode(compilation, witness, with_trace=True)
        assert_trace_replays(compilation, witness, decoded, source_alpha)
        assert decoded.selected == source_set
        recovered_partitions.add(decoded.selected)
        distinct_physical.add(witness)
    assert recovered_partitions == source_optima
    if name in ("K2", "K3"):
        assert len(distinct_physical) >= len(source_optima) > 1


def test_trace_replay_has_a_noncanonical_boundary_optimum():
    """A legal CE boundary absent from the canonical source encoder is essential."""
    metric, maximum = oracle()
    compilation = compile_graph(Graph(("a", "b", "c"), (("a", "b"), ("a", "c"), ("b", "c"))))
    edges = metric(compilation.coordinates)
    optimum = maximum(compilation.graph.nodes, edges)
    assert optimum is not None
    # A singleton occupied pin is an equal-envelope CE state, but an alternating
    # source lift has pin states only 0000, 0101 or 1010 in p1..p4 order.
    for cell in compilation.cells:
        for state in (1, 2, 4, 8):
            fixed = {cell.prefix + p: int(bool(state >> i & 1)) for i, p in enumerate(PINS)}
            witness = maximum(compilation.graph.nodes, edges, fixed=fixed)
            if witness is None or len(witness) != len(optimum):
                continue
            result = decode(compilation, witness, with_trace=True)
            assert_trace_replays(compilation, witness, result, 1)
            focus = next(r for r in result.trace.rewrites if r.cell == cell.prefix)
            assert set(focus.pins_after) < set(focus.pins_before)
            return
    pytest.fail("no global optimum with a noncanonical equal-envelope CE boundary was replayed")


def test_corrupted_source_to_wire_association_is_rejected():
    compilation = compile_graph(Graph(("a", "b", "c"), (("a", "b"), ("b", "c"))))
    bad = deepcopy(compilation.to_dict())
    bad["chains"]["a"], bad["chains"]["c"] = bad["chains"]["c"], bad["chains"]["a"]
    with pytest.raises(ValueError, match="mapping"):
        compilation_from_dict(bad)


@pytest.mark.parametrize("invalid", ["edge", "unknown"])
def test_invalid_physical_samples_fail_before_trace_construction(invalid):
    compilation = compile_graph(Graph(("a", "b"), (("a", "b"),)))
    selected = compilation.graph.edges[0] if invalid == "edge" else ("unknown",)
    with pytest.raises(ValueError, match="independent"):
        decode(compilation, selected, with_trace=True)


def test_empty_optimum_has_an_explicit_replayable_trace():
    compilation = compile_graph(Graph((), ()))
    result = decode(compilation, (), with_trace=True)
    assert result.trace is not None
    assert result.trace.rewrites == result.trace.chains == ()
    assert result.trace.logical_size == 0
    assert result.trace.profile == compilation.profile
