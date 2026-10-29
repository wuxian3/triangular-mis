"""Independent, standard-library exact MIS oracle for bounded verification cases.

This tool does not import the compiler, production solver, or lattice routines.
It splits connected components after every include/exclude branch. Its explicit
vertex limit is an input bound, not a runtime guarantee for arbitrary graphs.
"""

from collections.abc import Iterable, Mapping
from functools import cache


def edges_from_coordinates(
    coordinates: Mapping[str, tuple[int, int]],
) -> tuple[tuple[str, str], ...]:
    """Reconstruct all unit-distance edges using the exact integer metric."""
    if not isinstance(coordinates, Mapping):
        raise ValueError("coordinates must be a mapping")
    sites = {}
    for node, point in coordinates.items():
        if not isinstance(node, str) or not node:
            raise ValueError("node IDs must be nonempty strings")
        if (
            not isinstance(point, (tuple, list))
            or len(point) != 2
            or any(type(value) is not int for value in point)
        ):
            raise ValueError("coordinates must contain two integer values")
        sites[node] = tuple(point)
    occupants = {point: node for node, point in sites.items()}
    if len(occupants) != len(sites):
        raise ValueError("duplicate coordinates")
    # 4*(dq^2+dq*dr+dr^2) = 3*dq^2+(dq+2*dr)^2, so unit
    # distance forces |dq|,|dr| <= 1. Keep one direction per undirected edge.
    offsets = [
        (dq, dr)
        for dq in (0, 1)
        for dr in (-1, 0, 1)
        if dq * dq + dq * dr + dr * dr == 1 and (dq > 0 or dr > 0)
    ]
    edges = []
    for left, (q, r) in sites.items():
        for dq, dr in offsets:
            right = occupants.get((q + dq, r + dr))
            if right is not None:
                edges.append(tuple(sorted((left, right))))
    return tuple(sorted(edges))


def maximum_independent_set(
    nodes: Iterable[str],
    edges: Iterable[tuple[str, str]],
    *,
    fixed: Mapping[str, int] | None = None,
    max_vertices: int = 2000,
) -> tuple[str, ...] | None:
    """Return the lexicographically first optimum, or None for infeasible pins.

    A fixed value of zero excludes a node; one occupies it. Only a unit-weight
    simple graph is accepted. Duplicate undirected edges have no effect.
    """
    nodes = tuple(nodes)
    if any(not isinstance(node, str) or not node for node in nodes):
        raise ValueError("node IDs must be nonempty strings")
    if len(set(nodes)) != len(nodes):
        raise ValueError("duplicate node IDs")
    if type(max_vertices) is not int or max_vertices < 0:
        raise ValueError("vertex limit must be a nonnegative integer")
    if len(nodes) > max_vertices:
        raise ValueError(f"independent oracle vertex limit is {max_vertices}")
    nodes = tuple(sorted(nodes))
    index = {node: i for i, node in enumerate(nodes)}
    adjacency = [0] * len(nodes)
    for edge in edges:
        if not isinstance(edge, (tuple, list)) or len(edge) != 2:
            raise ValueError("each edge must have two endpoints")
        left, right = edge
        if left not in index or right not in index:
            raise ValueError("edge has an unknown endpoint")
        if left == right:
            raise ValueError("self-loop edges are not allowed")
        a, b = index[left], index[right]
        adjacency[a] |= 1 << b
        adjacency[b] |= 1 << a
    fixed = {} if fixed is None else fixed
    if not isinstance(fixed, Mapping):
        raise ValueError("fixed values must be a mapping")
    for node, value in fixed.items():
        if node not in index:
            raise ValueError("fixed value has an unknown node")
        if type(value) is not int or value not in (0, 1):
            raise ValueError("fixed values must be integer zero or one")
    forced = sum(1 << index[node] for node, value in fixed.items() if value)
    available = (1 << len(nodes)) - 1
    for node, value in fixed.items():
        bit = 1 << index[node]
        available &= ~bit
        if value:
            if adjacency[index[node]] & forced:
                return None
            available &= ~adjacency[index[node]]

    @cache
    def solve(remaining: int) -> int:
        if not remaining or not remaining & (remaining - 1):
            return remaining
        # Components are detected on the current subproblem, so deleted nodes
        # can expose additional factorization without using gadget information.
        component = remaining & -remaining
        frontier = component
        while frontier:
            bit = frontier & -frontier
            frontier ^= bit
            reached = adjacency[bit.bit_length() - 1] & remaining & ~component
            component |= reached
            frontier |= reached
        if component != remaining:
            return solve(component) | solve(remaining ^ component)
        pivot = max(
            (i for i in range(len(nodes)) if remaining >> i & 1),
            key=lambda i: (adjacency[i] & remaining).bit_count(),
        )
        bit = 1 << pivot
        occupied = bit | solve(remaining & ~bit & ~adjacency[pivot])
        vacant = solve(remaining & ~bit)
        if occupied.bit_count() != vacant.bit_count():
            return occupied if occupied.bit_count() > vacant.bit_count() else vacant
        # At equal cardinality the set containing the first differing sorted
        # node has the lexicographically smaller tuple of occupied node IDs.
        difference = occupied ^ vacant
        return occupied if occupied & (difference & -difference) else vacant

    try:
        selected = forced | solve(available)
        return tuple(node for i, node in enumerate(nodes) if selected >> i & 1)
    finally:
        solve.cache_clear()
