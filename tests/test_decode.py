"""End-to-end lifting, defective optimum recovery, and input rejection."""

from functools import cache
from itertools import combinations

import pytest

from crossing_lattice.graph import Graph
from crossing_lattice.solver import solve_mis


def compile_source(nodes, edges=()):
    from crossing_lattice.compiler import compile_graph

    return compile_graph(Graph(tuple(nodes), tuple(edges)))


def api():
    from crossing_lattice.decode import decode, encode

    return encode, decode


def test_decoded_result_reports_cardinality_without_asserting_optimality():
    from crossing_lattice.decode import DecodedSelection

    result = DecodedSelection(selected=("u",), physical_size=12, offset=11)
    assert result.size == 1
    assert result.to_dict() == {
        "selected": ["u"],
        "size": 1,
        "physical_size": 12,
        "offset": 11,
    }


def test_empty_and_singleton_selections_round_trip():
    encode, decode = api()
    for nodes, chosen in [((), ()), (("only",), ()), (("only",), ("only",))]:
        compilation = compile_source(nodes)
        lifted = encode(compilation, chosen)
        result = decode(compilation, lifted)
        assert result.selected == chosen
        assert result.physical_size == len(lifted)
        assert result.offset == compilation.offset


def test_all_independent_source_sets_through_four_vertices_round_trip():
    encode, decode = api()
    checked_graphs = checked_sets = 0
    for n in range(5):
        nodes = tuple(f"v{i}" for i in range(n))
        pairs = list(combinations(nodes, 2))
        for edge_mask in range(1 << len(pairs)):
            edges = tuple(e for j, e in enumerate(pairs) if edge_mask >> j & 1)
            compilation = compile_source(nodes, edges)
            for state in range(1 << n):
                chosen = tuple(v for i, v in enumerate(nodes) if state >> i & 1)
                if not compilation.source.is_independent(chosen):
                    continue
                lifted = encode(compilation, chosen)
                assert compilation.graph.is_independent(lifted)
                assert len(lifted) == len(chosen) + compilation.offset
                decoded = decode(compilation, lifted)
                assert decoded.size == len(chosen)
                assert compilation.source.is_independent(decoded.selected)
                checked_sets += 1
            checked_graphs += 1
    assert checked_graphs == 76
    assert checked_sets > checked_graphs


def test_decode_handles_equal_dominated_ce_boundary_in_a_global_optimum():
    """Lift a full-chain defect with a singleton CE pin of equal value to 0000."""
    from crossing_lattice.gadgets import core, offset, target
    from crossing_lattice.lattice import induced_graph

    _, decode = api()
    compilation = compile_source(("a", "b", "c"), (("a", "b"), ("a", "c"), ("b", "c")))
    source_optimum = solve_mis(compilation.source)
    canonical = {
        v
        for source, path in compilation.chains.items()
        for v in path[0 if source in source_optimum.selected else 1 :: 2]
    }

    @cache
    def physical_options(kind):
        graph = induced_graph(core(kind))
        return tuple(
            (
                state,
                solve_mis(
                    graph,
                    fixed={f"p{i + 1}": (state >> i) & 1 for i in range(4)},
                ),
            )
            for state in range(16)
        )

    # Shift a prefix or suffix of one baseline chain from odd to even sites.
    # This frees the wire neighbor of a newly occupied core pin without losing
    # cardinality. Keeping the canonical exterior would forbid that new pin.
    for source, path in compilation.chains.items():
        if source in source_optimum.selected:
            continue
        for split in range(0, len(path), 2):
            patterns = (
                set(path[: split + 1 : 2]) | set(path[split + 3 :: 2]),
                set(path[1 : max(1, split - 1) : 2]) | set(path[split::2]),
            )
            for pattern in patterns:
                logical = (canonical - set(path)) | pattern
                if len(logical) != len(canonical):
                    continue
                if not compilation.logical_graph.is_independent(logical):
                    continue
                for focus in compilation.cells:
                    lifted = set(logical)
                    exercised_boundary = None
                    for cell in compilation.cells:
                        names = {cell.prefix + v for v in target(cell.kind).nodes}
                        needed = len(lifted & names) + offset(cell.kind)
                        allowed = sum(
                            1 << i for i in range(4) if cell.prefix + f"p{i + 1}" in lifted
                        )
                        options = [
                            (state, solution)
                            for state, solution in physical_options(cell.kind)
                            if state & allowed == state
                            and solution is not None
                            and solution.size == needed
                            and (cell != focus or state in (1, 2, 4, 8, 3, 6))
                        ]
                        if not options:
                            break
                        state, solution = options[0]
                        lifted.difference_update(names)
                        lifted.update(cell.prefix + v for v in solution.selected)
                        if cell == focus:
                            exercised_boundary = state
                    else:
                        assert exercised_boundary in (1, 2, 4, 8, 3, 6)
                        assert compilation.graph.is_independent(lifted)
                        assert len(lifted) == source_optimum.size + compilation.offset
                        recovered = decode(compilation, lifted)
                        assert compilation.source.is_independent(recovered.selected)
                        assert recovered.size == source_optimum.size
                        return
    pytest.fail("No noncanonical equal-dominated physical optimum was exercised")


def test_decode_accepts_a_defective_logical_chain_optimum_after_physical_lift():
    """A K2 logical optimum can occupy both first endpoints without selecting both lines."""
    from crossing_lattice.gadgets import core, offset, target
    from crossing_lattice.lattice import induced_graph

    _, decode = api()
    compilation = compile_source(("a", "b"), (("a", "b"),))
    chains = list(compilation.chains.values())
    logical_selected = set(chains[0][::2]) | set(chains[1][1::2])
    # A baseline chain can instead occupy its first endpoint by moving the
    # nearest occupied odd site, provided that endpoint has no conflict edge.
    defect = None
    for path_index in (0, 1):
        other = chains[1 - path_index]
        path = chains[path_index]
        candidate = set(other[::2]) | set(path[1::2])
        candidate.remove(path[1])
        candidate.add(path[0])
        if compilation.logical_graph.is_independent(candidate):
            defect = candidate
            break
    assert defect is not None
    logical_selected = defect
    assert sum(path[0] in logical_selected for path in chains) == 2
    physical_selected = set(logical_selected)
    for cell in compilation.cells:
        pins = {f"p{i}": int(cell.prefix + f"p{i}" in physical_selected) for i in range(1, 5)}
        logical_core = {cell.prefix + v for v in target(cell.kind).nodes}
        old_count = len(physical_selected & logical_core)
        solution = solve_mis(induced_graph(core(cell.kind)), fixed=pins)
        assert solution is not None and solution.size == old_count + offset(cell.kind)
        physical_selected.difference_update(logical_core)
        physical_selected.update(cell.prefix + v for v in solution.selected)
    assert compilation.graph.is_independent(physical_selected)
    assert len(physical_selected) == compilation.offset + 1
    recovered = decode(compilation, physical_selected)
    assert recovered.size == 1
    assert compilation.source.is_independent(recovered.selected)


@pytest.mark.parametrize("selection", [("unknown",), ("a", "a"), ("a", "b"), None, "a"])
def test_encode_rejects_invalid_source_selections(selection):
    encode, _ = api()
    compilation = compile_source(("a", "b"), (("a", "b"),))
    with pytest.raises(ValueError):
        encode(compilation, selection)


@pytest.mark.parametrize("selection", [("unknown",), ("only", "only"), None, "only"])
def test_decode_rejects_invalid_physical_selections(selection):
    _, decode = api()
    compilation = compile_source(("only",))
    with pytest.raises(ValueError):
        decode(compilation, selection)


def test_decode_rejects_an_edge_and_a_strictly_deficient_selection():
    _, decode = api()
    compilation = compile_source(("a", "b"), (("a", "b"),))
    with pytest.raises(ValueError, match="independent"):
        decode(compilation, compilation.graph.edges[0])
    with pytest.raises(ValueError, match="decode|deficit|size|cardinality"):
        decode(compilation, ())


@pytest.mark.parametrize("kind", ["X25", "CE9"])
def test_rewrite_witnesses_cover_every_optimum_eligible_boundary(kind):
    from crossing_lattice.decode import _logical_witnesses
    from crossing_lattice.gadgets import PINS, core, offset, target
    from crossing_lattice.lattice import induced_graph

    physical = induced_graph(core(kind))
    values = [
        solve_mis(physical, fixed={pin: (s >> i) & 1 for i, pin in enumerate(PINS)})
        for s in range(16)
    ]
    covered = 0
    for s, optimum in enumerate(values):
        if optimum is None:
            continue
        envelope = max(values[t].size for t in range(16) if t & ~s == 0 and values[t])
        if optimum.size != envelope:
            continue
        pins = {pin for i, pin in enumerate(PINS) if s >> i & 1}
        compatible = [
            witness
            for witness in _logical_witnesses(kind)
            if len(witness) == optimum.size - offset(kind) and set(witness) & set(PINS) <= pins
        ]
        assert compatible, (kind, s)
        assert all(target(kind).is_independent(witness) for witness in compatible)
        covered += 1
    assert covered == (16 if kind == "X25" else 9)
