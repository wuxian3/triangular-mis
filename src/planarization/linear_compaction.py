"""Polynomial, deterministic compaction by linear programs on two lattice axes.

The triangular lattice has three axes, A0 = q, A1 = r and A2 = q + r; two
distinct sites are adjacent exactly when they differ by at most one on every
axis. A wire segment keeps one axis constant and changes the other two by its
length.

One pass frees two axes, i and j, and keeps the drawing's shape. Segments
that keep i (or j) constant stretch along j (or i); gadgets move rigidly.
Every pair of objects that must not touch keeps the separation it has now
along its widest axis, and a separation along the third axis k is split into
one along i and one along j. Segments that keep k would change both free
axes at once; their lengths are taken from the two-dimensional relaxation
(every coordinate free, a linear program that may be fractional), rounded
to keep their parity. Every remaining constraint is a difference of one free
axis between two rigid groups, so the program separates into one program
per free axis whose matrix is totally unimodular: its simplex vertex is
integral.

Wire parity is kept exactly. Mod 2 a wire's length changes by the shift
parities of the groups at its two ends, so each pass solves the program
without parity, picks the group parities nearest to that answer that keep
every wire's parity (``_parities``), and solves again with group g shifted by
2 m + p_g, still totally unimodular. Even shifts, which always keep parity,
are the fallback.

Separations enter lazily: after each solve, every contact that the drawing
does not intend adds a separation for the pair of objects that touch, taken
from the drawing before the pass. Passes cycle through the three pairs of
free axes while the total wire length decreases.
"""

import os
import warnings
from itertools import pairwise

import numpy as np
from scipy.optimize import linprog
from scipy.sparse import coo_matrix

from .compaction import reduce_shape

RING = ((1, 0), (0, 1), (-1, 1), (-1, 0), (0, -1), (1, -1))
# The axis a direction keeps constant.
KEEPS = {(1, 0): 1, (-1, 0): 1, (0, 1): 0, (0, -1): 0, (-1, 1): 2, (1, -1): 2}
MODES = ((0, 1), (0, 2), (1, 2))
# The third axis k of each mode and A_k = c_i A_i + c_j A_j.
THIRD = {(0, 1): (2, 1, 1), (0, 2): (1, -1, 1), (1, 2): (0, -1, 1)}


def axis(p, a):
    return p[a] if a < 2 else p[0] + p[1]


def _length(a, b):
    return max(abs(b[0] - a[0]), abs(b[1] - a[1]), abs(b[0] + b[1] - a[0] - a[1]))


def _step(pa, pb):
    length = _length(pa, pb)
    return length, ((pb[0] - pa[0]) // length, (pb[1] - pa[1]) // length)


def total_length(sites, paths):
    return sum(_length(sites[a], sites[b]) for path in paths for a, b in pairwise(path))


class _Groups:
    def __init__(self):
        self.parent = {}

    def find(self, v):
        self.parent.setdefault(v, v)
        while self.parent[v] != v:
            self.parent[v] = self.parent[self.parent[v]]
            v = self.parent[v]
        return v

    def union(self, a, b):
        a, b = self.find(a), self.find(b)
        if a != b:  # ids are strings or tuples; order them by their text
            low, high = sorted((a, b), key=str)
            self.parent[high] = low


class Shape:
    """The fixed structure of a drawing: segments, objects and intended contacts.

    An object is a segment ``('s', wire, index)``, whose atoms are its
    interior, or a single node ``('p', node)``: a segment end or gadget atom.
    """

    def __init__(self, paths, blocks, sites):
        self.paths = paths
        self.blocks = blocks
        self.segments = [(a, b) for path in paths for a, b in pairwise(path)]
        self.block_of = {atom: center for center, atoms in blocks.items() for atom in atoms}
        # Pairs of nodes that may sit at distance one: the ends of a segment
        # and neighbouring atoms of one gadget.
        self.near = {frozenset(s) for s in self.segments}
        for atoms in blocks.values():
            for a in atoms:
                for b in atoms:
                    if str(a) < str(b) and _length(sites[a], sites[b]) == 1:
                        self.near.add(frozenset((a, b)))

    def ends(self, obj):
        if obj[0] == "s":
            path = self.paths[obj[1]]
            return path[obj[2]], path[obj[2] + 1]
        return (obj[1],)

    def atoms(self, sites):
        """Every physical atom as (position, id, object), and the intended contacts."""
        out, intended, seen = [], set(), set()

        def add(p, atom, obj):
            if atom not in seen:
                seen.add(atom)
                out.append((p, atom, obj))

        for atoms in self.blocks.values():
            for atom in atoms:
                add(sites[atom], atom, ("p", atom))
        for w, path in enumerate(self.paths):
            previous = path[0]
            add(sites[previous], previous, ("p", previous))
            for k, (a, b) in enumerate(pairwise(path)):
                pa = sites[a]
                length, step = _step(pa, sites[b])
                for t in range(1, length + 1):
                    atom = (w, k, t) if t < length else b
                    add(
                        (pa[0] + t * step[0], pa[1] + t * step[1]),
                        atom,
                        ("s", w, k) if t < length else ("p", b),
                    )
                    intended.add(frozenset((previous, atom)))
                    previous = atom
        return out, intended

    def contacts(self, sites):
        """Sorted pairs of objects whose atoms touch without the drawing intending it."""
        atoms, intended = self.atoms(sites)
        at, bad = {}, set()
        for p, atom, obj in atoms:
            if p in at:
                bad.add(tuple(sorted((obj, at[p][1]), key=str)))
            else:
                at[p] = (atom, obj)
        for p, atom, obj in atoms:
            for d in RING[:3]:
                other = at.get((p[0] + d[0], p[1] + d[1]))
                if other is None or frozenset((atom, other[0])) in intended:
                    continue
                block = self.block_of.get(atom)
                if block is not None and block == self.block_of.get(other[0]):
                    continue
                bad.add(tuple(sorted((obj, other[1]), key=str)))
        return sorted(bad, key=str)

    def separation(self, first, second, sites):
        """Endpoint separations ``(axis, e, f, gap)``, meaning A(f) - A(e) >= gap.

        The axis and side are those on which the pair is widest in ``sites``;
        None when no axis separates every pair of endpoints.
        """
        pairs = [(e, f) for e in self.ends(first) for f in self.ends(second)]
        if any(e == f for e, f in pairs):
            return None
        gaps = [1 if frozenset(pair) in self.near else 2 for pair in pairs]
        best = None
        for a in (0, 1, 2):
            for sign in (1, -1):
                margin = min(
                    sign * (axis(sites[f], a) - axis(sites[e], a)) - g
                    for (e, f), g in zip(pairs, gaps)
                )
                if best is None or margin > best[0]:
                    best = (margin, a, sign)
        margin, a, sign = best
        if margin < 0:
            return None
        return [(a, e, f, g) if sign > 0 else (a, f, e, g) for (e, f), g in zip(pairs, gaps)]


class _Axis:
    """Rigid groups of one free axis and the segments that stretch along it.

    ``change`` maps a segment that keeps the third axis to its new length
    minus its current length (even); without one such a segment is rigid.
    """

    def __init__(self, sites, shape, free, other, change, nodes):
        groups = _Groups()
        for v in nodes:
            groups.find(v)
        for center, atoms in shape.blocks.items():
            for atom in atoms:
                groups.union(center, atom)
        self.stretch, self.offsets = [], []
        for index, (a, b) in enumerate(shape.segments):
            _, d = _step(sites[a], sites[b])
            if KEEPS[d] == other:  # changes this free axis only: may stretch
                self.stretch.append(
                    (a, b) if axis(sites[b], free) > axis(sites[a], free) else (b, a)
                )
            elif change.get(index):  # A(b) - A(a) changes by exactly delta
                self.offsets.append((a, b, axis(d, free) * change[index]))
            else:
                groups.union(a, b)
        self.root = {v: groups.find(v) for v in nodes}
        self.names = sorted(set(self.root.values()), key=str)
        self.value = {v: axis(sites[v], free) for v in nodes}
        self.nodes = nodes

    def solve(self, constraints, parity=None):
        """Shift every group; returns node -> new A, or None when infeasible.

        Without ``parity`` a group shifts by any integer. With it, group g
        shifts by 2 m + parity[g]; a vertex of either program is integral.
        """
        root, value = self.root, self.value
        unit = 1 if parity is None else 2
        p = {} if parity is None else parity
        column = {g: i for i, g in enumerate(self.names)}
        need, feasible = {}, True

        def require(e, f, gap):
            # value[f] + unit m_f + p_f - value[e] - unit m_e - p_e >= gap
            nonlocal feasible
            ge, gf = root[e], root[f]
            slack = value[f] - value[e] + p.get(gf, 0) - p.get(ge, 0) - gap
            if ge == gf:
                feasible &= slack >= 0
                return
            key = column[gf], column[ge]
            bound = -(slack // unit)
            need[key] = max(need.get(key, bound), bound)

        for e, f in self.stretch:
            require(e, f, 1)
        for e, f, gap in constraints:
            require(e, f, gap)
        for a, b, delta in self.offsets:
            now = value[b] - value[a]
            require(a, b, now + delta)
            require(b, a, -now - delta)
        if not feasible:
            return None
        rows, cols, vals, rhs = [], [], [], []
        for k, ((i, j), bound) in enumerate(sorted(need.items())):
            rows += [k, k]  # m_i - m_j >= bound
            cols += [i, j]
            vals += [-1, 1]
            rhs.append(-bound)
        objective = np.zeros(len(self.names))
        for e, f in self.stretch:
            objective[column[root[f]]] += 1
            objective[column[root[e]]] -= 1
        span = 2 * sum(abs(v) for v in value.values()) + 4
        bounds = [(-span, span)] * len(self.names)
        bounds[column[root[self.nodes[0]]]] = (0, 0)  # the drawing does not translate
        matrix = coo_matrix((vals, (rows, cols)), shape=(len(rhs), len(self.names))).tocsr()
        result = _solve(objective, matrix, np.array(rhs, dtype=float), bounds)
        if result.status != 0:
            return None
        shift = np.rint(result.x).astype(int)
        assert np.allclose(result.x, shift), (
            "the vertex of a totally unimodular program is integral"
        )
        return {
            v: value[v] + unit * int(shift[column[root[v]]]) + p.get(root[v], 0) for v in self.nodes
        }


def _parities(axes, shape, target):
    """Group parities nearest to ``target`` that keep every wire's parity.

    Mod 2 a wire's length changes by the shift parities of its end groups on
    both free axes, and a segment with a prescribed length joins two groups
    of equal parity. As wires connect every end, all ends share one class c:
    p_i(G_i(v)) + p_j(G_j(v)) = c for every wire end v. This system lives on
    a bipartite graph between the groups of the two axes, so it is solvable
    for either c; each component takes the root value with fewer changes.
    """
    ends = sorted({v for path in shape.paths for v in (path[0], path[-1])}, key=str)
    edges = {}

    def link(x, y, label):
        edges.setdefault(x, []).append((y, label))
        edges.setdefault(y, []).append((x, label))

    for side, ax in enumerate(axes):
        for a, b, _ in ax.offsets:
            link((side, ax.root[a]), (side, ax.root[b]), 0)
    best = None
    for c in (0, 1):
        local = {x: list(ys) for x, ys in edges.items()}
        for v in ends:
            x, y = (0, axes[0].root[v]), (1, axes[1].root[v])
            local.setdefault(x, []).append((y, c))
            local.setdefault(y, []).append((x, c))
        parity, flips = {}, 0
        for start in sorted(local, key=str):
            if start in parity:
                continue
            component = {start: 0}
            queue = [start]
            for x in queue:
                for y, label in local[x]:
                    if y not in component:
                        component[y] = component[x] ^ label
                        queue.append(y)
                    elif component[y] != component[x] ^ label:
                        return None
            cost = [
                sum((component[x] ^ r) != target[x[0]].get(x[1], 0) for x in component)
                for r in (0, 1)
            ]
            r = int(cost[1] < cost[0])
            flips += cost[r]
            parity.update((x, component[x] ^ r) for x in component)
        if best is None or flips < best[0]:
            best = (flips, parity)
    parity = best[1]
    return [
        {g: target[side][g] for g in ax.names}
        | {g: parity[side, g] for (s, g) in parity if s == side}
        for side, ax in enumerate(axes)
    ]


def _solve(objective, matrix, rhs, bounds, equality=None):
    # HiGHS fixes its thread pool on first use in a process; every call must
    # ask for the same count, or later solves fail (see compaction._solve).
    eq = {} if equality is None else dict(A_eq=equality[0], b_eq=equality[1])
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", "Unrecognized options")
        return linprog(
            objective,
            A_ub=matrix,
            b_ub=rhs,
            bounds=bounds,
            method="highs-ds",
            options={"threads": int(os.environ.get("OMP_NUM_THREADS", "1"))},
            **eq,
        )


def relaxed_lengths(sites, shape, watched, nodes):
    """Segment lengths of the two-dimensional relaxation, or None.

    Both coordinates of every node are free at once and every segment may
    stretch; the separations are those of ``watched``. The program is a
    linear one but not totally unimodular, so its lengths may be fractional.
    """
    column = {v: 2 * i for i, v in enumerate(nodes)}
    ub, eq = [], []  # rows as ({column: coefficient}, bound): row <= bound, row == bound
    functional = ({0: 1}, {1: 1}, {0: 1, 1: 1})
    objective = np.zeros(2 * len(nodes))
    for a, b in shape.segments:
        length, d = _step(sites[a], sites[b])
        kept, moving = KEEPS[d], (0 if d[0] else 1)
        sign = d[moving]
        eq.append(
            (
                {column[b] + c: x for c, x in functional[kept].items()}
                | {column[a] + c: -x for c, x in functional[kept].items()},
                0,
            )
        )
        ub.append(({column[a] + moving: sign, column[b] + moving: -sign}, -1))
        objective[column[b] + moving] += sign
        objective[column[a] + moving] -= sign
    for center, atoms in shape.blocks.items():
        for atom in atoms:
            for c in (0, 1):
                eq.append(
                    (
                        {column[atom] + c: 1, column[center] + c: -1},
                        sites[atom][c] - sites[center][c],
                    )
                )
    for first, second in sorted(watched, key=str):
        separation = shape.separation(first, second, sites)
        if separation is None:
            return None
        for a, e, f, gap in separation:  # A(f) - A(e) >= gap
            row = {}
            for c, x in functional[a].items():
                row[column[e] + c] = row.get(column[e] + c, 0) + x
                row[column[f] + c] = row.get(column[f] + c, 0) - x
            ub.append((row, -gap))

    def assemble(rows):
        r, c, v = [], [], []
        for k, (row, _) in enumerate(rows):
            for j, x in row.items():
                r.append(k), c.append(j), v.append(x)
        matrix = coo_matrix((v, (r, c)), shape=(len(rows), 2 * len(nodes))).tocsr()
        return matrix, np.array([bound for _, bound in rows], dtype=float)

    span = 2 * sum(abs(x) for v in nodes for x in sites[v]) + 4
    bounds = [(-span, span)] * (2 * len(nodes))
    bounds[0], bounds[1] = [(x, x) for x in sites[nodes[0]]]  # the drawing does not translate
    result = _solve(objective, *assemble(ub), bounds, assemble(eq))
    if result.status != 0:
        return None
    lengths = []
    for a, b in shape.segments:
        moving = 0 if _step(sites[a], sites[b])[1][0] else 1
        lengths.append(abs(result.x[column[b] + moving] - result.x[column[a] + moving]))
    return lengths


def compact(sites, shape, mode, watched, rounds=None):
    """One pass with free axes ``mode``; returns the new sites or None.

    ``watched`` holds the object pairs kept separated; contacts found during
    the pass are added to it. ``rounds`` collects the new contacts per solve.
    Segments that keep the third axis take their lengths from the
    two-dimensional relaxation, rounded to keep their parity; when that is
    infeasible they keep their lengths.
    """
    i, j = mode
    k, ci, cj = THIRD[mode]
    nodes = sorted(sites, key=str)
    target = relaxed_lengths(sites, shape, watched, nodes)
    change = {}
    if target is not None:
        for index, (a, b) in enumerate(shape.segments):
            length, d = _step(sites[a], sites[b])
            if KEEPS[d] == k:
                new = max(1 + (length + 1) % 2, 2 * round((target[index] - length) / 2) + length)
                if new != length:
                    change[index] = new - length
    while True:
        per_axis = {i: [], j: []}
        for first, second in sorted(watched, key=str):
            separation = shape.separation(first, second, sites)
            if separation is None:
                return None
            for a, e, f, gap in separation:
                if a != k:
                    per_axis[a].append((e, f, gap))
                    continue
                # ci (A_i(f) - A_i(e)) + cj (A_j(f) - A_j(e)) >= gap: split it.
                now_i = ci * (axis(sites[f], i) - axis(sites[e], i))
                now_j = cj * (axis(sites[f], j) - axis(sites[e], j))
                part = min(max((gap + 1) // 2, gap - now_j), now_i)
                per_axis[i].append((e, f, part) if ci > 0 else (f, e, part))
                per_axis[j].append((e, f, gap - part) if cj > 0 else (f, e, gap - part))
        axes = [_Axis(sites, shape, free, other, change, nodes) for free, other in ((i, j), (j, i))]
        values = None
        free = [ax.solve(per_axis[a]) for ax, a in zip(axes, (i, j))]
        if None not in free:
            target = [
                {ax.root[v]: (x - ax.value[v]) % 2 for v, x in f.items()}
                for ax, f in zip(axes, free)
            ]
            parity = _parities(axes, shape, target)
            if parity is not None:
                values = [ax.solve(per_axis[a], q) for ax, a, q in zip(axes, (i, j), parity)]
        if values is None or None in values:  # even shifts always keep parity
            values = [ax.solve(per_axis[a], {}) for ax, a in zip(axes, (i, j))]
        if None in values:
            if not change:
                return None
            change = {}
            continue
        values = {i: values[0], j: values[1]}
        moved = {}
        for v in nodes:
            a = {i: values[i][v], j: values[j][v]}
            if k == 2:
                moved[v] = (a[0], a[1])
            elif k == 1:
                moved[v] = (a[0], a[2] - a[0])
            else:
                moved[v] = (a[2] - a[1], a[1])
        found = [pair for pair in shape.contacts(moved) if pair not in watched]
        if rounds is not None:
            rounds.append(len(found))
        if not found:
            return moved if not shape.contacts(moved) else None
        watched.update(found)


def improve(drawing, wires, blocks, certify=None):
    """Yield successively shorter drawings with their total wire length.

    Every pass already rules out unintended contacts; ``certify(drawing)``,
    when given, must also accept each drawing.

    Passes cycle through the three pairs of free axes and stop when a full
    cycle does not shorten the drawing.
    """
    initial, paths, directions = reduce_shape(drawing)
    nodes = {v for path in paths for v in path} | set(blocks)
    nodes |= {v for atoms in blocks.values() for v in atoms}
    sites = {v: initial[v] for v in nodes}
    shape = Shape(paths, blocks, sites)
    watched = set()
    length = total_length(sites, paths)
    stale, mode = 0, 0
    while stale < 3:
        moved = compact(sites, shape, MODES[mode], watched)
        mode = (mode + 1) % 3
        stale += 1
        if moved is None:
            continue
        new = total_length(moved, paths)
        if new < length and (certify is None or certify((moved, paths, directions))):
            sites, length, stale = moved, new, 0
            yield (sites, paths, directions), length
