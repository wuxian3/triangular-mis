"""Parity-compatible port states and aligned lattice channels."""

from itertools import pairwise, product

import networkx as nx

from crossing_lattice.lattice import RING, rotate

from .verify.exact import edges_from_coordinates


def geometry(base, paths):
    sites = dict(base)
    expected = set(edges_from_coordinates(base))
    ports = {}
    for pin, path in paths.items():
        previous = pin if pin in base else "root"
        for i, p in enumerate(path[1:], 1):
            atom = f"{pin}:{i}"
            sites[atom] = p
            expected.add(tuple(sorted((previous, atom))))
            previous = atom
        ports[previous] = (path[-1][0] - path[-2][0], path[-1][1] - path[-2][1])
    valid = (
        len(set(sites.values())) == len(sites) and set(edges_from_coordinates(sites)) == expected
    )
    return valid, sites, ports


def states(base, pin, path):
    directions, lengths = [], []
    for a, b in pairwise(path):
        d = b[0] - a[0], b[1] - a[1]
        if directions and directions[-1] == d:
            lengths[-1] += 1
        else:
            directions.append(d)
            lengths.append(1)
    expected = {
        (
            (path[0][0] + sum(b * d[0] for b, d in zip(bits, directions))) % 2,
            (path[0][1] + sum(b * d[1] for b, d in zip(bits, directions))) % 2,
            sum(bits) % 2,
        )
        for bits in product((0, 1), repeat=len(lengths))
    }
    choices = {}
    for changes in product(range(-2, 3), repeat=len(lengths)):
        ls = [n + c for n, c in zip(lengths, changes)]
        if min(ls) < 1:
            continue
        candidate = [path[0]]
        for d, n in zip(directions, ls):
            p = candidate[-1]
            candidate.extend((p[0] + j * d[0], p[1] + j * d[1]) for j in range(1, n + 1))
        displacement = tuple(candidate[-1][k] - path[-1][k] for k in (0, 1))
        if max(map(abs, displacement)) > 1 or max(max(abs(q), abs(r)) for q, r in candidate) > 9:
            continue
        if not geometry(base, {pin: candidate})[0]:
            continue
        state = candidate[-1][0] % 2, candidate[-1][1] % 2, sum(ls) % 2
        score = (max(map(abs, displacement)), sum(map(abs, changes)), sum(ls), tuple(ls))
        if state not in choices or score < choices[state][0]:
            choices[state] = score, candidate
    assert set(choices) == expected, (pin, expected - set(choices))
    return {state: value[1] for state, value in sorted(choices.items())}


def construct(centers, routes, bases, arms, pins, wires):
    vertices = sorted(centers)
    center_index = {v: 2 * i for i, v in enumerate(vertices)}
    arm_index = {e: 2 * len(vertices) + 3 * i for i, e in enumerate(sorted(arms))}
    catalog = {e: states(bases[e[0]], pins[e], arms[e]) for e in sorted(arms)}
    guides, directions, corners = {}, {}, {}
    for edge, points in sorted(routes.items()):
        guide, ds = [points[0]], []
        for p, q in pairwise(points):
            delta = q[0] - p[0], q[1] - p[1]
            n = abs(delta[0]) + abs(delta[1])
            assert n and (not delta[0] or not delta[1])
            d = delta[0] // n, delta[1] // n
            if ds and ds[-1] == d:
                guide[-1] = q
            else:
                guide.append(q)
                ds.append(d)
        guides[edge], directions[edge] = guide, ds
        corners[edge] = [
            i for i, (d, e) in enumerate(pairwise(ds), 1) if (d[0] + e[0], d[1] + e[1]) in RING
        ]
    basis = {}

    def add(columns, rhs):
        row = 0
        for j in columns:
            row ^= 1 << j
        while row:
            pivot = row.bit_length() - 1
            if pivot not in basis:
                basis[pivot] = row, rhs
                return True
            previous, value = basis[pivot]
            row ^= previous
            rhs ^= value
        return rhs == 0

    for edge, choices in catalog.items():
        for form in product((0, 1), repeat=3):
            values = {sum(a * b for a, b in zip(form, state)) % 2 for state in choices}
            if any(form) and len(values) == 1:
                assert add([arm_index[edge] + k for k, b in enumerate(form) if b], values.pop())
    straight = [nx.Graph(), nx.Graph()]
    for graph in straight:
        graph.add_nodes_from(vertices)
    for (a, b), ds in directions.items():
        if len(ds) == 1:
            axis = int(ds[0][0] != 0)
            straight[axis].add_edge(a, b)
            assert add(
                [
                    center_index[a] + axis,
                    arm_index[a, b] + axis,
                    center_index[b] + axis,
                    arm_index[b, a] + axis,
                ],
                0,
            )
    patched = set()
    for (a, b), owner in sorted(wires.items()):
        if corners[a, b]:
            continue
        columns = [center_index[v] + k for v in (a, b) for k in (0, 1)]
        columns += [arm_index[e] + k for e in ((a, b), (b, a)) for k in (0, 1, 2)]
        if not add(columns, int(owner is None)):
            patched.add((a, b))
    solution = 0
    for pivot, (row, rhs) in sorted(basis.items()):
        if (row & solution).bit_count() % 2 != rhs:
            solution |= 1 << pivot

    def bit(j):
        return (solution >> j) & 1

    selected = {
        e: choices[tuple(bit(arm_index[e] + k) for k in range(3))] for e, choices in catalog.items()
    }
    offsets = {v: [0, 0] for v in vertices}
    for axis, graph in enumerate(straight):
        assert nx.is_forest(graph) and max(dict(graph.degree()).values()) <= 2
        for component in sorted(nx.connected_components(graph), key=min):
            root = min(component)
            assert all(centers[v][axis] == centers[root][axis] for v in component)
            offsets[root][axis] = bit(center_index[root] + axis)
            for a, b in nx.bfs_edges(graph, root):
                offsets[b][axis] = (
                    offsets[a][axis] + selected[a, b][-1][axis] - selected[b, a][-1][axis]
                )
                assert offsets[b][axis] % 2 == bit(center_index[b] + axis)
            low = min(offsets[v][axis] for v in component)
            high = max(offsets[v][axis] for v in component)
            translation = 2 * ((-low - high) // 4)
            for v in component:
                offsets[v][axis] += translation
    drift = max(abs(x) for p in offsets.values() for x in p)
    assert drift <= len(vertices) + 1
    # Give each coordinate level its own clearance band; keep level origins even.
    positions, spans = [], []
    for axis in (0, 1):
        levels = sorted({p[axis] for guide in guides.values() for p in guide})
        width = dict.fromkeys(levels, 14)
        for v in vertices:
            level = centers[v][axis]
            width[level] = max(width[level], 14 + abs(offsets[v][axis]))
        assert sum(w - 14 for w in width.values()) <= 2 * len(vertices)
        position = {levels[0]: 0}
        for a, b in pairwise(levels):
            gap = width[a] + width[b] + 4
            position[b] = position[a] + 2 * ((gap + 1) // 2)
        span = position[levels[-1]]
        assert span <= 4 * len(vertices) + 33 * len(levels)
        positions.append(position)
        spans.append(span)
    placed = {
        v: tuple(positions[k][centers[v][k]] + offsets[v][k] for k in (0, 1)) for v in vertices
    }
    connectors = {}
    for (a, b), guide in guides.items():
        ds = directions[a, b]
        start = tuple(placed[a][k] + selected[a, b][-1][k] for k in (0, 1))
        end = tuple(placed[b][k] + selected[b, a][-1][k] for k in (0, 1))
        axes = [int(d[0] != 0) for d in ds]
        lines = [positions[k][p[k]] for p, k in zip(guide, axes)]
        lines[0] = start[axes[0]]
        if len(ds) == 1:
            assert lines[0] == end[axes[0]], "straight ports must align as integers"
        lines[-1] = end[axes[-1]]
        moved = [start]
        for i in range(1, len(ds)):
            assert axes[i - 1] != axes[i]
            p = [0, 0]
            p[axes[i - 1]], p[axes[i]] = lines[i - 1], lines[i]
            moved.append(tuple(p))
        moved.append(end)
        raw, bevels = [], []
        for i, (p, q, d) in enumerate(zip(moved, moved[1:], ds)):
            n = abs(q[0] - p[0]) + abs(q[1] - p[1])
            assert n >= 14 and q == (p[0] + n * d[0], p[1] + n * d[1])
            if i in corners[a, b]:
                bevels.append(len(raw))
            raw.extend((p[0] + j * d[0], p[1] + j * d[1]) for j in range(n))
        raw.append(end)
        wanted = (
            int(wires[a, b] is None) - (len(selected[a, b]) - 1) - (len(selected[b, a]) - 1)
        ) % 2
        mismatch = ((len(raw) - 1 - len(bevels)) % 2) ^ wanted
        wide = bevels[0] if mismatch and bevels else None
        omitted = set(bevels)
        if wide is not None:
            omitted.update((wide - 1, wide + 1))
        path = []
        for i, p in enumerate(raw):
            if i == wide:
                path.append(
                    (raw[i - 1][0] + raw[i + 1][0] - p[0], raw[i - 1][1] + raw[i + 1][1] - p[1])
                )
            elif i not in omitted:
                path.append(p)
        if mismatch and not bevels:
            assert (a, b) in patched
            p = path[3]
            d = path[4][0] - p[0], path[4][1] - p[1]
            patch = [rotate(q, RING.index(d)) for q in ((1, -1), (2, -1))]
            path[4:5] = [(p[0] + q, p[1] + r) for q, r in patch]
        assert (len(path) - 1) % 2 == wanted
        connectors[a, b] = path
    assert all(len(path) <= 17 for path in selected.values())
    bends = sum(len(ds) - 1 for ds in directions.values())
    span = max(spans) + 2 * drift + 18
    bound = (
        sum(len(base) for base in bases.values()) + (len(wires) + bends) * span + 32 * len(wires)
    )
    atoms = sum(len(base) for base in bases.values()) + sum(
        len(selected[a, b]) + len(selected[b, a]) + len(path) - 4
        for (a, b), path in connectors.items()
    )
    size = len(vertices) + bends
    assert atoms <= bound <= 78 * size * size + 129 * size
    return (
        placed,
        selected,
        connectors,
        dict(
            drift=drift,
            coordinate_spans=tuple(spans),
            parity_patches=len(patched),
            atoms=atoms,
            atom_bound=bound,
        ),
    )
