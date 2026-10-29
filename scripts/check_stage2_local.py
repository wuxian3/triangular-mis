"""Exhaustive check of every local configuration of Stage 2.

Node check: each node type (copy with 1-3 axis directions, X25, CE9), every
combination of catalog shapes for its arms, each arm continued by a straight
connector ray of length R, with or without the parity patch.
Bend check: each pair of perpendicular drawing directions, corner kept (60),
bevelled or widened (120).
Each configuration must be an induced union of the intended paths and gadget
edges, and every ray's last point must be >=2 ahead, along the ray's axis, of
every other site, so the unchecked continuation touches nothing.
"""

from itertools import combinations, product

from crossing_lattice.lattice import RING, rotate
from planarization.ports import states
from planarization.scaffold import AXES, crossing
from planarization.verify.exact import edges_from_coordinates

R = 12


def proj(p, d):  # coordinate along an axis direction, signed
    return p[0] * d[0] + p[1] * d[1]


def check(base, chains):
    """base: name->site; chains: list of point lists (first point may be a base site)."""
    sites, expected = dict(base), set(edges_from_coordinates(base))
    inv = {p: a for a, p in base.items()}
    for i, pts in enumerate(chains):
        prev = inv.get(pts[0])
        if prev is None:
            prev = f"c{i}:0"
            sites[prev] = pts[0]
        for j, p in enumerate(pts[1:], 1):
            name = f"c{i}:{j}"
            sites[name] = p
            expected.add(tuple(sorted((prev, name))))
            prev = name
    if len(set(sites.values())) != len(sites):
        return False
    return set(map(lambda e: tuple(sorted(e)), edges_from_coordinates(sites))) == expected


def patched(path):
    path = list(path)
    p = path[3]
    d = (path[4][0] - p[0], path[4][1] - p[1])
    patch = [rotate(q, RING.index(d)) for q in ((1, -1), (2, -1))]
    path[4:5] = [(p[0] + q, p[1] + r) for q, r in patch]
    return path


def ray_clear(chains, rays):
    ok = True
    for i, d in rays:
        tip = chains[i][-1]
        others = [p for j, c in enumerate(chains) if j != i for p in c] + [
            p for p in chains[i][:-3]
        ]
        if not all(proj(tip, d) - proj(p, d) >= 2 for p in others):
            ok = False
    return ok


def node_configs():
    # copies
    branches = {
        (0, 1): [(0, i) for i in range(9)],
        (-1, 0): [(-i, 0) for i in range(9)],
        (1, 0): [(i, -i) for i in range(8)] + [(8, i) for i in range(-7, 1)],
    }
    for k in (1, 2, 3):
        for desired in combinations(AXES, k):
            desired = set(desired)
            if k == 1 or (k == 2 and all((-q, -r) in desired for q, r in desired)):
                paths = {d: [(i * d[0], i * d[1]) for i in range(9)] for d in desired}
            else:
                cands = []
                for swap, negate in product((False, True), repeat=2):

                    def tf(p):
                        q, r = p[::-1] if swap else p
                        return (-q, -r) if negate else (q, r)

                    avail = {tf(d): list(map(tf, path)) for d, path in branches.items()}
                    if desired <= avail.keys():
                        cands.append((sum(len(avail[d]) for d in desired), swap, negate, avail))
                paths = min(cands, key=lambda c: c[:3])[3]
            yield (
                f"copy{sorted(desired)}",
                {"root": (0, 0)},
                {d: ("root", paths[d]) for d in desired},
            )
    for kind in ("X25", "CE9"):
        from crossing_lattice import gadgets

        _, local, _, _, tips = crossing(kind)
        base = {a: p for a, p in local.items() if a.startswith("c:")}
        arms = {}
        for pin, (tip, (owner, d)) in zip(("p1", "p2", "p3", "p4"), tips.items()):
            radial = list(gadgets.arms(kind)[pin]) + [(k * d[0], k * d[1]) for k in (7, 8)]
            first = (radial[1][0] - radial[0][0], radial[1][1] - radial[0][1])
            delta = (radial[-1][0] - radial[0][0], radial[-1][1] - radial[0][1])
            n = max(abs(delta[0]), abs(delta[1]), abs(sum(delta)))
            if n > 0 and delta == (n * first[0], n * first[1]):
                radial = [
                    (radial[0][0] + j * first[0], radial[0][1] + j * first[1]) for j in range(n + 1)
                ]
            arms[d] = ("c:" + pin, radial)
        yield kind, base, arms


total = bad = 0
for name, base, arms in node_configs():
    dirs = sorted(arms)
    cats = {d: list(states(base, arms[d][0], arms[d][1]).values()) for d in dirs}
    for choice in product(*(cats[d] for d in dirs)):
        for patch in product((False, True), repeat=len(dirs)):
            chains, rays = [], []
            for d, arm, pt in zip(dirs, choice, patch):
                end = arm[-1]
                ray = [(end[0] + t * d[0], end[1] + t * d[1]) for t in range(R + 1)]
                full = list(arm) + ray[1:]
                if pt:
                    k = len(arm) - 1
                    full = full[:k] + patched(full[k:])
                rays.append((len(chains), d))
                chains.append(full)
            total += 1
            if not (check(base, chains) and ray_clear(chains, rays)):
                bad += 1
                if bad < 5:
                    print("FAIL node", name, patch)
print("node configurations", total, "failures", bad)

# bends: raw path p - L*d ... p ... p + L*e, as in ports.construct
total = bad = 0
for d, e in product(AXES, repeat=2):
    if d == e or d == (-e[0], -e[1]):
        continue
    L = 12
    raw = [(-L * d[0] + j * d[0], -L * d[1] + j * d[1]) for j in range(L)] + [
        (j * e[0], j * e[1]) for j in range(L + 1)
    ]
    c = L
    sharp = (d[0] + e[0], d[1] + e[1]) in RING  # 120-degree lattice turn
    variants = {"keep": raw} if not sharp else {}
    if sharp:
        variants["bevel"] = [p for i, p in enumerate(raw) if i != c]
        variants["wide"] = [
            (raw[i - 1][0] + raw[i + 1][0] - p[0], raw[i - 1][1] + raw[i + 1][1] - p[1])
            if i == c
            else p
            for i, p in enumerate(raw)
            if i not in (c - 1, c + 1)
        ]
    for v, path in variants.items():
        total += 1
        ok = check({}, [path])
        # both ends far from the rest of the path along their own axis
        ok &= all(proj(path[0], (-d[0], -d[1])) - proj(p, (-d[0], -d[1])) >= 2 for p in path[3:])
        ok &= all(proj(path[-1], e) - proj(p, e) >= 2 for p in path[:-3])
        if not ok:
            bad += 1
            print("FAIL bend", d, e, v)
print("bend configurations", total, "failures", bad)
