"""Independent structural certificate for arbitrary CE9/X25 placements.

No source MIS solve, saved certificate, coordinate hash, or grid reconstruction
is used. Coordinates determine every physical edge. Adapted from
tools/verify_mapping.py of triangular-mis (Apache-2.0).
"""

from functools import cache

from crossing_lattice import gadgets
from crossing_lattice.graph import Graph

from .boundary import PINS, boundary_table, verify_tensor_contract
from .exact import edges_from_coordinates


def edge(a, b):
    return tuple(sorted((a, b)))


def verify_copy_tree(graph, copies):
    """Certify a once-subdivided tree and return its inactive-state baseline.

    External contacts must touch only copies; this local check cannot inspect
    external wiring. For k copies the subdivision vertices form an independent
    set of size k-1. Any nonempty set J of selected subdivision vertices covers
    at least |J|+1 copies, because its corresponding edges form a forest. Thus
    the unique independent set of size k is all copies. Forbidding any nonempty
    subset of copies leaves optimum exactly k-1, with all subdivision vertices
    as a witness. This is the same allowed-boundary contract as an odd COPY path.
    """
    copies = set(copies)
    nodes = set(graph.nodes)
    if not copies or not copies <= nodes:
        raise ValueError("copies must be a nonempty subset of tree vertices")
    subdivisions = nodes - copies
    if len(subdivisions) != len(copies) - 1:
        raise ValueError("a copy tree needs one fewer subdivision vertex than copies")
    neighbors = {a: set() for a in nodes}
    for a, b in graph.edges:
        if (a in copies) == (b in copies):
            raise ValueError("every copy-tree edge must join the two partitions")
        neighbors[a].add(b)
        neighbors[b].add(a)
    if any(len(neighbors[a]) != 2 for a in subdivisions):
        raise ValueError("every subdivision vertex must have degree two")
    reached, pending = set(), [min(copies)]
    while pending:
        a = pending.pop()
        if a not in reached:
            reached.add(a)
            pending.extend(neighbors[a] - reached)
    if reached != nodes:
        raise ValueError("copy tree must be connected")
    return len(subdivisions)


def verify_copy_composition(source, logical, groups):
    """Certify logical COPY networks; groups maps each source to (copies, rest).

    Every induced group must be a once-subdivided tree. Only copies can have
    inter-group contacts, whose owner pairs must be exactly the source edges.
    Selecting all copies for a source independent set and all subdivisions
    elsewhere gives baseline + |S|. Conversely, only groups selecting all
    copies can exceed their baseline; these groups form a source independent
    set. Thus alpha(logical) = baseline + alpha(source), without either solve.
    Core replacement and physical geometry are checked by verify_embedding.
    """
    if set(groups) != set(source.nodes):
        raise ValueError("copy groups must represent exactly the source vertices")
    owners, copies, local_edges = {}, set(), {v: [] for v in groups}
    for v, (active, inactive) in groups.items():
        for a in (*active, *inactive):
            if a in owners:
                raise ValueError("copy groups must partition logical vertices")
            owners[a] = v
        copies.update(active)
    if set(owners) != set(logical.nodes):
        raise ValueError("copy groups must partition logical vertices")
    conflicts = set()
    for a, b in logical.edges:
        u, v = owners[a], owners[b]
        if u == v:
            local_edges[u].append((a, b))
        else:
            if a not in copies or b not in copies:
                raise ValueError("external contact must join copy vertices")
            conflicts.add(edge(u, v))
    if conflicts != set(source.edges):
        raise ValueError("logical conflicts disagree with source edges")
    return sum(
        verify_copy_tree(Graph(tuple(active) + tuple(inactive), tuple(local_edges[v])), active)
        for v, (active, inactive) in groups.items()
    )


@cache
def certified_core(kind):
    """Solve all boundaries once per immutable packaged core in this process."""
    sites = gadgets.core(kind)
    physical_edges = edges_from_coordinates(sites)
    target_edges = (("p1", "a"), ("a", "p3"), ("p2", "b"), ("b", "p4"))
    if kind == "CE9":
        target_edges += (("p1", "p4"),)
    target_nodes = (*PINS, "a", "b")
    offset = gadgets.offset(kind)
    verify_tensor_contract(
        boundary_table(sites, physical_edges),
        boundary_table(target_nodes, target_edges),
        offset,
    )
    return tuple(sites), physical_edges, target_nodes, target_edges, offset


def verify_embedding(source, coordinates, cells, groups):
    """Certify an induced physical embedding with arbitrary COPY trees.

    Reconstruct both graphs, check the full core boundary contracts and COPY
    composition, and return (physical, logical, copy baseline, core offset).
    No path ordering, source solution or declared physical edge is trusted.
    """
    physical_nodes = set(coordinates)
    physical_edges = set(edges_from_coordinates(coordinates))
    neighbors = {a: set() for a in physical_nodes}
    for a, b in physical_edges:
        neighbors[a].add(b)
        neighbors[b].add(a)

    logical_nodes, logical_edges = set(physical_nodes), set(physical_edges)
    occupied_cores, all_pins = set(), set()
    core_offset = 0
    for cell in cells:
        nodes, edges, target_nodes, target_edges, offset = certified_core(cell.kind)
        core_nodes = {cell.prefix + v for v in nodes}
        pins = {cell.prefix + v for v in PINS}
        virtual = {cell.prefix + v for v in ("a", "b")}
        if not core_nodes <= physical_nodes or core_nodes & occupied_cores:
            raise ValueError("cores must exist and be vertex disjoint")
        if virtual & logical_nodes:
            raise ValueError("virtual core IDs collide with existing vertices")
        actual = {edge(a, b) for a in core_nodes for b in neighbors[a] if b in core_nodes}
        expected = {edge(cell.prefix + a, cell.prefix + b) for a, b in edges}
        if actual != expected:
            raise ValueError("physical core differs from certified labeled graph")
        if any(neighbors[a] - core_nodes for a in core_nodes - pins):
            raise ValueError("external edge touches a core interior")
        logical_nodes.difference_update(core_nodes - pins)
        logical_nodes.update(cell.prefix + v for v in target_nodes)
        logical_edges.difference_update(actual)
        logical_edges.update(edge(cell.prefix + a, cell.prefix + b) for a, b in target_edges)
        occupied_cores.update(core_nodes)
        all_pins.update(pins)
        core_offset += offset

    copies = {a for active, _ in groups.values() for a in active}
    if not all_pins <= copies:
        raise ValueError("core pins must be copy vertices")
    physical = Graph(tuple(physical_nodes), tuple(physical_edges))
    logical = Graph(tuple(logical_nodes), tuple(logical_edges))
    baseline = verify_copy_composition(source, logical, groups)
    return physical, logical, baseline, core_offset
