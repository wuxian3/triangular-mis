"""Random source graphs shared by every benchmark.

Every family is a pure function of (family, n, seed), so an instance can be
regenerated from its row in a results file.

* ``cubic``, ``reg4``, ``reg5``, ``reg6``: uniform random regular graphs.
* ``gnp25``, ``gnp30``, ``gnp50``: Erdos-Renyi graphs with fixed edge probability.
* ``erD`` (for example ``er3``): Erdos-Renyi graphs G(n, D/(n-1)) with mean
  degree D, so the density stays fixed as n grows.
* ``planar3``: planar, maximum degree 3, connected, exactly n vertices. It is
  the inner dual of the Delaunay triangulation of uniform random points in the
  unit square, cut to the first n vertices of a breadth-first search from a
  random triangle. MIS remains NP-hard on planar graphs of maximum degree 3.
* ``triangulation``: Delaunay triangulation of n uniform random points
  (planar, all inner faces triangles).
* ``nearK`` (for example ``near8``): ``planar3`` plus K uniformly random
  nonedges. Random extra edges are long-range, so they force many crossings.
"""

import networkx as nx
import numpy as np
from scipy.spatial import Delaunay

from crossing_lattice.graph import Graph

REGULAR = dict(cubic=3, reg4=4, reg5=5, reg6=6)
DENSITY = dict(gnp25=0.25, gnp30=0.3, gnp50=0.5)
NAMED = {
    10: nx.petersen_graph,
    14: nx.heawood_graph,
    16: nx.moebius_kantor_graph,
    18: nx.pappus_graph,
    20: nx.desargues_graph,
    24: lambda: nx.LCF_graph(24, [12, 7, -7], 8),
    30: lambda: nx.LCF_graph(30, [-13, -9, 7, -7, 9, 13], 5),
}
STRUCTURED = dict(
    named=lambda n: NAMED[n](),
    hypercube=lambda n: nx.hypercube_graph(n.bit_length() - 1) if n & (n - 1) == 0 else None,
    torus=lambda n: (
        nx.grid_2d_graph(round(n**0.5), round(n**0.5), periodic=True)
        if round(n**0.5) ** 2 == n
        else None
    ),
    complete=nx.complete_graph,
    bipartite=lambda n: nx.complete_bipartite_graph(n // 2, n // 2) if n % 2 == 0 else None,
)
FAMILIES = (*REGULAR, *DENSITY, "erD", "planar3", "triangulation", "nearK", *STRUCTURED)


def _triangles(points):
    return [tuple(int(v) for v in s) for s in Delaunay(points).simplices]


def _planar3(n, rng):
    # About two triangles per point; add points until the dual is large enough.
    points = rng.random((n // 2 + 8, 2))
    while True:
        triangles = _triangles(points)
        if len(triangles) >= n:
            break
        points = np.vstack([points, rng.random((8, 2))])
    first = {}
    dual = nx.Graph()
    dual.add_nodes_from(range(len(triangles)))
    for t, (a, b, c) in enumerate(triangles):
        for e in ((a, b), (b, c), (a, c)):
            e = tuple(sorted(e))
            if e in first:
                dual.add_edge(first[e], t)
            else:
                first[e] = t
    root = int(rng.integers(len(triangles)))
    kept = list(nx.bfs_tree(dual, root))[:n]
    return nx.convert_node_labels_to_integers(dual.subgraph(kept).copy())


def instance(family, n, seed):
    rng = np.random.default_rng([seed, n])
    if family in REGULAR:
        return nx.random_regular_graph(REGULAR[family], n, seed=seed)
    if family in DENSITY:
        return nx.gnp_random_graph(n, DENSITY[family], seed=seed)
    if family.startswith("er") and family[2:].isdigit():
        return nx.gnp_random_graph(n, int(family[2:]) / (n - 1), seed=seed)
    if family == "planar3":
        return _planar3(n, rng)
    if family == "triangulation":
        graph = nx.Graph()
        graph.add_nodes_from(range(n))
        for a, b, c in _triangles(rng.random((n, 2))):
            graph.add_edges_from(((a, b), (b, c), (a, c)))
        return graph
    if family.startswith("near") and family[4:].isdigit():
        graph, extra = _planar3(n, rng), int(family[4:])
        rng = np.random.default_rng([seed, n, extra])
        while extra:
            a, b = (int(v) for v in rng.choice(n, 2, replace=False))
            if not graph.has_edge(a, b):
                graph.add_edge(a, b)
                extra -= 1
        return graph
    if family in STRUCTURED:
        if seed != 0:
            raise ValueError(f"{family} is deterministic; use seed 0")
        graph = STRUCTURED[family](n) if family != "named" or n in NAMED else None
        if graph is None:
            raise ValueError(f"no {family} graph on {n} vertices")
        return nx.convert_node_labels_to_integers(graph)
    raise ValueError(f"unknown family {family!r}; choose from {FAMILIES}")


def source(graph):
    """The networkx graph as a crossing_lattice source with string labels."""
    return Graph(tuple(map(str, graph)), tuple((str(a), str(b)) for a, b in graph.edges))
