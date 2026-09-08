"""Exact small-graph MIS with optional fixed boundary occupancy.

Adapted from QudeAnalog's cached bitmask MWIS kernel; see UPSTREAM.md.
Changed: integer cardinality, validated unit graph, explicit pins, bounded API.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from functools import cache

from .graph import Graph


@dataclass(frozen=True)
class Solution:
    selected: tuple[str, ...]

    @property
    def size(self) -> int:
        return len(self.selected)

    def to_dict(self) -> dict:
        return {"size": self.size, "selected": list(self.selected), "optimal": True}


def solve_mis(
    graph: Graph, *, fixed: Mapping[str, int] | None = None, max_vertices: int = 80
) -> Solution | None:
    """Return a lexicographically chosen exact optimum, or None for infeasible pins.

    Exponential-time reference solver. The vertex limit is a safety bound, not a
    performance guarantee. Fixed zeroes exclude vertices and fixed ones occupy them.
    """
    if type(max_vertices) is not int or max_vertices < 0:
        raise ValueError("vertex limit must be a nonnegative integer")
    if len(graph.nodes) > max_vertices:
        raise ValueError(f"exact solver vertex limit is {max_vertices}")
    fixed = {} if fixed is None else fixed
    graph.validate_boundary(fixed)
    nodes = graph.nodes
    position = {node: index for index, node in enumerate(nodes)}
    neighbors = [0] * len(nodes)
    for left, right in graph.edges:
        i, j = position[left], position[right]
        neighbors[i] |= 1 << j
        neighbors[j] |= 1 << i
    occupied = tuple(node for node, value in fixed.items() if value == 1)
    if not graph.is_independent(occupied):
        return None
    forced = sum(1 << position[node] for node in occupied)
    available = (1 << len(nodes)) - 1
    for node in fixed:
        available &= ~(1 << position[node])
    for node in occupied:
        available &= ~neighbors[position[node]]

    def selected_ids(mask: int) -> tuple[str, ...]:
        return tuple(node for i, node in enumerate(nodes) if mask & (1 << i))

    @cache
    def solve(mask: int) -> int:
        if not mask:
            return 0
        isolated = 0
        remaining = mask
        while remaining:
            bit = remaining & -remaining
            remaining ^= bit
            if not neighbors[bit.bit_length() - 1] & mask:
                isolated |= bit
        if isolated:
            return isolated | solve(mask & ~isolated)
        candidates = (i for i in range(len(nodes)) if mask & (1 << i))
        branch = max(candidates, key=lambda i: (neighbors[i] & mask).bit_count())
        bit = 1 << branch
        include = bit | solve(mask & ~bit & ~neighbors[branch])
        exclude = solve(mask & ~bit)
        if include.bit_count() != exclude.bit_count():
            return include if include.bit_count() > exclude.bit_count() else exclude
        return include if selected_ids(include) < selected_ids(exclude) else exclude

    try:
        return Solution(selected_ids(forced | solve(available)))
    finally:
        solve.cache_clear()
