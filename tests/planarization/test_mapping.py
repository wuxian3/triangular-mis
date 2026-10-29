import time

import networkx as nx
import pytest

from crossing_lattice.graph import Graph
from planarization import map_graph
from planarization.verify import edges_from_coordinates, maximum_independent_set


@pytest.mark.parametrize(
    "name,graph,kind",
    [
        ("path", nx.path_graph(6), None),
        ("cross_with_edge", nx.complete_bipartite_graph(3, 3), "CE9"),
        ("cross", nx.petersen_graph(), "X25"),
        ("components", nx.disjoint_union(nx.path_graph(2), nx.empty_graph(1)), None),
    ],
)
def test_certified_offset_matches_exact_mis(source, name, graph, kind):
    graph = source(graph)
    coordinates, _, _, certificate = map_graph(graph, deadline=time.monotonic() + 60)
    assert certificate["status"] == "certified"
    if kind is not None:
        assert certificate["cores"][kind] > 0
    alpha = len(maximum_independent_set(graph.nodes, graph.edges))
    actual = len(maximum_independent_set(coordinates, edges_from_coordinates(coordinates)))
    assert actual == alpha + certificate["offset"], name


def test_every_checkpoint_covers_all_components():
    graph = Graph(("0", "1", "2", "3"), (("0", "1"), ("2", "3")))
    checkpoints = []
    map_graph(graph, deadline=time.monotonic() - 1, on_result=checkpoints.append)
    assert checkpoints
    for coordinates, _, groups, certificate in checkpoints:
        assert set(groups) == set(graph.nodes)
        mis = maximum_independent_set(coordinates, edges_from_coordinates(coordinates))
        assert len(mis) == 2 + certificate["offset"]
