"""Construct a certified lattice realization from an orthogonal plane guide."""

import subprocess
from itertools import pairwise, product
from pathlib import Path

from crossing_lattice import gadgets
from crossing_lattice.compiler import Cell
from crossing_lattice.graph import Graph
from crossing_lattice.lattice import RING

from . import topology as geometry
from .ports import construct as align_ports
from .verify.exact import edges_from_coordinates

AXES = ((1, 0), (0, 1), (-1, 0), (0, -1))


def crossing(kind):
    sites = {"c:" + a: p for a, p in gadgets.core(kind).items()}
    groups = {"u": ({"c:p1", "c:p3"}, {"c:a"}), "v": ({"c:p2", "c:p4"}, {"c:b"})}
    tips = {}
    for i, (pin, arm) in enumerate(gadgets.arms(kind).items()):
        owner = "u" if pin in ("p1", "p3") else "v"
        direction = arm[-1][0] // 6, arm[-1][1] // 6
        extended = list(arm) + [(k * direction[0], k * direction[1]) for k in (7, 8)]
        for j, point in enumerate(extended[1:], 1):
            name = f"arm{i}:{j}"
            sites[name] = point
            groups[owner][j % 2].add(name)
        tips[name] = owner, direction
    source = Graph(("u", "v"), (("u", "v"),) if kind == "CE9" else ())
    return source, sites, (Cell("c:", kind, (0, 1), (0, 0)),), groups, tips


def scaffold(source):
    embedding, owners, wires, cores = geometry.reduce_topology(source)
    nodes = sorted(embedding)
    index = {v: i for i, v in enumerate(nodes)}
    edges = sorted(wires)
    lines = [f"{len(nodes)} {len(edges)}"]
    lines += [f"{index[a]} {index[b]}" for a, b in edges]
    lines += [
        " ".join(
            map(str, [len(embedding[v]), *[index[u] for u in embedding.neighbors_cw_order(v)]])
        )
        for v in nodes
    ]
    output = subprocess.run(
        [str(Path(__file__).parent / "bin" / "ortho")],
        input="\n".join(lines),
        text=True,
        capture_output=True,
        check=True,
    ).stdout
    centers, routes = {}, {}
    for line in output.splitlines():
        fields = line.split()
        if fields[0] == "v":
            centers[nodes[int(fields[1])]] = tuple(map(int, fields[2:]))
        else:
            values = list(map(int, fields[3:]))
            routes[edges[int(fields[1])]] = list(zip(values[::2], values[1::2]))
    points = list(centers.values()) + [p for route in routes.values() for p in route]
    ranks = [{x: 3 * i for i, x in enumerate(sorted({p[k] for p in points}))} for k in (0, 1)]

    def rank(p):
        return tuple(ranks[k][p[k]] for k in (0, 1))

    centers = {v: rank(p) for v, p in centers.items()}
    routes = {e: [rank(p) for p in route] for e, route in routes.items()}
    outward = {}
    for (a, b), route in routes.items():
        for u, v, p, q in ((a, b, route[0], route[1]), (b, a, route[-1], route[-2])):
            delta = q[0] - p[0], q[1] - p[1]
            length = abs(delta[0]) + abs(delta[1])
            d = delta[0] // length, delta[1] // length
            assert d in AXES
            outward[u, v] = d
    sites, blocks, cells, arms, endpoints = {}, {}, [], {}, {}
    groups = {str(v): (set(), set()) for v in source}
    for v in nodes:
        origin = tuple(8 * x for x in centers[v])
        ns = list(embedding.neighbors_cw_order(v))
        desired = {outward[v, u] for u in ns}
        assert len(desired) == len(ns)
        if v in cores:
            _, local, _, parts, tips = crossing(cores[v][2])
            prefix = f"c{v}:"

            def rename(a):
                return prefix + a.removeprefix("c:")

            block = {rename(a): p for a, p in local.items() if a.startswith("c:")}
            center = f"center:{v}"
            blocks[center] = block
            sites[center] = origin
            sites.update({a: (origin[0] + p[0], origin[1] + p[1]) for a, p in block.items()})
            owner_map = {}
            for pin, (tip, (owner, d)) in zip(("p1", "p2", "p3", "p4"), tips.items(), strict=True):
                u = next(u for u in ns if outward[v, u] == d)
                actual = str(wires[geometry.key(v, u)])
                assert owner not in owner_map or owner_map[owner] == actual
                owner_map[owner] = actual
                endpoints[v, u] = prefix + pin
                radial = list(gadgets.arms(cores[v][2])[pin]) + [
                    (k * d[0], k * d[1]) for k in (7, 8)
                ]
                assert radial[-1] == local[tip]
                first = radial[1][0] - radial[0][0], radial[1][1] - radial[0][1]
                delta = radial[-1][0] - radial[0][0], radial[-1][1] - radial[0][1]
                length = max(abs(delta[0]), abs(delta[1]), abs(sum(delta)))
                # A collinear certified escape needs no parity-setting bends:
                # complete wire parity is imposed by the metric.
                if length > 0 and delta == (length * first[0], length * first[1]):
                    radial = [
                        (radial[0][0] + j * first[0], radial[0][1] + j * first[1])
                        for j in range(length + 1)
                    ]
                arms[v, u] = [(origin[0] + q, origin[1] + r) for q, r in radial]
            for owner, part in parts.items():
                for parity, atoms in enumerate(part):
                    groups[owner_map[owner]][parity].update(
                        rename(a) for a in atoms if a.startswith("c:")
                    )
            cells.append(Cell(prefix, cores[v][2], cores[v][:2], origin))
        else:
            root = f"a{v}"
            sites[root] = origin
            groups[str(owners[v])][0].add(root)
            if len(ns) == 1 or (len(ns) == 2 and all((-q, -r) in desired for q, r in desired)):
                local_paths = {d: [(i * d[0], i * d[1]) for i in range(9)] for d in desired}
            else:
                branches = {
                    (0, 1): [(0, i) for i in range(9)],
                    (-1, 0): [(-i, 0) for i in range(9)],
                    (1, 0): [(i, -i) for i in range(8)] + [(8, i) for i in range(-7, 1)],
                }
                candidates = []
                for swap, negate in product((False, True), repeat=2):

                    def transform(p):
                        q, r = p[::-1] if swap else p
                        return (-q, -r) if negate else (q, r)

                    available = {
                        transform(d): list(map(transform, path)) for d, path in branches.items()
                    }
                    if desired <= available.keys():
                        candidates.append(
                            (sum(len(available[d]) for d in desired), swap, negate, available)
                        )
                local_paths = min(candidates, key=lambda c: c[:3])[3]
            for u in ns:
                arms[v, u] = [(origin[0] + q, origin[1] + r) for q, r in local_paths[outward[v, u]]]
                endpoints[v, u] = root
    origins = {v: tuple(8 * x for x in centers[v]) for v in nodes}
    bases = {v: blocks[f"center:{v}"] if v in cores else {f"a{v}": (0, 0)} for v in nodes}
    local_arms = {
        e: [(q - origins[e[0]][0], r - origins[e[0]][1]) for q, r in path]
        for e, path in arms.items()
    }
    placed, chosen, connectors, _ = align_ports(
        origins,
        {e: [(8 * q, 8 * r) for q, r in path] for e, path in routes.items()},
        bases,
        local_arms,
        endpoints,
        wires,
    )
    for v in nodes:
        if v in cores:
            sites[f"center:{v}"] = placed[v]
        for atom, p in bases[v].items():
            sites[atom] = tuple(placed[v][k] + p[k] for k in (0, 1))
        for u in embedding[v]:
            arms[v, u] = [(q + placed[v][0], r + placed[v][1]) for q, r in chosen[v, u]]
    cells = [Cell(c.prefix, c.kind, c.pair, sites["center:" + c.prefix[1:-1]]) for c in cells]
    paths, directions = [], []
    for i, ((a, b), connector) in enumerate(sorted(connectors.items())):
        points = arms[a, b][:-1] + connector + list(reversed(arms[b, a]))[1:]
        ds = [(q[0] - p[0], q[1] - p[1]) for p, q in pairwise(points)]
        assert (len(points) - 1) % 2 == int(wires[a, b] is None)
        assert points[0] == sites[endpoints[a, b]] and points[-1] == sites[endpoints[b, a]]
        names = (
            [endpoints[a, b]] + [f"s{i}:{j}" for j in range(1, len(points) - 1)] + [endpoints[b, a]]
        )
        sites.update(zip(names, points))
        assert all(d in RING for d in ds)
        paths.append(names)
        directions.append(ds)
    return (sites, paths, directions), blocks, cells, groups, wires, owners


def check_geometry(drawing, blocks, groups):
    sites, paths, _ = drawing
    physical = {a: sites[a] for block in blocks.values() for a in block}
    physical.update(
        {a: sites[a] for active, _ in groups.values() for a in active if a.startswith("a")}
    )
    expected = {
        tuple(sorted(e))
        for block in blocks.values()
        for e in edges_from_coordinates({a: sites[a] for a in block})
    }
    for path in paths:
        physical.update({a: sites[a] for a in path})
        expected.update(tuple(sorted(e)) for e in pairwise(path))
    assert len(set(physical.values())) == len(physical)
    assert set(edges_from_coordinates(physical)) == expected
    return len(physical)
