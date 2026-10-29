"""Fixed-shape integer compaction with separation and parity constraints."""

import os
import time
import warnings
from itertools import combinations, pairwise, product

import networkx as nx
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_matrix, diags, vstack

from crossing_lattice.lattice import RING

from .verify.exact import edges_from_coordinates

# Separations per node and axis that start in the program before generation.
SEED_NEIGHBOURS = 4


def reduce_shape(drawing):
    initial, paths, directions = drawing
    zeros = nx.Graph()
    zeros.add_nodes_from(initial)
    for path in paths:
        zeros.add_edges_from((a, b) for a, b in pairwise(path) if initial[a] == initial[b])
    alias = {v: min(c) for c in nx.connected_components(zeros) for v in c}
    reduced, steps = [], []
    for path, ds in zip(paths, directions, strict=True):
        out, dirs = [alias[path[0]]], []
        for (a, b), d in zip(pairwise(path), ds, strict=True):
            a, b = alias[a], alias[b]
            if a == b:
                continue
            if dirs and dirs[-1] == d:
                out[-1] = b
            else:
                out.append(b)
                dirs.append(d)
        reduced.append(out)
        steps.append(dirs)
    return initial, reduced, steps


def separate(drawing, wires, blocks, deadline, polish=False):
    if time.monotonic() >= deadline:
        return None, dict(status="time_budget_exhausted")
    initial, reduced, steps = reduce_shape(drawing)
    paths = reduced
    nodes = sorted(
        {v for path in reduced for v in path}
        | set(blocks)
        | {v for points in blocks.values() for v in points}
    )
    index = {v: 2 * i for i, v in enumerate(nodes)}
    number = {v: i for i, v in enumerate(nodes)}
    segments = [
        (a, b, d) for path, ds in zip(reduced, steps) for (a, b), d in zip(pairwise(path), ds)
    ]
    length_start = 2 * len(nodes)
    count = length_start + len(segments) + len(paths)
    box = 2 * (
        1
        + sum(
            max(
                abs(initial[b][0] - initial[a][0]),
                abs(initial[b][1] - initial[a][1]),
                abs(sum(initial[b]) - sum(initial[a])),
            )
            for a, b, _ in segments
        )
        + sum(len(p) for p in blocks.values())
    )
    big_m = 4 * box + 2
    choices = []
    rows, cols, values, lower, upper = [], [], [], [], []
    separation_rows = 0
    extra = {(1, 0): [], (0, 1): [], (1, 1): []}

    def separation(a, b, q, r, gap):
        nonlocal separation_rows
        separation_rows += 1
        if q < 0 or r < 0:
            a, b, q, r = b, a, -q, -r
        extra[q, r].append((number[a], number[b], gap))

    def add(terms, lo, hi):
        k = len(lower)
        lower.append(lo)
        upper.append(hi)
        for j, v in terms.items():
            rows.append(k)
            cols.append(j)
            values.append(v)

    for i, (a, b, d) in enumerate(segments):
        for axis in (0, 1):
            add({index[b] + axis: 1, index[a] + axis: -1, length_start + i: -d[axis]}, 0, 0)
    for center, points in blocks.items():
        for a, p in points.items():
            for axis in (0, 1):
                add({index[a] + axis: 1, index[center] + axis: -1}, p[axis], p[axis])
    cursor = 0
    for i, (path, (_, owner)) in enumerate(zip(reduced, sorted(wires.items()), strict=True)):
        terms = {length_start + cursor + j: 1 for j in range(len(path) - 1)}
        terms[length_start + len(segments) + i] = -2
        add(terms, int(owner is None), int(owner is None))
        cursor += len(path) - 1
    axes = ((1, 0), (0, 1), (1, 1), (-1, 0), (0, -1), (-1, -1))
    consecutive = {frozenset((a, b)) for a, b, _ in segments} | {
        frozenset(e) for points in blocks.values() for e in edges_from_coordinates(points)
    }
    direction = {(a, b): RING.index(d) for a, b, d in segments}
    direction.update(
        {
            (a, b): RING.index((points[b][0] - points[a][0], points[b][1] - points[a][1]))
            for points in blocks.values()
            for a, b in edges_from_coordinates(points)
        }
    )
    direction.update({(b, a): (k + 3) % 6 for (a, b), k in tuple(direction.items())})

    def pair(first, second):
        """Constrain one pair of segments; False when the pair needs no constraint."""
        nonlocal count
        (a, b, first_direction), (c, d, second_direction) = segments[first], segments[second]
        shared = {a, b} & {c, d}
        if shared:
            assert len(shared) == 1, "duplicate shape segments"
            vertex = next(iter(shared))
            outward = tuple(x if vertex == a else -x for x in first_direction)
            other = tuple(x if vertex == c else -x for x in second_direction)
            assert (
                outward != other and (outward[0] - other[0], outward[1] - other[1]) not in RING
            ), "incident segments must have at least 120 degrees between them"
            return False
        # Three consecutive straight pieces with turns at most 60 degrees
        # cannot create an extra contact between the first and third pieces.
        local = False
        for u, v in product((a, b), (c, d)):
            if (u, v) not in direction:
                continue
            before = b if u == a else a
            after = d if v == c else c
            turns = (
                (direction[u, v] - direction[before, u]) % 6,
                (direction[v, after] - direction[u, v]) % 6,
            )
            local |= all(t in (0, 1, 5) for t in turns)
        if local:
            return False
        options = []
        for k, (q, r) in enumerate(axes):
            gap = min(q * initial[v][0] + r * initial[v][1] for v in (c, d)) - max(
                q * initial[v][0] + r * initial[v][1] for v in (a, b)
            )
            margin = min(
                q * (initial[v][0] - initial[u][0])
                + r * (initial[v][1] - initial[u][1])
                - (1 if frozenset((u, v)) in consecutive else 2)
                for u, v in product((a, b), (c, d))
            )
            options.append((margin, gap, -k, q, r))
        margin, gap, _, q, r = max(options)
        if gap <= 0:
            selectors = list(range(count, count + 6))
            count += 6
            choices.extend(selectors)
            add(dict.fromkeys(selectors, 1), 1, 1)
            for selector, (q, r) in zip(selectors, axes):
                for u, v in product((a, b), (c, d)):
                    clearance = 1 if frozenset((u, v)) in consecutive else 2
                    add(
                        {
                            index[v]: q,
                            index[v] + 1: r,
                            index[u]: -q,
                            index[u] + 1: -r,
                            selector: -big_m,
                        },
                        clearance - big_m,
                        np.inf,
                    )
        else:
            for u, v in product((a, b), (c, d)):
                # Adjacent shape endpoints may realize their intended unit edge.
                clearance = 1 if frozenset((u, v)) in consecutive else 2
                separation(u, v, q, r, clearance)
        return True

    pairs = 0
    # Only pairs of segments that share or join endpoints need the case
    # analysis in ``pair``; every other pair is separated by two on the
    # projection where it is widest, which is decided here in bulk.
    touching = {}
    for s, (a, b, _) in enumerate(segments):
        for v in (a, b):
            touching.setdefault(v, []).append(s)
    near = {v: {v} for v in touching}
    for u, v in map(tuple, consecutive):
        near.setdefault(u, {u}).add(v)
        near.setdefault(v, {v}).add(u)
    joined = [set() for _ in segments]
    for u, ss in touching.items():
        for w in near[u]:
            for i in ss:
                joined[i].update(j for j in touching.get(w, ()) if j > i)
    ends = np.array([[number[a], number[b]] for a, b, _ in segments], dtype=np.int64).reshape(-1, 2)
    projection = (
        np.array([[initial[a], initial[b]] for a, b, _ in segments], dtype=np.int64).reshape(
            -1, 2, 2
        )
        @ np.array(axes).T
    )
    low, high = projection.min(1), projection.max(1)
    special, bulk, gap_of = [], [[] for _ in range(3)], [[] for _ in range(3)]
    for i in range(len(segments)):
        gaps = low[i + 1 :] - high[i]
        best = gaps.argmax(1)
        wide = gaps[np.arange(len(best)), best] > 0
        wide[[j - i - 1 for j in joined[i]]] = False
        special.extend((i, j) for j in np.flatnonzero(~wide) + i + 1)
        others = np.flatnonzero(wide) + i + 1
        pairs += len(others)
        separation_rows += 4 * len(others)
        for k in range(6):
            v = ends[others[best[others - i - 1] == k]]
            for u in ends[i]:
                for w in v.T:
                    ordered = [np.full(len(w), u), w] if k < 3 else [w, np.full(len(w), u)]
                    bulk[k % 3].append(np.stack(ordered, 1))
                    gap_of[k % 3].append(np.full(len(w), 2))
    for first, second in special:
        pairs += pair(first, second)
    # Every block atom keeps its current side of every other segment, with a
    # gap of one to intended neighbours and two otherwise.
    for center, points in blocks.items():
        for atom in points:
            gaps = projection - np.array(initial[atom]) @ np.array(axes).T
            adjacent = [number[v] for v in near.get(atom, ()) if v != atom]
            needed = np.where(np.isin(ends, adjacent), 1, 2)
            margin = (gaps - needed[:, :, None]).min(1)
            best_margin = margin.max(1)
            best = np.where(margin == best_margin[:, None], gaps.sum(1), -np.inf).argmax(1)
            other = np.flatnonzero((ends != number[atom]).all(1))
            conflict = other[best_margin[other] < 0]
            if len(conflict):
                a, b, _ = segments[conflict[0]]
                return None, dict(status="core_segment_guide_conflict", atom=atom, segment=(a, b))
            separation_rows += 2 * len(other)
            for k in range(6):
                chosen = other[best[other] == k]
                for side in (0, 1):
                    u, w = np.full(len(chosen), number[atom]), ends[chosen, side]
                    bulk[k % 3].append(np.stack([u, w] if k < 3 else [w, u], 1))
                    gap_of[k % 3].append(needed[chosen, side])
    for (ca, pa), (cb, pb) in combinations(blocks.items(), 2):
        options = []
        for k, (q, r) in enumerate(axes):
            gap = min(q * initial[v][0] + r * initial[v][1] for v in pb) - max(
                q * initial[v][0] + r * initial[v][1] for v in pa
            )
            local_gap = min(q * p[0] + r * p[1] for p in pb.values()) - max(
                q * p[0] + r * p[1] for p in pa.values()
            )
            options.append((gap, -k, q, r, local_gap))
        gap, _, q, r, local_gap = max(options)
        if gap < 2:
            return None, dict(status="core_core_guide_conflict", centers=(ca, cb))
        separation(ca, cb, q, r, 2 - local_gap)
    # Separation candidates, one per ordered node pair and axis with the
    # largest gap.  They enter the program lazily (constraint generation).
    candidates = []
    for k, (q, r) in enumerate(axes[:3]):
        arrays = bulk[k] + [np.array(extra[q, r], dtype=np.int64).reshape(-1, 3)[:, :2]]
        gaps = gap_of[k] + [np.array(extra[q, r], dtype=np.int64).reshape(-1, 3)[:, 2]]
        merged = np.column_stack([np.concatenate(arrays), np.concatenate(gaps)])
        merged = merged[np.lexsort(merged.T[::-1])]
        last = np.append(np.any(merged[1:, :2] != merged[:-1, :2], axis=1), True)[: len(merged)]
        merged = merged[last]
        candidates.append(np.column_stack([np.full(len(merged), k), merged]))
    candidates = np.concatenate(candidates)
    coefficient = np.array(axes[:3])[candidates[:, 0]]
    first, second, gap = 2 * candidates[:, 1], 2 * candidates[:, 2], candidates[:, 3]

    def slack(answer):
        return (
            coefficient[:, 0] * (answer[second] - answer[first])
            + coefficient[:, 1] * (answer[second + 1] - answer[first + 1])
            - gap
        )

    lo = np.full(count, -np.inf)
    hi = np.full(count, np.inf)
    lo[:length_start] = -box
    hi[:length_start] = box
    lo[:2] = hi[:2] = 0
    lo[length_start : length_start + len(segments)] = 1
    lo[length_start + len(segments) :] = 0
    hi[choices] = 1
    objective = np.zeros(count)
    objective[length_start : length_start + len(segments)] = 1
    base = coo_matrix((values, (rows, cols)), shape=(len(lower), count)).tocsr()
    base_lower, base_upper = np.array(lower, dtype=float), np.array(upper, dtype=float)
    # Start from the separations that are nearly tight in the current drawing
    # (per node and axis, the closest few); violated ones are added later.
    initial_answer = np.zeros(count)
    for v, j in index.items():
        initial_answer[j : j + 2] = initial[v]
    span = slack(initial_answer)
    order = np.lexsort((span, candidates[:, 1], candidates[:, 0]))
    group_start = np.r_[
        0, np.flatnonzero(np.any(np.diff(candidates[order][:, :2], axis=0) != 0, axis=1)) + 1
    ]
    rank = np.arange(len(order)) - np.repeat(group_start, np.diff(np.r_[group_start, len(order)]))
    active = np.zeros(len(candidates), dtype=bool)
    active[order[rank < SEED_NEIGHBOURS]] = True
    model = {}

    def current():
        if model.get("size") != active.sum():
            chosen = np.flatnonzero(active)
            k = np.arange(len(chosen))
            data = np.concatenate([coefficient[chosen].ravel(), -coefficient[chosen].ravel()])
            rr = np.concatenate([np.repeat(k, 2)] * 2)
            cc = np.concatenate(
                [
                    np.stack([second[chosen], second[chosen] + 1], 1).ravel(),
                    np.stack([first[chosen], first[chosen] + 1], 1).ravel(),
                ]
            )
            sep = coo_matrix((data, (rr, cc)), shape=(len(chosen), count))
            model.update(
                size=active.sum(),
                matrix=vstack([base, sep]).tocsc(),
                lower=np.concatenate([base_lower, gap[chosen]]),
                upper=np.concatenate([base_upper, np.full(len(chosen), np.inf)]),
            )
        return model["matrix"], model["lower"], model["upper"]

    rounds = 0

    def generated(solve):
        """Run ``solve`` on the active program until its answer violates no candidate."""
        nonlocal rounds
        while True:
            answer, result = solve(*current())
            if answer is None:
                return None, result
            violated = ~active & (slack(answer) < 0)
            if not violated.any():
                return answer, result
            active[violated] = True
            rounds += 1

    remaining = deadline - time.monotonic()
    if remaining <= 0:
        return None, dict(status="time_budget_exhausted")
    stats = dict(
        time_limit_seconds=remaining,
        segment_pairs=pairs,
        selectable_pairs=len(choices) // 6,
        separation_rows=separation_rows,
        separation_candidates=len(candidates),
    )
    # The wire parity rows make HiGHS stall on large drawings.  Drop them to
    # get target lengths, then fix every segment length mod 2 (L = 2h+residue)
    # with residues that satisfy all parity equations, so the remaining
    # program solves like the parity-free one (relax-and-fix).  A polishing
    # pass then releases the parity of the wires around one block at a time
    # (large neighbourhood search).  No solve has a work or time limit other
    # than the caller's deadline, so the result depends only on the input.
    lengths = np.arange(length_start, length_start + len(segments))
    wire_parity = np.arange(length_start + len(segments), length_start + len(segments) + len(paths))
    parity_rows = np.unique(base.tocsc()[:, wire_parity].nonzero()[0])
    wire_of = np.repeat(np.arange(len(paths)), [len(p) - 1 for p in paths])

    def restricted(residues, released=()):
        """Solve with the given residues on every segment outside the released wires."""
        fixed = ~np.isin(wire_of, released)
        columns = np.setdiff1d(np.arange(count), np.delete(wire_parity, released))
        position = np.searchsorted(columns, lengths[fixed])
        scale = np.ones(len(columns))
        scale[position] = 2
        shift = np.zeros(len(columns))
        shift[position] = residues[fixed]
        half_lo, half_hi = lo[columns].copy(), hi[columns].copy()
        half_lo[position] = np.ceil((1 - residues[fixed]) / 2)

        def solve(matrix, lower, upper):
            kept_rows = np.setdiff1d(np.arange(len(lower)), np.delete(parity_rows, released))
            sub = matrix[kept_rows][:, columns]
            offset = sub @ shift
            result = _solve(
                objective[columns] * scale,
                half_lo,
                half_hi,
                sub @ diags(scale),
                lower[kept_rows] - offset,
                upper[kept_rows] - offset,
                deadline,
            )
            if result.x is None:
                return None, result
            answer = np.zeros(count)
            answer[columns] = np.rint(result.x) * scale + shift
            answer[wire_parity] = 0
            for j, row in zip(wire_parity, parity_rows):
                answer[j] = (matrix[row] @ answer - lower[row])[0] / 2
            return answer, result

        return generated(solve)

    keep = np.setdiff1d(np.arange(count), wire_parity)

    def relaxed_solve(matrix, lower, upper):
        other_rows = np.setdiff1d(np.arange(len(lower)), parity_rows)
        result = _solve(
            objective[keep],
            lo[keep],
            hi[keep],
            matrix[other_rows][:, keep],
            lower[other_rows],
            upper[other_rows],
            deadline,
        )
        if result.x is None:
            return None, result
        answer = np.zeros(count)
        answer[keep] = np.rint(result.x)
        return answer, result

    relaxed_answer, relaxed = generated(relaxed_solve)
    stats["relaxed_status"] = int(relaxed.status)
    if relaxed.get("mip_dual_bound") is not None:
        stats["relaxed_bound"] = float(relaxed.mip_dual_bound)
    residue_options = [
        ("current", np.array([_distance(initial[a], initial[b]) for a, b, _ in segments]) % 2)
    ]
    if relaxed_answer is not None:
        stats["relaxed_length"] = int(objective @ relaxed_answer)
        parity = [int(owner is None) for _, owner in sorted(wires.items())]
        residues = _parity_residues(nodes, segments, blocks, paths, parity, relaxed_answer[lengths])
        stats["parity_flips"] = int(np.sum(residues != relaxed_answer[lengths] % 2))
        residue_options.insert(0, ("relaxed", residues))
    for source, residues in residue_options:
        answer, result = restricted(residues)
        if answer is not None:
            break
    stats |= dict(
        solver_status=int(result.status), solver_message=str(result.message), residues=source
    )
    if answer is None:
        return None, stats
    owner = {v: center for center, points in blocks.items() for v in (center, *points)}
    groups = {}
    for i, path in enumerate(paths):
        for v in (path[0], path[-1]):
            groups.setdefault(owner.get(v, v), set()).add(i)
    released = 0
    for group in sorted(map(sorted, groups.values())):
        if not polish or time.monotonic() >= deadline:
            break
        better, result = restricted(answer[lengths] % 2, group)
        if better is not None and objective @ better < objective @ answer:
            answer = better
        released += 1
        if result.status != 0:
            stats |= dict(solver_status=int(result.status), solver_message=str(result.message))
    stats |= dict(
        released_groups=released,
        generation_rounds=rounds,
        retained_separation_rows=int(active.sum()),
    )
    matrix, lower, upper = current()
    assert (answer >= lo).all() and (answer <= hi).all()
    assert (matrix @ answer >= lower).all() and (matrix @ answer <= upper).all()
    assert (slack(answer) >= 0).all()
    sites = {v: (int(answer[j]), int(answer[j + 1])) for v, j in index.items()}
    return (sites, reduced, steps), stats | {"unit_length": int(objective @ answer)}


def _distance(a, b):
    return max(abs(b[0] - a[0]), abs(b[1] - a[1]), abs(sum(b) - sum(a)))


def _solve(objective, lo, hi, matrix, lower, upper, deadline):
    options = {
        "time_limit": max(0.0, deadline - time.monotonic()),
        "threads": int(os.environ.get("OMP_NUM_THREADS", "1")),
    }
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", "Unrecognized options", RuntimeWarning)
        return milp(
            objective,
            integrality=np.ones(len(objective)),
            bounds=Bounds(lo, hi),
            constraints=LinearConstraint(matrix, lower, upper),
            options=options,
        )


def _parity_residues(nodes, segments, blocks, paths, parity, target):
    """Segment lengths mod 2 closest to ``target`` that give every wire its parity.

    Coordinates mod 2 are affine in the residues along a spanning forest of
    the drawing, so only edges closing a cycle and the wire parities
    constrain the residues. That small GF(2) system is reduced with the
    longest target segments as pivots; all other segments keep their target
    residue. Rows are bit masks over segments.
    """
    bit = np.empty(len(segments), dtype=np.int64)
    bit[np.argsort(-target, kind="stable")] = np.arange(len(segments))
    neighbours = {v: [] for v in nodes}
    for i, (a, b, (dq, dr)) in enumerate(segments):
        m = 1 << int(bit[i])
        label = (m if dq % 2 else 0, m if dr % 2 else 0, 0, 0)
        neighbours[a].append((b, label))
        neighbours[b].append((a, label))
    for center, points in blocks.items():
        for atom, (pq, pr) in points.items():
            label = (0, 0, pq % 2, pr % 2)
            neighbours[center].append((atom, label))
            neighbours[atom].append((center, label))
    rows, known = [], {}
    for root in nodes:
        if root in known:
            continue
        known[root] = (0, 0, 0, 0)
        queue = [root]
        for u in queue:
            for w, label in neighbours[u]:
                reach = tuple(x ^ y for x, y in zip(known[u], label))
                if w not in known:
                    known[w] = reach
                    queue.append(w)
                else:
                    closing = tuple(x ^ y for x, y in zip(reach, known[w]))
                    rows += [(closing[0], closing[2]), (closing[1], closing[3])]
    start = 0
    for path, value in zip(paths, parity, strict=True):
        rows.append((sum(1 << int(bit[k]) for k in range(start, start + len(path) - 1)), value))
        start += len(path) - 1
    pivots = {}
    for mask, value in rows:
        for p in [p for p in pivots if mask >> p & 1]:
            mask ^= pivots[p][0]
            value ^= pivots[p][1]
        if not mask:
            assert not value, "inconsistent parity equations"
            continue
        p = (mask & -mask).bit_length() - 1
        for q, (m, v) in pivots.items():
            if m >> p & 1:
                pivots[q] = (m ^ mask, v ^ value)
        pivots[p] = (mask, value)
    residues = np.rint(target).astype(np.int64) % 2
    free = sum(1 << int(bit[k]) for k in np.flatnonzero(residues))
    segment_of = np.argsort(bit)
    for p, (mask, value) in pivots.items():
        residues[segment_of[p]] = value ^ (bin(mask & free & ~(1 << p)).count("1") & 1)
    return residues


def improve(drawing, wires, blocks, stats, passes=3, *, deadline=None):
    """Yield each improved drawing and the final compaction report.

    Each pass re-derives separation supports from the previous geometry and
    is accepted only when the total wire length decreases. Up to ``passes``
    cheap passes run until one fails to improve; a polishing pass follows. The certified
    constructive realization is retained when no improvement is returned.
    """
    if deadline is None:
        deadline = time.monotonic() + 900

    def total(d):
        sites, paths, _ = d
        return sum(
            max(
                abs(sites[b][0] - sites[a][0]),
                abs(sites[b][1] - sites[a][1]),
                abs(sum(sites[b]) - sum(sites[a])),
            )
            for path in paths
            for a, b in pairwise(path)
        )

    best, length = drawing, total(drawing)
    stats = dict(stats, initial_length=length, compaction_passes=0, passes=[])
    polish = False
    for k in range(passes + 1):
        # Cheap passes first; the slower polishing pass runs once they settle.
        polish = polish or k == passes
        result, more = separate(best, wires, blocks, deadline, polish)
        stats["passes"].append(more | dict(polish=polish))
        if result is None:
            stats["compaction_stop"] = more.get("status", "no_incumbent")
            break
        sites, paths, directions = result
        # Keep every original vertex (dummies included) so the drawing stays complete.
        merged = dict(best[0])
        merged.update(sites)
        candidate = (merged, paths, directions)
        new = total(candidate)
        stats["compaction_passes"] += 1
        improved = new < length
        if improved:
            best, length = candidate, new
            stats["final_length"] = length
            yield best, dict(stats, passes=list(stats["passes"]))
        if polish or more["solver_status"] != 0:
            break
        polish = not improved
    stats["final_length"] = length
    yield best, stats
