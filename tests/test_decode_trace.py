"""The exported trace must replay the actual decoder without changing its result."""

from dataclasses import FrozenInstanceError

import pytest

from crossing_lattice.compiler import compile_graph
from crossing_lattice.decode import decode, encode
from crossing_lattice.gadgets import PINS, core, target
from crossing_lattice.graph import Graph


@pytest.mark.parametrize("profile", ["compact", "baseline"])
def test_trace_replays_core_changes_and_complete_chain_decisions(profile):
    compiled = compile_graph(Graph(("a", "b", "c"), (("a", "b"), ("b", "c"))), profile=profile)
    physical = encode(compiled, ("a", "c"))
    plain = decode(compiled, physical)
    result = decode(compiled, reversed(physical), with_trace=True)
    assert result.selected == plain.selected == ("a", "c")
    assert result.to_dict().keys() == {"selected", "size", "physical_size", "offset", "trace"}
    assert plain.trace is None and "trace" not in plain.to_dict()
    trace = result.trace
    assert trace.profile == profile
    assert [item.cell for item in trace.rewrites] == [
        cell.prefix for cell in reversed(compiled.cells)
    ]
    current = set(physical)
    for cell, step in zip(reversed(compiled.cells), trace.rewrites, strict=True):
        core_names = {cell.prefix + v for v in core(cell.kind, profile=profile)}
        assert set(step.physical_selected) == current & core_names
        assert step.kind == cell.kind
        assert set(step.pins_before) == current & {cell.prefix + p for p in PINS}
        assert set(step.pins_after) <= set(step.pins_before)
        assert set(step.pins_after) == set(step.logical_selected) & {cell.prefix + p for p in PINS}
        logical_ids = tuple(v.removeprefix(cell.prefix) for v in step.logical_selected)
        assert target(cell.kind).is_independent(logical_ids)
        assert len(step.physical_selected) - len(step.logical_selected) == step.offset
        current.difference_update(step.physical_selected)
        current.update(step.logical_selected)
    assert compiled.logical_graph.is_independent(current)
    assert trace.logical_size == len(current) == len(physical) - compiled.gadget_offset
    assert len(trace.chains) == len(compiled.source.nodes)
    for decision in trace.chains:
        chain = compiled.chains[decision.source]
        assert decision.length == len(chain)
        assert decision.baseline == (len(chain) - 1) // 2
        assert decision.selected == tuple(v for v in chain if v in current)
        assert decision.selected_count == len(decision.selected)
        assert decision.decoded_selected == (decision.selected_count == decision.baseline + 1)
    assert tuple(d.source for d in trace.chains if d.decoded_selected) == result.selected
    assert result.to_dict() == decode(compiled, physical, with_trace=True).to_dict()
    exported = result.to_dict()
    exported["trace"]["rewrites"][0]["physical_selected"].clear()
    assert trace.rewrites[0].physical_selected
    with pytest.raises(FrozenInstanceError):
        trace.logical_size = 0
    with pytest.raises(FrozenInstanceError):
        trace.chains[0].baseline = 0


@pytest.mark.parametrize("nodes,selected", [((), ()), (("v",), ()), (("v",), ("v",))])
def test_trace_handles_empty_singleton_and_supported_nonoptimal_samples(nodes, selected):
    compiled = compile_graph(Graph(nodes, ()))
    result = decode(compiled, encode(compiled, selected), with_trace=True)
    assert result.selected == selected
    assert result.trace.rewrites == ()
    assert result.trace.logical_size == len(selected)
    assert len(result.trace.chains) == len(nodes)
    assert "optimal" not in result.to_dict()
    assert result.to_dict()["trace"]["schema_version"] == 1


@pytest.mark.parametrize("value", [None, 0, 1, "yes", []])
def test_trace_flag_requires_a_boolean(value):
    compiled = compile_graph(Graph((), ()))
    with pytest.raises(ValueError, match="with_trace"):
        decode(compiled, (), with_trace=value)
