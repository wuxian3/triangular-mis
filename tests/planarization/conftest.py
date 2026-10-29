import pytest

from crossing_lattice.graph import Graph


def as_source(graph):
    return Graph(tuple(map(str, graph)), tuple((str(a), str(b)) for a, b in graph.edges))


@pytest.fixture
def source():
    return as_source
