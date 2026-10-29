"""Deterministic optimization of the compact crossing grid.

Reuse certified cell geometry; restrict each COPY path to a north-to-east
route. No solver, random search, or additional runtime dependency is used.
"""

from collections import Counter
from dataclasses import replace
from functools import cache
from itertools import pairwise

from . import gadgets
from .compiler import Cell, Compilation, _validate_chains
from .graph import Graph
from .lattice import RING, induced_graph, translate

# Induced odd paths on the packaged CE9 sites, indexed by externally used pins.
# They retain the two channel identities and even-index source conflicts.
# Tests enumerate every external forbidden-pin subset for all 15 entries.
CE_CONTACT_PATHS = {
    (): (("p1",), ("p4",)),
    ("p1",): (("p1",), ("p4",)),
    ("p2",): (("v01",), ("p2",)),
    ("p1", "p2"): (("p1",), ("p2", "v03", "v05")),
    ("p3",): (("p3",), ("p4",)),
    ("p1", "p3"): (("p1", "p4", "p3"), ("v02",)),
    ("p2", "p3"): (("p3",), ("p2", "v01", "v02")),
    ("p1", "p2", "p3"): (("p1", "p4", "p3"), ("p2", "v01", "v02")),
    ("p4",): (("p1",), ("p4",)),
    ("p1", "p4"): (("p1",), ("p4",)),
    ("p2", "p4"): (("p1",), ("p2", "v01", "v02", "p3", "p4")),
    ("p1", "p2", "p4"): (("p1",), ("p2", "v01", "v02", "p3", "p4")),
    ("p3", "p4"): (("p3",), ("p4",)),
    ("p1", "p3", "p4"): (("p1", "v05", "v03", "p2", "v01", "v02", "p3"), ("p4",)),
    ("p2", "p3", "p4"): (("p3",), ("p2", "v03", "v05", "p1", "p4")),
}


def edge(a, b):
    return tuple(sorted((a, b)))


def frontier_order(source):
    neighbors = {v: set() for v in source.nodes}
    for a, b in source.edges:
        neighbors[a].add(b)
        neighbors[b].add(a)
    remaining = set(source.nodes)
    done = set()
    order = []
    while remaining:

        def score(v):
            future = remaining - {v}
            active = sum(bool(neighbors[u] & future) for u in done | {v})
            return active, -len(neighbors[v] & done), len(neighbors[v] & future), v

        v = min(remaining, key=score)
        order.append(v)
        done.add(v)
        remaining.remove(v)
    return tuple(order)


def optimize_order(source, *, reuse_tracks=False):
    """One deterministic insertion sweep minimizing the constructed atom count."""

    def atom_count(order):
        return track_schedule(source, order, reuse_tracks=reuse_tracks)[3]["atoms"]

    seeds = (source.nodes, frontier_order(source))
    candidates = seeds + tuple(tuple(reversed(seed)) for seed in seeds)
    order = min(candidates, key=lambda p: (atom_count(p), p))
    cost = atom_count(order)
    # ponytail: one insertion sweep; more sweeps if measured quality warrants their cost.
    for vertex in tuple(order):
        rest = tuple(v for v in order if v != vertex)
        best = order
        for i in range(len(order)):
            trial = rest[:i] + (vertex,) + rest[i:]
            value = atom_count(trial)
            if value < cost:
                best, cost = trial, value
        order = best
    return order


def track_schedule(source, order, *, reuse_tracks=True):
    """Route north-to-east paths, reusing expired rows without COPY branches.

    A turning vertex must be below all its earlier neighbors. Rows occupied
    through the current column remain unavailable until that column is done.
    Taking row i at step i is always possible, so every assigned row is <= i.
    """
    if len(order) != len(source.nodes) or set(order) != set(source.nodes):
        raise ValueError("order must be a permutation of the source vertices")
    position = {v: i for i, v in enumerate(order)}
    neighbors = [set() for _ in order]
    for a, b in source.edges:
        i, j = position[a], position[b]
        neighbors[i].add(j)
        neighbors[j].add(i)
    rows, occupied, routes, tiles = {}, {}, {}, {}
    for i, ns in enumerate(neighbors):
        earlier, later = sorted(j for j in ns if j < i), sorted(j for j in ns if j > i)
        occupied = {r: end for r, end in occupied.items() if end >= i}
        row = i
        if reuse_tracks:
            row = max((rows[j] for j in earlier), default=-1) + 1
            while row in occupied:
                row += 1
        rows[i] = row
        route = []
        if earlier:
            top = min(rows[j] for j in earlier)
            stop = row - 1 if later else max(rows[j] for j in earlier)
            route.extend(((r, i), "V") for r in range(top, stop + 1))
        if earlier and later:
            route.append(((row, i), "T"))
        if later:
            start = i + 1 if earlier else min(later)
            route.extend(((row, j), "H") for j in range(start, max(later) + 1))
            occupied[row] = max(later)
        routes[i] = route
        for location, direction in route:
            channels = tiles.setdefault(location, {})
            assert direction not in channels
            channels[direction] = i
    kinds = {}
    for location, channels in tiles.items():
        if len(channels) == 2:
            assert set(channels) == {"H", "V"}
            kinds[location] = "CE9" if channels["V"] in neighbors[channels["H"]] else "X25"
        else:
            kinds[location] = next(iter(channels))
    counts = Counter(kinds.values())
    isolated = sum(not ns for ns in neighbors)
    horizontal_only = sum(bool(ns) and min(ns) > i for i, ns in enumerate(neighbors))
    singles = counts["H"] + counts["V"]
    atoms = (
        33 * counts["CE9"]
        + 43 * counts["X25"]
        + 14 * singles
        + 12 * counts["T"]
        - 13 * (len(order) - isolated)
        + 2 * horizontal_only
        + isolated
    )
    ledger = dict(
        ce=counts["CE9"],
        cross=counts["X25"],
        single_channel_cells=singles,
        turns=counts["T"],
        horizontal_only=horizontal_only,
        isolated=isolated,
        atoms=atoms,
        tracks=max((r for r, _ in tiles), default=-1) + 1,
    )
    return routes, tiles, kinds, ledger


def compile_sparse(source, order, *, reuse_tracks=False):
    routes, tiles, kinds, ledger = track_schedule(source, order, reuse_tracks=reuse_tracks)
    sites, segments, cells = {}, {}, []
    core_edges, interiors, virtual, logical_core_edges = set(), set(), set(), set()
    for (i, j), kind in kinds.items():
        center = (14 * j, -14 * i)
        prefix = f"c:{i}:{j}:"
        if kind in ("H", "V", "T"):
            points = (
                gadgets.turn_path()
                if kind == "T"
                else [(k, 0) if kind == "H" else (0, -k) for k in range(-6, 7)]
            )
            names = tuple(f"{prefix}pass:{k}" for k in range(len(points)))
            sites.update(
                {name: translate(p, center) for name, p in zip(names, points, strict=True)}
            )
            segments[tiles[i, j][kind], (i, j)] = names
            continue
        # pair indices retain source.nodes semantics for existing decoder checks.
        horizontal, vertical = tiles[i, j]["H"], tiles[i, j]["V"]
        pair = (source.nodes.index(order[horizontal]), source.nodes.index(order[vertical]))
        cells.append(Cell(prefix, kind, pair, center))
        core = gadgets.core(kind)
        sites.update({prefix + name: translate(p, center) for name, p in core.items()})
        core_edges.update(edge(prefix + a, prefix + b) for a, b in induced_graph(core).edges)
        interiors.update(prefix + name for name in core if name not in gadgets.PINS)
        virtual.update((prefix + "a", prefix + "b"))
        logical_core_edges.update(
            edge(prefix + a, prefix + b) for a, b in gadgets.target(kind).edges
        )
        arms = {}
        for pin, points in gadgets.arms(kind).items():
            names = (prefix + pin,) + tuple(f"{prefix}{pin}:w{k}" for k in range(1, len(points)))
            sites.update(
                {name: translate(p, center) for name, p in zip(names, points, strict=True)}
            )
            arms[pin] = names
        segments[vertical, (i, j)] = tuple(reversed(arms["p1"])) + (prefix + "a",) + arms["p3"]
        segments[horizontal, (i, j)] = tuple(reversed(arms["p2"])) + (prefix + "b",) + arms["p4"]

    chains = {}
    for i, node in enumerate(order):
        route = routes[i]
        if not route:
            name = f"s:{i}"
            sites[name] = (-20, -20 * i)
            chains[node] = (name,)
            continue
        pieces = [segments[i, location] for location, _ in route]
        chain = list(pieces[0])
        for k, piece in enumerate(pieces[1:]):
            a, b = sites[chain[-1]], sites[piece[0]]
            delta = (b[0] - a[0], b[1] - a[1])
            assert delta in ((2, 0), (0, -2))
            name = f"w:{i}:{k}"
            sites[name] = (a[0] + delta[0] // 2, a[1] + delta[1] // 2)
            chain.append(name)
            chain.extend(piece)
        # First/last interactions are CE cells. Remove their free even-length arms.
        first_pin = "p1" if route[0][1] == "V" else "p2"
        last_pin = "p3" if route[-1][1] == "V" else "p4"
        left = len(gadgets.arms("CE9")[first_pin]) - 1
        right = len(gadgets.arms("CE9")[last_pin]) - 1
        for name in chain[:left] + chain[-right:]:
            del sites[name]
        chains[node] = tuple(chain[left:-right])

    wire_edges = {
        edge(a, b)
        for chain in chains.values()
        for a, b in pairwise(chain)
        if a in sites and b in sites
    }
    physical = induced_graph(sites)
    assert set(physical.edges) == wire_edges | core_edges, "unintended physical adjacency"
    logical = Graph(
        tuple((set(sites) - interiors) | virtual), tuple(wire_edges | logical_core_edges)
    )
    _validate_chains(source, logical, chains, cells)
    owners = {atom: node for node, chain in chains.items() for atom in chain}
    conflicts = {
        edge(owners[c.prefix + "p1"], owners[c.prefix + "p4"]) for c in cells if c.kind == "CE9"
    }
    assert conflicts == set(source.edges)
    assert len(sites) == ledger["atoms"]
    result = Compilation(
        source,
        sites,
        physical,
        logical,
        chains,
        tuple(cells),
        sum(len(chain) // 2 for chain in chains.values()),
        sum(gadgets.offset(c.kind) for c in cells),
    )
    return result, ledger


@cache
def core_record(kind):
    core = gadgets.core(kind)
    return core, induced_graph(core).edges


def contract(layout, axis, start, conflicts, core_edges):
    """Remove the two-wide strip ``start <= x[axis] < start + 2`` if that stays valid.

    ``layout`` is ``(coordinates, chains, cells, edges)``; the contacts between
    different paths (``conflicts``) and the gadget-internal edges
    (``core_edges``) do not change under contraction. Returns the new layout,
    or None if the strip cannot be removed.
    """
    coordinates, chains, cells, edges = layout

    def projection(p):
        return p[0] if axis == 0 else p[1]

    def move(p):
        return tuple(
            x - (2 if i == axis and projection(p) >= start + 2 else 0) for i, x in enumerate(p)
        )

    removed = {a for a, p in coordinates.items() if start <= projection(p) < start + 2}
    if any(set(e) & removed for e in conflicts):
        return None
    moved_cells = []
    for cell in cells:
        core, _ = core_record(cell.kind)
        points = [coordinates[cell.prefix + a] for a in core]
        sides = {
            0 if projection(p) < start else 1 if projection(p) >= start + 2 else 2 for p in points
        }
        if len(sides) != 1 or 2 in sides:
            return None
        # All sites lie on one side of the cut, so the entire core translates
        # rigidly regardless of its rotation or reflection.
        shift = 2 if sides == {1} else 0
        moved_cells.append(
            replace(
                cell,
                center=tuple(x - (shift if i == axis else 0) for i, x in enumerate(cell.center)),
            )
        )
    new_chains = {v: tuple(a for a in chain if a not in removed) for v, chain in chains.items()}
    if any(not chain or len(chain) % 2 == 0 for chain in new_chains.values()):
        return None
    even = {a for chain in new_chains.values() for a in chain[::2]}
    if any(cell.prefix + p not in even for cell in moved_cells for p in gadgets.PINS):
        return None
    if any(a not in even or b not in even for a, b in conflicts):
        return None
    sites = {a: move(p) for a, p in coordinates.items() if a not in removed}
    if len(set(sites.values())) != len(sites):
        return None
    # Update adjacency locally. Each side keeps its internal distances, and
    # lattice neighbors differ by at most one per coordinate, so the only new
    # contacts join the row just before the cut to the shifted row after it.
    new_edges = {e for e in edges if not set(e) & removed}
    after = {sites[a]: a for a, p in coordinates.items() if projection(p) == start + 2}
    for a, p in coordinates.items():
        if projection(p) == start - 1:
            for dq, dr in RING:
                b = after.get((p[0] + dq, p[1] + dr))
                if b is not None:
                    new_edges.add(edge(a, b))
    # Chains also pass through the virtual core vertices, which have no site.
    wires = {
        edge(a, b)
        for chain in new_chains.values()
        for a, b in pairwise(chain)
        if a in sites and b in sites
    }
    if new_edges != wires | core_edges | conflicts:
        return None
    return sites, new_chains, tuple(moved_cells), new_edges


def verify_mapping(c):
    """Reconstruct induced adjacency and certify the odd-path composition.

    Every contact must join even positions in different odd paths. Its owners
    must be exactly a source edge. Packaged cores are replaced by their certified
    logical targets before this check; no source or physical MIS solve is used.
    """
    physical = induced_graph(c.coordinates)
    if physical != c.graph:
        raise ValueError("physical graph disagrees with coordinates")
    logical_nodes, logical_edges = set(physical.nodes), set(physical.edges)
    neighbors = {a: set() for a in physical.nodes}
    for a, b in physical.edges:
        neighbors[a].add(b)
        neighbors[b].add(a)
    used, pins = set(), set()
    for cell in c.cells:
        core, local_edges = core_record(cell.kind)
        nodes = {cell.prefix + a for a in core}
        boundary = {cell.prefix + p for p in gadgets.PINS}
        if not nodes <= logical_nodes or nodes & used:
            raise ValueError("cores must exist and be disjoint")
        expected = {edge(cell.prefix + a, cell.prefix + b) for a, b in local_edges}
        actual = {edge(a, b) for a in nodes for b in neighbors.get(a, ()) if b in nodes}
        if actual != expected:
            raise ValueError("core differs from the packaged gadget")
        if any(b not in nodes for a in nodes - boundary for b in neighbors.get(a, ())):
            raise ValueError("external edge touches a core interior")
        virtual = {cell.prefix + a for a in ("a", "b")}
        if virtual & logical_nodes:
            raise ValueError("virtual core vertices collide")
        logical_nodes.difference_update(nodes - boundary)
        logical_nodes.update(virtual)
        logical_edges.difference_update(actual)
        logical_edges.update(
            edge(cell.prefix + a, cell.prefix + b) for a, b in gadgets.target(cell.kind).edges
        )
        used.update(nodes)
        pins.update(boundary)
    if Graph(tuple(logical_nodes), tuple(logical_edges)) != c.logical_graph:
        raise ValueError("logical graph disagrees with core replacements")
    if set(c.chains) != set(c.source.nodes):
        raise ValueError("chains must represent the source vertices")
    owners, even, path_edges = {}, set(), set()
    for owner, chain in c.chains.items():
        if not chain or len(chain) % 2 != 1:
            raise ValueError("COPY paths must have odd positive length")
        for a in chain:
            if a in owners:
                raise ValueError("COPY paths must be disjoint")
            owners[a] = owner
        even.update(chain[::2])
        path_edges.update(edge(a, b) for a, b in pairwise(chain))
    if set(owners) != logical_nodes or not path_edges <= logical_edges:
        raise ValueError("COPY paths must partition the logical graph")
    if not pins <= even:
        raise ValueError("gadget pins must have even COPY indices")
    conflicts = logical_edges - path_edges
    if any(a not in even or b not in even or owners[a] == owners[b] for a, b in conflicts):
        raise ValueError("contacts must join even positions in different paths")
    if {edge(owners[a], owners[b]) for a, b in conflicts} != set(c.source.edges):
        raise ValueError("contacts disagree with source edges")
    if c.chain_baseline != sum(len(p) // 2 for p in c.chains.values()):
        raise ValueError("incorrect COPY offset")
    if c.gadget_offset != sum(gadgets.offset(cell.kind) for cell in c.cells):
        raise ValueError("incorrect gadget offset")
    return c.offset


def replace_terminal_ce(c):
    """Replace every CE with fewer than four external ports by direct contacts.

    Reuse a fixed subset of its sites; no atoms move and no routes are searched.
    Replace the two logical P3s by odd induced paths. All external endpoints
    stay fixed, and the only inter-chain conflict remains the same source edge.
    Each replacement removes 1, 3, 5 or 7 atoms; the offset follows the new
    odd-chain lengths plus the remaining certified-core offsets.
    """
    # Deleting atoms never creates a contact, so the physical graph after each
    # replacement is the old one without the deleted atoms. The result is
    # certified once, on return.
    sites = dict(c.coordinates)
    neighbors = {a: set() for a in sites}
    for a, b in c.graph.edges:
        neighbors[a].add(b)
        neighbors[b].add(a)
    logical_nodes, logical_edges = set(c.logical_graph.nodes), set(c.logical_graph.edges)
    logical_neighbors = {a: set() for a in logical_nodes}
    for a, b in logical_edges:
        logical_neighbors[a].add(b)
        logical_neighbors[b].add(a)
    chains = dict(c.chains)
    owners = {a: v for v, chain in chains.items() for a in chain}
    replaced = set()
    removed = 0
    for cell in c.cells:
        if cell.kind != "CE9":
            continue
        core = {cell.prefix + a for a in gadgets.core(cell.kind)}
        external = {a for a in core if neighbors[a] - core}
        boundary = tuple(p for p in gadgets.PINS if cell.prefix + p in external)
        if len(boundary) == 4:
            continue
        paths = [tuple(cell.prefix + a for a in path) for path in CE_CONTACT_PATHS[boundary]]
        channels = [
            tuple(cell.prefix + a for a in names)
            for names in (("p1", "a", "p3"), ("p2", "b", "p4"))
        ]
        # Both owners are read before either chain changes.
        channel_owners = [owners[channel[0]] for channel in channels]
        for channel, path, owner in zip(channels, paths, channel_owners, strict=True):
            chain = chains[owner]
            index = chain.index(channel[1]) - 1
            if chain[index] != channel[0]:
                path = path[::-1]
            chains[owner] = chain[:index] + path + chain[index + 3 :]
        kept = set(paths[0] + paths[1])
        for a in core - kept:
            del sites[a]
            for b in neighbors.pop(a):
                neighbors[b].discard(a)
        old_logical = set(channels[0] + channels[1])
        deleted = old_logical - kept
        for a in deleted:
            del owners[a]
        for path, owner in zip(paths, channel_owners, strict=True):
            for a in path:
                owners[a] = owner
        # Drop logical edges inside the old channels or at deleted vertices;
        # all of them touch the old channel vertices.
        for a in old_logical:
            for b in list(logical_neighbors.get(a, ())):
                if (a in old_logical and b in old_logical) or a in deleted or b in deleted:
                    logical_edges.discard(edge(a, b))
                    logical_neighbors[a].discard(b)
                    logical_neighbors[b].discard(a)
        for a in deleted:
            logical_neighbors.pop(a, None)
        for a in kept:
            logical_neighbors.setdefault(a, set())
        for a in kept:
            for b in neighbors[a]:
                if b in kept:
                    logical_edges.add(edge(a, b))
                    logical_neighbors[a].add(b)
                    logical_neighbors[b].add(a)
        logical_nodes -= old_logical
        logical_nodes |= kept
        replaced.add(cell.prefix)
        removed += 1
    cells = tuple(other for other in c.cells if other.prefix not in replaced)
    if not removed:
        return c, 0
    edges = {edge(a, b) for a, ns in neighbors.items() for b in ns}
    c = replace(
        c,
        coordinates=sites,
        graph=Graph(tuple(sites), tuple(edges)),
        logical_graph=Graph(tuple(logical_nodes), tuple(logical_edges)),
        chains=chains,
        cells=cells,
        chain_baseline=sum(len(ch) // 2 for ch in chains.values()),
        gadget_offset=sum(gadgets.offset(other.kind) for other in cells),
    )
    verify_mapping(c)
    return c, removed


def compress_strips(compilation):
    """Make one descending sweep per axis; contract only valid two-wide strips.

    The fixed sweeps have at most twice the original coordinate span trials.
    No solver or convergence loop is involved; the atom count never increases.
    Accepted strips are certified once, on return.
    """
    c = compilation
    path_edges = {edge(a, b) for chain in c.chains.values() for a, b in pairwise(chain)}
    conflicts = set(c.logical_graph.edges) - path_edges
    core_edges, interiors, virtual = set(), set(), set()
    for cell in c.cells:
        core, local_edges = core_record(cell.kind)
        core_edges.update(edge(cell.prefix + a, cell.prefix + b) for a, b in local_edges)
        interiors.update(cell.prefix + a for a in core if a not in gadgets.PINS)
        virtual.update((cell.prefix + "a", cell.prefix + "b"))
    layout = (dict(c.coordinates), dict(c.chains), tuple(c.cells), set(c.graph.edges))
    changed = False
    for axis in (0, 1):
        values = [p[axis] for p in layout[0].values()]
        if not values:
            continue
        for start in range(max(values) - 2, min(values), -1):
            candidate = contract(layout, axis, start, conflicts, core_edges)
            if candidate is not None:
                layout, changed = candidate, True
    if not changed:
        return compilation
    sites, chains, cells, edges = layout
    logical_edges = {edge(a, b) for chain in chains.values() for a, b in pairwise(chain)}
    logical_edges.update(conflicts)
    result = replace(
        c,
        coordinates=sites,
        graph=Graph(tuple(sites), tuple(edges)),
        logical_graph=Graph(tuple((set(sites) - interiors) | virtual), tuple(logical_edges)),
        chains=chains,
        cells=cells,
        chain_baseline=sum(len(p) // 2 for p in chains.values()),
    )
    verify_mapping(result)
    return result


def optimize(source):
    """Order, truncate, and compress the original crossing lattice.

    Following the vertex-reordering motivation of Nguyen et al., PRX Quantum
    4, 010316 (2023), Appendix A, each chain covers its first through last
    neighbor. Only intersecting live channels need X/CE cells. Single live
    channels use straight paths. Ordering minimizes the exact interval atom
    ledger with frontier initialization and one finite insertion sweep.
    A second layout reuses expired rows subject to north-to-east COPY paths:
    each new row is below every earlier neighbor. Both layouts use the same
    finite ordering and compression passes. Terminal CE cores then become
    certified direct contacts, followed by one more compression sweep to use
    the released space. Return the smaller physical graph.
    This is not optimal path decomposition or unrestricted track allocation.

    For n >= 2, N <= 43*n*(n-1)//2 - 10*m + 11*n - 24: retained
    nonedge tiles cost no more than X cells; the m initial CE cells are only
    reduced; turns, bridges, and tails cannot increase. Empty/singleton inputs
    cost 0/1.
    """
    candidates = []
    for reuse_tracks in (False, True):
        order = optimize_order(source, reuse_tracks=reuse_tracks)
        compilation, _ = compile_sparse(source, order, reuse_tracks=reuse_tracks)
        compilation = compress_strips(compilation)
        compilation, removed = replace_terminal_ce(compilation)
        if removed:
            compilation = compress_strips(compilation)
        candidates.append(compilation)
    result = min(candidates, key=lambda c: len(c.graph.nodes))
    verify_mapping(result)
    return replace(result, optimized=True)
