"""Unit-weight lifting and witness-based recovery for compiled crossing grids.

The optimum guarantee is conditional: every physical maximum independent set
decodes to a source maximum independent set. These routines do not solve or
certify global optimality of a supplied selection.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from functools import cache
from typing import TYPE_CHECKING

from .gadgets import DEFAULT_PROFILE
from .graph import Graph
from .lattice import induced_graph
from .solver import solve_mis

if TYPE_CHECKING:
    from .compiler import Compilation

PINS = ("p1", "p2", "p3", "p4")


@dataclass(frozen=True)
class DecodedSelection:
    selected: tuple[str, ...]
    physical_size: int
    offset: int

    @property
    def size(self) -> int:
        return len(self.selected)

    def to_dict(self) -> dict:
        return {
            "selected": list(self.selected),
            "size": self.size,
            "physical_size": self.physical_size,
            "offset": self.offset,
        }


def _selection(graph: Graph, values: Iterable[str], label: str) -> set[str]:
    if isinstance(values, (str, bytes)):
        raise ValueError(f"{label} must be an iterable of vertex IDs")
    try:
        selected = tuple(values)
    except TypeError as error:
        raise ValueError(f"{label} must be an iterable of vertex IDs") from error
    if any(not isinstance(v, str) for v in selected) or not graph.is_independent(selected):
        raise ValueError(f"{label} must be an independent set of distinct known vertices")
    return set(selected)


@cache
def _logical_witnesses(kind: str) -> tuple[tuple[str, ...], ...]:
    from .gadgets import target

    graph = target(kind)
    witnesses = []
    for mask in range(1 << len(graph.nodes)):
        selected = tuple(v for i, v in enumerate(graph.nodes) if mask >> i & 1)
        if graph.is_independent(selected):
            witnesses.append(selected)
    # Fewer occupied pins preserve more exterior choices when several witnesses
    # achieve the required cardinality. Names give a stable final tie break.
    return tuple(sorted(witnesses, key=lambda s: (len(set(s) & set(PINS)), s)))


@cache
def _physical_witness(
    kind: str, state: int, profile: str = DEFAULT_PROFILE
) -> tuple[str, ...] | None:
    from .gadgets import core

    result = solve_mis(
        induced_graph(core(kind, profile=profile)),
        fixed={pin: (state >> i) & 1 for i, pin in enumerate(PINS)},
    )
    return None if result is None else result.selected


def encode(compilation: "Compilation", source_selection: Iterable[str]) -> tuple[str, ...]:
    """Lift any source independent set with exactly the compilation's offset.

    Selected source vertices occupy all even positions of their logical paths;
    the others occupy all odd positions. Only constant-size cores are solved.
    """
    from .gadgets import offset, target

    source = _selection(compilation.source, source_selection, "source selection")
    current = {
        vertex
        for source_id, chain in compilation.chains.items()
        for vertex in chain[0 if source_id in source else 1 :: 2]
    }
    if not compilation.logical_graph.is_independent(current):
        raise ValueError("source selection does not lift to a logical independent set")
    for cell in compilation.cells:
        logical_names = {cell.prefix + v for v in target(cell.kind).nodes}
        old_count = len(current & logical_names)
        state = sum(1 << i for i, pin in enumerate(PINS) if cell.prefix + pin in current)
        witness = _physical_witness(cell.kind, state, compilation.profile)
        if witness is None or len(witness) != old_count + offset(cell.kind):
            raise ValueError(f"source selection cannot be encoded at cell {cell.prefix}")
        current.difference_update(logical_names)
        current.update(cell.prefix + v for v in witness)
    if not compilation.graph.is_independent(current):
        raise ValueError("encoded selection is not physically independent")
    if len(current) != len(source) + compilation.offset:
        raise ValueError("encoded selection does not have the required size offset")
    return tuple(sorted(current))


def decode(compilation: "Compilation", physical_selection: Iterable[str]) -> DecodedSelection:
    """Recover a source independent set using local witnesses and path counts.

    Every physical MIS is supported and yields a source MIS. Global optimality
    is not checked here. Other inputs are accepted only if every local rewrite,
    path count, source constraint and final size equation succeeds; unsupported
    nonoptimal selections raise ValueError. Equal-value dominated boundaries may
    occur in a physical MIS and are handled by deleting pins during rewrites.
    """
    from .gadgets import core, offset

    current = _selection(compilation.graph, physical_selection, "physical selection")
    physical_size = len(current)
    for cell in reversed(compilation.cells):
        physical_names = {cell.prefix + v for v in core(cell.kind, profile=compilation.profile)}
        old_count = len(current & physical_names)
        occupied_pins = {pin for pin in PINS if cell.prefix + pin in current}
        needed = old_count - offset(cell.kind)
        witness = next(
            (
                values
                for values in _logical_witnesses(cell.kind)
                if len(values) == needed and set(values).intersection(PINS) <= occupied_pins
            ),
            None,
        )
        if witness is None:
            raise ValueError(
                f"physical selection cannot be decoded at cell {cell.prefix}: "
                "no compatible logical witness of the required size"
            )
        current.difference_update(physical_names)
        current.update(cell.prefix + v for v in witness)
    if not compilation.logical_graph.is_independent(current):
        raise ValueError("decoded logical selection is not independent")

    selected = []
    for source_id, chain in compilation.chains.items():
        baseline = (len(chain) - 1) // 2
        count = len(current.intersection(chain))
        if count == baseline + 1:
            selected.append(source_id)
        elif count != baseline:
            raise ValueError(f"decoded chain for {source_id!r} has a cardinality deficit")
    if not compilation.source.is_independent(selected):
        raise ValueError("decoded source selection is not independent")
    if len(selected) != physical_size - compilation.offset:
        raise ValueError("decoded selection does not have the required size offset")
    return DecodedSelection(tuple(sorted(selected)), physical_size, compilation.offset)
