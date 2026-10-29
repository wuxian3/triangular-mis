"""Validated finite simple graphs with implicit unit weights.

Adapted from QudeAnalog's M5 input normalizers; see UPSTREAM.md.
Changed: strict unit weights, canonical order, empty graphs, no selector dependency.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass


def _node_id(value: object) -> str:
    if isinstance(value, str) and value:
        return value
    if type(value) is int:
        return str(value)
    raise ValueError("node IDs must be nonempty strings or integers")


def require_unit_weight(value: object) -> None:
    """Reject booleans, nonnumeric values, and every weight other than one."""
    if type(value) not in (int, float) or value != 1:
        raise ValueError("only unit weights (numeric 1) are supported")


@dataclass(frozen=True)
class Graph:
    nodes: tuple[str, ...]
    edges: tuple[tuple[str, str], ...]

    def __post_init__(self) -> None:
        if not isinstance(self.nodes, (tuple, list)):
            raise ValueError("nodes must be a sequence")
        nodes = tuple(sorted(_node_id(node) for node in self.nodes))
        if len(set(nodes)) != len(nodes):
            raise ValueError("duplicate node IDs after normalization")
        if not isinstance(self.edges, (tuple, list)):
            raise ValueError("edges must be a sequence")
        known = set(nodes)
        edges: set[tuple[str, str]] = set()
        for edge in self.edges:
            if not isinstance(edge, (tuple, list)) or len(edge) != 2:
                raise ValueError("each edge must have two endpoints")
            left, right = sorted(_node_id(node) for node in edge)
            if left == right:
                raise ValueError("self-loop edges are not allowed")
            if left not in known or right not in known:
                raise ValueError("edge has an unknown endpoint")
            if (left, right) in edges:
                raise ValueError("duplicate undirected edge")
            edges.add((left, right))
        object.__setattr__(self, "nodes", nodes)
        object.__setattr__(self, "edges", tuple(sorted(edges)))

    @classmethod
    def from_dict(cls, payload: object) -> "Graph":
        if not isinstance(payload, dict):
            raise ValueError("graph input must be a JSON object")
        allowed = {"problem_kind", "schema_version", "graph", "weights"}
        if set(payload) - allowed:
            raise ValueError("unknown graph input fields")
        if payload.get("problem_kind") != "mis":
            raise ValueError("problem_kind must be 'mis'")
        version = payload.get("schema_version", 1)
        if type(version) is not int or version != 1:
            raise ValueError("schema_version must be 1")
        raw = payload.get("graph")
        if not isinstance(raw, dict) or set(raw) - {"nodes", "edges", "weights"}:
            raise ValueError("graph must contain only nodes, edges and optional weights")
        if not isinstance(raw.get("nodes"), list) or not isinstance(raw.get("edges"), list):
            raise ValueError("graph.nodes and graph.edges must be arrays")
        graph = cls(raw["nodes"], raw["edges"])
        for record in (payload, raw):
            if "weights" not in record:
                continue
            weights = record["weights"]
            if not isinstance(weights, dict):
                raise ValueError("weights must be an object of unit weights")
            for node, weight in weights.items():
                if _node_id(node) not in graph.nodes:
                    raise ValueError("weight refers to an unknown node")
                require_unit_weight(weight)
        return graph

    def to_dict(self) -> dict:
        return {
            "schema_version": 1,
            "problem_kind": "mis",
            "graph": {"nodes": list(self.nodes), "edges": [list(e) for e in self.edges]},
        }

    def is_independent(self, selected: Iterable[str]) -> bool:
        values = tuple(selected)
        chosen = set(values)
        return (
            len(chosen) == len(values)
            and chosen <= set(self.nodes)
            and all(not (left in chosen and right in chosen) for left, right in self.edges)
        )

    def validate_boundary(self, fixed: Mapping[str, int]) -> None:
        if not isinstance(fixed, Mapping):
            raise ValueError("fixed boundary must be a mapping")
        for node, value in fixed.items():
            if node not in self.nodes:
                raise ValueError("fixed boundary has an unknown node")
            if type(value) is not int or value not in (0, 1):
                raise ValueError("boundary values must be integer 0 or 1")
