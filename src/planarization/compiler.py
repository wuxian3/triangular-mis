"""Construct, compact, and certify a triangular-lattice MIS mapping."""

import time
from collections import Counter
from itertools import pairwise

import networkx as nx

from crossing_lattice.compiler import Cell, compile_graph
from crossing_lattice.graph import Graph

from . import compaction, linear_compaction
from . import topology as geometry
from .scaffold import check_geometry, scaffold
from .verify import verify_embedding


def realize(result, blocks, cells, groups, wires, owners):
    sites, paths, directions = result
    groups = {u: (set(a), set(b)) for u, (a, b) in groups.items()}
    physical = {a: sites[a] for block in blocks.values() for a in block}
    physical.update(
        {a: sites[a] for parts in groups.values() for a in parts[0] if a.startswith("a")}
    )
    for i, (path, ds, ((a, b), owner)) in enumerate(
        zip(paths, directions, sorted(wires.items()), strict=True)
    ):
        points = [sites[path[0]]]
        for (u, v), (dq, dr) in zip(pairwise(path), ds, strict=True):
            q, r = sites[u]
            length = max(abs(sites[v][0] - q), abs(sites[v][1] - r), abs(sum(sites[v]) - q - r))
            assert sites[v] == (q + length * dq, r + length * dr)
            points.extend((q + j * dq, r + j * dr) for j in range(1, length + 1))
        assert (len(points) - 1) % 2 == int(owner is None)
        owner = str(owners[a] if owner is None else owner)
        for j, p in enumerate(points[1:-1], 1):
            name = f"w{i}:{j}"
            physical[name] = p
            groups[owner][j % 2].add(name)
    cells = tuple(Cell(c.prefix, c.kind, c.pair, sites["center:" + c.prefix[1:-1]]) for c in cells)
    return physical, cells, groups


def candidates(component, deadline, method="linear"):
    """Yield the constructive map before compacting that same drawing.

    ``method='linear'`` (the default) compacts by linear programs in
    polynomial time; ``'milp'`` runs the integer program until ``deadline``.
    """
    seed = scaffold(component)
    drawing, blocks, cells, groups, wires, owners = seed
    check_geometry(drawing, blocks, groups)
    yield "initial", seed, {}
    if method == "linear":
        for drawing, length in linear_compaction.improve(drawing, wires, blocks):
            yield "scaffold", (drawing, blocks, cells, groups, wires, owners), dict(length=length)
        return
    for drawing, stats in compaction.improve(drawing, wires, blocks, {}, deadline=deadline):
        yield "scaffold", (drawing, blocks, cells, groups, wires, owners), stats


TOPOLOGIES = 2


def fewest_crossings(component, keep=TOPOLOGIES, search=False):
    """Relabelings of the component with the topology stage's results.

    By default only the identity order is used, so the topology stage runs
    once. With ``search=True`` (an optional optimization, n + 1 times the
    cost) the identity order and every breadth-first order are tried; among
    the fewest cores the ``keep`` distinct topologies with fewest vertices are
    returned, the identity order first on ties. No order can use fewer than
    zero cores, so the search stops once ``keep`` core-free topologies are found.
    """
    nodes = sorted(component)
    orders = [("identity", nodes)]
    if search:
        orders += [(root, list(nx.bfs_tree(component, root))) for root in nodes]
    scored, seen = [], set()
    for rank, (label, order) in enumerate(orders):
        if sum(key[0] == 0 for key, _, _ in scored) >= keep:
            break
        perm = {v: i for i, v in enumerate(order)}
        relabeled = nx.Graph()
        relabeled.add_nodes_from(range(len(nodes)))
        relabeled.add_edges_from(
            sorted((min(perm[a], perm[b]), max(perm[a], perm[b])) for a, b in component.edges)
        )
        rotation, _, _, cores = geometry.reduce_topology(relabeled)
        signature = tuple(sorted((v, tuple(ns)) for v, ns in rotation.get_data().items()))
        if signature in seen:
            continue
        seen.add(signature)
        scored.append(((len(cores), len(rotation), rank), relabeled, perm))
    scored.sort(key=lambda item: item[0])
    fewest = scored[0][0][0]
    return [(relabeled, perm) for key, relabeled, perm in scored if key[0] == fewest][:keep]


def crossing_grid(original, optimized=False):
    """The crossing-lattice mapping: the crossing lattice of Nguyen, Liu et al.

    Both variants exist for every graph and have at most 43*X + 33*E + 11*n - 24
    atoms (X nonadjacent pairs, E edges), so they bound every map returned here.
    The optimized variant reorders and truncates the grid (crossing_lattice.optimization).
    """
    if optimized:
        from crossing_lattice.optimization import optimize

        c = optimize(original)
    else:
        c = compile_graph(original)
    groups = {v: (set(chain[::2]), set(chain[1::2])) for v, chain in c.chains.items()}
    cells = tuple(
        Cell(x.prefix, x.kind, tuple(int(original.nodes[k]) for k in x.pair), x.center)
        for x in c.cells
    )
    return dict(c.coordinates), cells, groups


def map_component(component, original, deadline, optimized_grid=True, method="linear"):
    """Smallest certified map of a connected component with at least two vertices.

    The full crossing lattice is certified first, so a map exists at any
    deadline; the optimized grid follows. The result is never larger than
    either grid.
    """
    best, report = None, {}
    for label, optimized in (("grid", False), ("grid-optimized", True))[: 1 + optimized_grid]:
        physical, cells, groups = crossing_grid(original, optimized)
        verify_embedding(original, physical, cells, groups)
        report[label] = dict(status="certified", atoms=len(physical))
        if best is None or len(physical) < len(best[0]):
            best = (physical, cells, groups, label)
        yield best, dict(report)
    for t, (relabeled, perm) in enumerate(fewest_crossings(component)):
        if time.monotonic() >= deadline:
            break
        inverse = {str(i): str(v) for v, i in perm.items()}
        for name, result, stats in candidates(relabeled, deadline, method):
            label = f"{name}@{t}"
            drawing, blocks, cells, groups, wires, owners = result
            physical, cells, groups = realize(drawing, blocks, cells, groups, wires, owners)
            groups = {inverse[owner]: parts for owner, parts in groups.items()}
            cells = tuple(
                Cell(c.prefix, c.kind, tuple(int(inverse[str(x)]) for x in c.pair), c.center)
                for c in cells
            )
            verify_embedding(original, physical, cells, groups)
            report[label] = dict(status="certified", atoms=len(physical), **stats)
            if len(physical) < len(best[0]):
                best = (physical, cells, groups, label)
            yield best, dict(report)


def map_graph(
    source: Graph, *, deadline=None, on_result=None, optimized_grid=True, method="linear"
):
    """Map a validated unit-weight source; certify the assembled coordinates.

    ``method`` selects the compaction of the planarization mapping (see
    ``candidates``).
    """
    if deadline is None:
        deadline = time.monotonic() + 900
    index = {a: i for i, a in enumerate(source.nodes)}
    graph = nx.Graph()
    graph.add_nodes_from(range(len(source.nodes)))
    graph.add_edges_from((index[a], index[b]) for a, b in source.edges)
    selected, pending = {}, {}
    for component_index, vertices in enumerate(sorted(nx.connected_components(graph), key=min)):
        component = graph.subgraph(sorted(vertices)).copy()
        if len(vertices) == 1:
            owner = next(iter(vertices))
            local, local_cells, local_groups = {"atom": (0, 0)}, (), {str(owner): ({"atom"}, set())}
            report = {"isolated": dict(status="certified", atoms=1)}
            selected[component_index] = ((local, local_cells, local_groups, "isolated"), report)
        else:
            original = Graph(
                tuple(map(str, component)), tuple((str(a), str(b)) for a, b in component.edges)
            )
            pending[component_index] = map_component(
                component, original, deadline, optimized_grid, method
            )
            selected[component_index] = next(pending[component_index])

    def assemble():
        coordinates, cells, groups, chosen, reports = {}, [], {}, {}, {}
        cursor = 0
        for component_index, ((local, local_cells, local_groups, name), report) in selected.items():
            chosen[component_index], reports[component_index] = name, report
            prefix = f"component{component_index}:"
            dq = cursor - min(q for q, r in local.values())
            dr = -min(r for q, r in local.values())
            coordinates.update({prefix + a: (q + dq, r + dr) for a, (q, r) in local.items()})
            cells.extend(
                Cell(prefix + c.prefix, c.kind, c.pair, (c.center[0] + dq, c.center[1] + dr))
                for c in local_cells
            )
            groups.update(
                {
                    source.nodes[int(owner)]: (
                        {prefix + a for a in active},
                        {prefix + a for a in inactive},
                    )
                    for owner, (active, inactive) in local_groups.items()
                }
            )
            cursor = max(q for q, r in local.values()) + dq + 2
        assert len(set(coordinates.values())) == len(coordinates), (
            "component atom coordinates collide"
        )
        _, _, baseline, offset = verify_embedding(source, coordinates, cells, groups)
        certificate = dict(
            status="certified",
            atoms=len(coordinates),
            offset=baseline + offset,
            cores=dict(Counter(c.kind for c in cells)),
            shapes=chosen,
            component_reports=reports,
        )
        result = coordinates, tuple(cells), groups, certificate
        if on_result is not None:
            on_result(result)
        return result

    result = assemble()
    for component_index, updates in pending.items():
        for update in updates:
            selected[component_index] = update
            result = assemble()
    return result
