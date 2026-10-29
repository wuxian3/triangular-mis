"""COPY-network planarization and embedding-preserving simplification."""

from collections import deque
from itertools import pairwise

import networkx as nx

from .embedding import embed as constrained_embedding


def net_topology(source, trace=None):
    """Planarize ``source`` into COPY trees; ``trace(owners, wires, crosses)``
    is called after each attached source edge, if given."""
    rotation, owners, wires, crosses = {}, {}, {}, {}
    serial = max(source, default=-1) + 1

    def key(a, b):
        return tuple(sorted((a, b)))

    def fresh(owner):
        nonlocal serial
        x = serial
        serial += 1
        owners[x] = owner
        return x

    def split_terminal(dart, owner):
        a, b = dart
        x = fresh(owner)
        rotation[a][rotation[a].index(b)] = x
        rotation[b][rotation[b].index(a)] = x
        rotation[x] = [a, b]
        del wires[key(a, b)]
        wires[key(a, x)] = wires[key(x, b)] = owner
        return x, b

    def validate():
        """Check the final network: a planar rotation system, one tree per
        owner and consistent crossings. The certificate re-checks the map."""
        emb = nx.PlanarEmbedding()
        emb.set_data(rotation)
        emb.check_structure()
        for owner in mapped:
            tree = nx.Graph()
            tree.add_nodes_from(x for x in rotation if owners[x] == owner)
            tree.add_edges_from(e for e, o in wires.items() if o == owner)
            assert nx.is_tree(tree)
        for x in crosses:
            around = [wires[key(x, y)] for y in rotation[x]]
            assert len(around) == 4 and around[0] == around[2] and around[1] == around[3]
            assert around[0] != around[1]
        return emb

    mapped = set()
    remaining = set(source)
    while remaining:
        u = min(
            remaining,
            key=lambda v: (-len(set(source[v]) & mapped), -source.degree(v), v),
        )
        pending = set(source[u]) & mapped
        owners[u] = u
        rotation[u] = []
        mapped.add(u)
        remaining.remove(u)
        if not pending:
            continue
        v = min(pending)
        anchor = v
        a, b = fresh(u), fresh(v)
        rotation[u], rotation[a], rotation[b] = [a], [u, b], [a, anchor]
        rotation[anchor].append(b)
        wires[key(u, a)], wires[key(a, b)], wires[key(b, anchor)] = u, None, v
        pending.remove(v)
        if trace is not None:
            trace(owners, wires, crosses)
        while pending:
            v = min(pending)
            a, b = serial, serial + 1
            extra = {key(u, a): u, key(a, b): None, key(b, v): v}
            candidate_graph = nx.Graph()
            candidate_graph.add_nodes_from(rotation)
            candidate_graph.add_edges_from(wires)
            candidate_graph.add_edges_from(extra)
            candidate = constrained_embedding(candidate_graph, {x: rotation[x] for x in crosses})
            if candidate is not None:
                serial += 2
                owners[a], owners[b] = u, v
                wires.update(extra)
                rotation = candidate.get_data()
                pending.remove(v)
                if trace is not None:
                    trace(owners, wires, crosses)
                continue
            # The current network is planar and respects every gadget's port
            # order; route the new edge through the faces of this embedding.
            emb = nx.PlanarEmbedding()
            emb.set_data(rotation)
            faces, face_of = [], {}
            for a, b in sorted(emb.edges):
                if (a, b) in face_of:
                    continue
                boundary = emb.traverse_face(a, b)
                darts = list(pairwise(boundary + boundary[:1]))
                for dart in darts:
                    face_of[dart] = len(faces)
                faces.append(darts)
            # A terminal region is any side of any edge of that COPY tree.
            terminals = [{wires[key(a, b)] for a, b in darts} - {None} for darts in faces]
            starts = [f for f, os in enumerate(terminals) if u in os]
            parent = {f: None for f in starts}
            queue = deque(starts)
            next_faces = []
            while queue:
                f = queue.popleft()
                if terminals[f] & pending:
                    break
                for a, b in sorted(faces[f]):
                    owner = wires[key(a, b)]
                    if owner is None or owner == u:
                        continue
                    other = face_of[b, a]
                    if other not in parent:
                        parent[other] = f, a, b
                        next_faces.append(other)
                if not queue:
                    queue.extend(sorted(next_faces))
                    next_faces = []
            else:
                raise AssertionError("unreachable pending neighbor")
            target = min(terminals[f] & pending)
            last_face = f
            crossed = []
            while parent[f] is not None:
                f, a, b = parent[f]
                crossed.append((a, b))
            crossed.reverse()
            first_face = f

            terminal_darts = [
                min((a, b) for a, b in faces[face] if wires[key(a, b)] == owner)
                for face, owner in [(first_face, u), (last_face, target)]
            ]

            start, start_corner = split_terminal(terminal_darts[0], u)
            end, end_corner = split_terminal(terminal_darts[1], target)
            xs = [fresh(None) for _ in crossed]
            a, b = fresh(u), fresh(target)
            path = [start, *xs, a, b, end]
            rotation[a], rotation[b] = [path[-4], b], [a, end]
            for i, (left, right) in enumerate(crossed, 1):
                x = path[i]
                owner = wires.pop(key(left, right))
                rotation[left][rotation[left].index(right)] = x
                rotation[right][rotation[right].index(left)] = x
                rotation[x] = [left, path[i + 1], right, path[i - 1]]
                wires[key(left, x)] = wires[key(x, right)] = owner
                kind = "CE9" if source.has_edge(u, owner) else "X25"
                crosses[x] = (u, owner, kind)
                if kind == "CE9":
                    pending.discard(owner)
            rotation[start].insert(rotation[start].index(start_corner) + 1, path[1])
            rotation[end].insert(rotation[end].index(end_corner) + 1, b)
            for left, right in pairwise(path[:-2]):
                wires[key(left, right)] = u
            wires[key(a, b)], wires[key(b, end)] = None, target
            pending.discard(target)
            if trace is not None:
                trace(owners, wires, crosses)
    for v in tuple(sorted(rotation)):
        if owners[v] is None:
            continue
        while len(rotation[v]) > 3:
            first, second, *rest = rotation[v]
            x = fresh(owners[v])
            for y in (first, second):
                rotation[y][rotation[y].index(v)] = x
                wires[key(x, y)] = wires.pop(key(v, y))
            wires[key(v, x)] = owners[v]
            rotation[x] = [v, first, second]
            rotation[v] = [x, *rest]
    validate()
    assert all(len(ns) <= 3 for x, ns in rotation.items() if owners[x] is not None)
    conflicts = {key(owners[a], owners[b]) for (a, b), o in wires.items() if o is None}
    conflicts.update(key(u, v) for u, v, k in crosses.values() if k == "CE9")
    assert conflicts == {key(a, b) for a, b in source.edges}
    return rotation, owners, wires, crosses


def key(a, b):
    return tuple(sorted((a, b)))


def reduce_topology(source):
    rotation, owners, wires, cores = net_topology(source)
    while True:
        leaves = [
            x
            for x in rotation
            if x not in cores
            and len(rotation[x]) == 1
            and wires[key(x, rotation[x][0])] is not None
        ]
        if leaves:
            x = min(leaves)
            y = rotation[x][0]
            rotation[y].remove(x)
            del rotation[x], owners[x], wires[key(x, y)]
            continue
        contracts = [
            (a, b)
            for (a, b), owner in sorted(wires.items())
            if owner is not None
            and a not in cores
            and b not in cores
            and len(rotation[a]) + len(rotation[b]) <= 5
            and not set(rotation[a]) & set(rotation[b])
        ]
        if not contracts:
            break
        a, b = contracts[0]
        ai, bi = rotation[a].index(b), rotation[b].index(a)
        an = rotation[a][ai + 1 :] + rotation[a][:ai]
        bn = rotation[b][bi + 1 :] + rotation[b][:bi]
        for y in bn:
            rotation[y][rotation[y].index(b)] = a
            wires[key(a, y)] = wires.pop(key(b, y))
        rotation[a] = an + bn
        del rotation[b], owners[b], wires[key(a, b)]
    embedding = nx.PlanarEmbedding()
    embedding.set_data(rotation)
    embedding.check_structure()
    return embedding, owners, wires, cores
