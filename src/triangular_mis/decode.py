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
class CoreRewrite:
    """One actual replacement; every vertex ID is global to the compilation."""

    cell: str
    kind: str
    physical_selected: tuple[str, ...]
    logical_selected: tuple[str, ...]
    pins_before: tuple[str, ...]
    pins_after: tuple[str, ...]
    offset: int

    def to_dict(self) -> dict:
        return {
            "cell": self.cell,
            "kind": self.kind,
            "physical_selected": list(self.physical_selected),
            "logical_selected": list(self.logical_selected),
            "pins_before": list(self.pins_before),
            "pins_after": list(self.pins_after),
            "physical_count": len(self.physical_selected),
            "logical_count": len(self.logical_selected),
            "offset": self.offset,
        }


@dataclass(frozen=True)
class ChainCount:
    """Final occupancy on a full copy chain; selected IDs retain path order."""

    source: str
    length: int
    baseline: int
    selected: tuple[str, ...]
    decoded_selected: bool

    @property
    def selected_count(self) -> int:
        return len(self.selected)

    def to_dict(self) -> dict:
        return {
            "source": self.source,
            "length": self.length,
            "baseline": self.baseline,
            "selected": list(self.selected),
            "selected_count": self.selected_count,
            "decoded_selected": self.decoded_selected,
        }


@dataclass(frozen=True)
class DecodeTrace:
    """Auditable decoder steps; this record does not certify global optimality."""

    profile: str
    rewrites: tuple[CoreRewrite, ...]
    chains: tuple[ChainCount, ...]
    logical_size: int

    def to_dict(self) -> dict:
        return {
            "schema_version": 1,
            "profile": self.profile,
            "rewrites": [step.to_dict() for step in self.rewrites],
            "chains": [chain.to_dict() for chain in self.chains],
            "logical_size": self.logical_size,
        }


@dataclass(frozen=True)
class DecodedSelection:
    selected: tuple[str, ...]
    physical_size: int
    offset: int
    trace: DecodeTrace | None = None

    @property
    def size(self) -> int:
        return len(self.selected)

    def to_dict(self) -> dict:
        payload = {
            "selected": list(self.selected),
            "size": self.size,
            "physical_size": self.physical_size,
            "offset": self.offset,
        }
        if self.trace is not None:
            payload["trace"] = self.trace.to_dict()
        return payload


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


def decode(
    compilation: "Compilation", physical_selection: Iterable[str], *, with_trace: bool = False
) -> DecodedSelection:
    """Recover a source independent set using local witnesses and path counts.

    Every physical MIS is supported and yields a source MIS. Global optimality
    is not checked here. Other inputs are accepted only if every local rewrite,
    path count, source constraint and final size equation succeeds; unsupported
    nonoptimal selections raise ValueError. Equal-value dominated boundaries may
    occur in a physical MIS and are handled by deleting pins during rewrites.
    Set with_trace=True to include immutable records of these actual rewrites
    and final chain decisions. The default serialized result remains compact.
    """
    from .gadgets import core, offset

    if type(with_trace) is not bool:
        raise ValueError("with_trace must be a boolean")
    current = _selection(compilation.graph, physical_selection, "physical selection")
    physical_size = len(current)
    rewrites = []
    chain_counts = []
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
        if with_trace:
            rewrites.append(
                CoreRewrite(
                    cell=cell.prefix,
                    kind=cell.kind,
                    physical_selected=tuple(sorted(current & physical_names)),
                    logical_selected=tuple(cell.prefix + v for v in witness),
                    pins_before=tuple(cell.prefix + p for p in PINS if p in occupied_pins),
                    pins_after=tuple(cell.prefix + p for p in PINS if p in witness),
                    offset=offset(cell.kind),
                )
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
        if with_trace:
            chain_counts.append(
                ChainCount(
                    source=source_id,
                    length=len(chain),
                    baseline=baseline,
                    selected=tuple(v for v in chain if v in current),
                    decoded_selected=count == baseline + 1,
                )
            )
    if not compilation.source.is_independent(selected):
        raise ValueError("decoded source selection is not independent")
    if len(selected) != physical_size - compilation.offset:
        raise ValueError("decoded selection does not have the required size offset")
    trace = (
        DecodeTrace(compilation.profile, tuple(rewrites), tuple(chain_counts), len(current))
        if with_trace
        else None
    )
    return DecodedSelection(tuple(sorted(selected)), physical_size, compilation.offset, trace)
