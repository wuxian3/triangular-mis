"""Deterministic unit-weight crossing grid with an explicit logical witness graph.

See docs/crossing-grid-design.md for the odd-path and local-replacement proof.
This module never solves the source graph or the complete physical graph.
"""

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from itertools import pairwise
from types import MappingProxyType

from . import gadgets
from .graph import Graph
from .lattice import RING, Coord, induced_graph, layout_to_dict, translate

ALGORITHM = gadgets.profile_algorithm(gadgets.DEFAULT_PROFILE)


def _edge(left: str, right: str) -> tuple[str, str]:
    return tuple(sorted((left, right)))


def _json(payload: object) -> str:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)


@dataclass(frozen=True)
class Cell:
    prefix: str
    kind: str
    pair: tuple[int, int]
    center: Coord


@dataclass(frozen=True)
class Compilation:
    source: Graph
    coordinates: Mapping[str, Coord]
    graph: Graph
    logical_graph: Graph
    chains: Mapping[str, tuple[str, ...]]
    cells: tuple[Cell, ...]
    chain_baseline: int
    gadget_offset: int
    profile: str = gadgets.DEFAULT_PROFILE
    optimized: bool = False

    @property
    def offset(self) -> int:
        return self.chain_baseline + self.gadget_offset

    def to_dict(self) -> dict:
        """Versioned, reproducible mapping record; loading verifies every field."""
        return {
            "schema_version": 1,
            "kind": "triangular-mis-crossing-grid",
            "algorithm": (
                "crossing-grid-optimized"
                if self.optimized
                else gadgets.profile_algorithm(self.profile)
            ),
            "source": self.source.to_dict(),
            "cell_data_sha256": gadgets.data_hash(profile=self.profile),
            "layout_sha256": hashlib.sha256(
                _json(layout_to_dict(self.coordinates)).encode("utf-8")
            ).hexdigest(),
            "physical_atoms": len(self.graph.nodes),
            "physical_edges": len(self.graph.edges),
            "offset": self.offset,
            "chain_baseline": self.chain_baseline,
            "gadget_offset": self.gadget_offset,
            "cells": [
                {
                    "prefix": cell.prefix,
                    "kind": cell.kind,
                    "pair": list(cell.pair),
                    "center": list(cell.center),
                }
                for cell in self.cells
            ],
            "chains": {node: list(path) for node, path in self.chains.items()},
        }


def compilation_from_dict(payload: object) -> Compilation:
    """Recompile a saved source and reject stale, altered or unknown mapping data."""
    if not isinstance(payload, dict):
        raise ValueError("mapping must be a JSON object")
    if (
        type(payload.get("schema_version")) is not int
        or payload["schema_version"] != 1
        or payload.get("kind") != "triangular-mis-crossing-grid"
    ):
        raise ValueError("mapping schema, algorithm or cell data is unsupported")
    try:
        optimized = payload.get("algorithm") == "crossing-grid-optimized"
        profile = (
            gadgets.DEFAULT_PROFILE
            if optimized
            else gadgets.algorithm_profile(payload.get("algorithm"))
        )
        if payload.get("cell_data_sha256") != gadgets.data_hash(profile=profile):
            raise ValueError("mapping cell data is unsupported")
        source = Graph.from_dict(payload.get("source"))
        if optimized:
            from .optimization import optimize

            result = optimize(source)
        else:
            result = compile_graph(source, profile=profile)
        if _json(payload) != _json(result.to_dict()):
            raise ValueError("mapping fields do not match the deterministic compilation")
    except (ValueError, TypeError) as error:
        raise ValueError(f"invalid mapping: {error}") from error
    return result


def compile_graph(source: Graph, *, profile: str = gadgets.DEFAULT_PROFILE) -> Compilation:
    """Compile a unit graph into the compact (14-step) or baseline (66-step) grid.

    Size is quadratic in the number of source vertices. The full offset includes
    the actual logical copy paths as well as core replacement constants.
    """
    if not isinstance(source, Graph):
        raise ValueError("source must be a validated Graph")
    pitch = gadgets.pitch(profile)
    sites: dict[str, Coord] = {}
    expected: set[tuple[str, str]] = set()
    cells: list[Cell] = []
    physical_core_edges: set[tuple[str, str]] = set()
    physical_interiors: set[str] = set()
    logical_interiors: set[str] = set()
    logical_core_edges: set[tuple[str, str]] = set()
    vertical: dict[tuple[int, int], tuple[str, ...]] = {}
    horizontal: dict[tuple[int, int], tuple[str, ...]] = {}
    n = len(source.nodes)
    source_edges = set(source.edges)

    def add_site(atom: str, point: Coord) -> None:
        if atom in sites:
            raise ValueError(f"duplicate generated atom ID: {atom}")
        sites[atom] = point

    def path_edges(path: tuple[str, ...]) -> None:
        expected.update(_edge(a, b) for a, b in pairwise(path))

    for i in range(n):
        for j in range(i + 1, n):
            kind = "CE9" if (source.nodes[i], source.nodes[j]) in source_edges else "X25"
            prefix = f"c:{i}:{j}:"
            center = (pitch * j, -pitch * i)
            cells.append(Cell(prefix, kind, (i, j), center))
            core = gadgets.core(kind, profile=profile)
            for atom, point in core.items():
                add_site(prefix + atom, translate(point, center))
            core_edges = {_edge(prefix + a, prefix + b) for a, b in induced_graph(core).edges}
            expected.update(core_edges)
            physical_core_edges.update(core_edges)
            physical_interiors.update(prefix + a for a in core if a not in gadgets.PINS)
            logical_interiors.update((prefix + "a", prefix + "b"))
            logical_core_edges.update(
                _edge(prefix + a, prefix + b) for a, b in gadgets.target(kind).edges
            )
            arms = {}
            for pin, points in gadgets.arms(kind, profile=profile).items():
                if points[0] != core[pin] or len(points) % 2 != 1:
                    raise ValueError("cell arms must start at their pin and have even edge length")
                names = [prefix + pin]
                for step, point in enumerate(points[1:], 1):
                    atom = f"{prefix}{pin}:w{step}"
                    add_site(atom, translate(point, center))
                    names.append(atom)
                arms[pin] = tuple(names)
                path_edges(arms[pin])
            vertical[i, j] = tuple(reversed(arms["p1"])) + (prefix + "a",) + arms["p3"]
            horizontal[i, j] = tuple(reversed(arms["p2"])) + (prefix + "b",) + arms["p4"]

    chains = {}
    for i, node in enumerate(source.nodes):
        segments = [vertical[k, i] for k in range(i)]
        if 0 < i < n - 1:
            center = (pitch * i, -pitch * i)
            turn = []
            for step, point in enumerate(gadgets.turn_path(profile=profile)):
                atom = f"t:{i}:{step}"
                add_site(atom, translate(point, center))
                turn.append(atom)
            turn = tuple(turn)
            if len(turn) % 2 != 1:
                raise ValueError("turn must have an even number of edges")
            path_edges(turn)
            segments.append(turn)
        segments.extend(horizontal[i, k] for k in range(i + 1, n))
        if not segments:
            atom = f"s:{i}"
            add_site(atom, (0, 0))
            segments = [(atom,)]
        chain = list(segments[0])
        for step, segment in enumerate(segments[1:]):
            left, right = sites[chain[-1]], sites[segment[0]]
            delta = (right[0] - left[0], right[1] - left[1])
            if delta not in {(2 * q, 2 * r) for q, r in RING}:
                raise ValueError("neighboring segments must admit exactly one straight bridge atom")
            atom = f"w:{i}:{step}"
            add_site(atom, (left[0] + delta[0] // 2, left[1] + delta[1] // 2))
            path_edges((chain[-1], atom, segment[0]))
            chain.append(atom)
            chain.extend(segment)
        chains[node] = tuple(chain)

    physical = induced_graph(sites)
    if set(physical.edges) != expected:
        extra = set(physical.edges) - expected
        missing = expected - set(physical.edges)
        raise ValueError(
            f"generated layout has unintended adjacency: {len(extra)} extra, {len(missing)} missing"
        )
    logical_nodes = (set(sites) - physical_interiors) | logical_interiors
    logical_edges = (expected - physical_core_edges) | logical_core_edges
    logical = Graph(tuple(logical_nodes), tuple(logical_edges))
    _validate_chains(source, logical, chains, cells)
    return Compilation(
        source=source,
        coordinates=MappingProxyType(dict(sorted(sites.items()))),
        graph=physical,
        logical_graph=logical,
        chains=MappingProxyType(chains),
        cells=tuple(cells),
        chain_baseline=sum(len(chain) // 2 for chain in chains.values()),
        gadget_offset=sum(gadgets.offset(cell.kind) for cell in cells),
        profile=profile,
    )


def _validate_chains(source, logical, chains, cells) -> None:
    flattened = [atom for chain in chains.values() for atom in chain]
    if len(flattened) != len(set(flattened)) or set(flattened) != set(logical.nodes):
        raise ValueError("logical chains must partition all logical vertices")
    if set(chains) != set(source.nodes) or any(len(path) % 2 != 1 for path in chains.values()):
        raise ValueError("every source vertex needs an odd-vertex logical chain")
    expected = {_edge(a, b) for path in chains.values() for a, b in pairwise(path)}
    even = {atom for path in chains.values() for atom in path[::2]}
    for cell in cells:
        for pin in gadgets.PINS:
            if cell.prefix + pin not in even:
                raise ValueError("every core pin must occupy an even logical chain position")
        if cell.kind == "CE9":
            expected.add(_edge(cell.prefix + "p1", cell.prefix + "p4"))
    if expected != set(logical.edges):
        raise ValueError("logical graph is not the certified paths plus source conflicts")
