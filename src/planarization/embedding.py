"""Wheel-constrained planarity and OGDF variable-embedding insertion."""

import subprocess
from itertools import pairwise
from pathlib import Path

import networkx as nx


def expand(graph, orders):
    """Replace constrained centers by wheels used only in embedding queries."""
    expanded = graph.copy()
    ports, targets = {}, {}
    for vertex, neighbors in sorted(orders.items()):
        assert len(neighbors) == 4 and set(neighbors) == set(graph[vertex])
        ring = []
        for neighbor in neighbors:
            port = ("port", vertex, neighbor)
            ports[vertex, neighbor] = port
            targets[vertex, port] = neighbor
            ring.append(port)
            expanded.add_edge(vertex, port)
        expanded.add_edges_from(pairwise(ring + ring[:1]))
    for a, b in graph.edges:
        left, right = ports.get((a, b), a), ports.get((b, a), b)
        if a in orders or b in orders:
            expanded.remove_edge(a, b)
        expanded.add_edge(left, right)
        if a not in orders:
            targets[a, right] = b
        if b not in orders:
            targets[b, left] = a
    return expanded, ports, targets


def collapse(graph, orders, embedding, targets):
    """Recover the source rotation system and its required channel orders."""
    rotation = {
        v: [targets[v, neighbor] for neighbor in embedding.neighbors_cw_order(v)] for v in graph
    }
    result = nx.PlanarEmbedding()
    result.set_data(rotation)
    result.check_structure()
    for vertex, wanted in orders.items():
        actual = rotation[vertex]
        start = actual.index(wanted[0])
        actual = actual[start:] + actual[:start]
        assert actual == wanted or actual == wanted[:1] + wanted[:0:-1]
    return result


def embed(graph, orders):
    expanded, _, targets = expand(graph, orders)
    planar, embedding = nx.check_planarity(expanded)
    return collapse(graph, orders, embedding, targets) if planar else None


def insertion_embedding(rotation, wires, cores, source, target):
    """Choose an embedding by minimum-crossing fixed-terminal edge insertion.

    Wheel edges, conflict edges and source COPY edges cannot be crossed.
    The inserted edge is removed after choosing the embedding; face routing
    then attaches to the COPY terminal regions in that embedding.
    """
    graph = nx.Graph()
    graph.add_nodes_from(rotation)
    graph.add_edges_from(wires)
    component = nx.node_connected_component(graph, source)
    graph = graph.subgraph(component).copy()
    orders = {x: rotation[x] for x in cores if x in component}
    expanded, ports, targets = expand(graph, orders)
    allowed = {
        frozenset((ports.get((a, b), a), ports.get((b, a), b)))
        for (a, b), owner in wires.items()
        if a in component and owner is not None and owner != source
    }
    nodes = list(expanded)
    indices = {v: i for i, v in enumerate(nodes)}
    lines = [f"{len(nodes)} {len(expanded.edges)} {indices[source]} {indices[target]}"]
    lines += [
        f"{indices[a]} {indices[b]} {int(frozenset((a, b)) not in allowed)}"
        for a, b in expanded.edges
    ]
    process = subprocess.run(
        [str(Path(__file__).parent / "bin" / "insert")],
        input="\n".join(lines),
        capture_output=True,
        text=True,
        check=True,
    )
    rows = process.stdout.splitlines()
    data = {}
    for row in rows[1:]:
        i, *neighbors = map(int, row.split())
        data[nodes[i]] = [nodes[j] for j in neighbors]
    embedding = nx.PlanarEmbedding()
    embedding.set_data(data)
    embedding.check_structure()
    result = collapse(graph, orders, embedding, targets)
    complete = nx.PlanarEmbedding()
    complete.set_data(rotation | result.get_data())
    complete.check_structure()
    return complete
