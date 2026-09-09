"""Exact integer geometry for primitive triangular-lattice core interfaces."""

from functools import cmp_to_key
from itertools import combinations, product

PINS = ("p1", "p2", "p3", "p4")
STEPS = ((-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0))
CLOSE = ((0, 0),) + STEPS


def add(a, b):
    return a[0] + b[0], a[1] + b[1]


def sub(a, b):
    return a[0] - b[0], a[1] - b[1]


def scale(k, a):
    return k * a[0], k * a[1]


def norm2(a):
    return a[0] * a[0] + a[0] * a[1] + a[1] * a[1]


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1]


def cross(a, b):
    return a[0] * b[1] - a[1] * b[0]


def _integer_multiple(direction, rhs):
    axis = 0 if direction[0] else 1
    value, remainder = divmod(rhs[axis], direction[axis])
    return value if remainder == 0 and scale(value, direction) == rhs else None


def positive_integer_solution(columns, rhs):
    """Solve a*k (+ b*l) = rhs for primitive directions and k,l >= 1.

    Nonparallel directions use exact determinants. Parallel primitive directions
    have b=a or b=-a, reducing to k+l=t or k-l=t without a search cutoff.
    """
    a = columns[0]
    if len(columns) == 1:
        k = _integer_multiple(a, rhs)
        return (k,) if k is not None and k >= 1 else None
    b = columns[1]
    determinant = cross(a, b)
    if determinant:
        k, remainder_k = divmod(cross(rhs, b), determinant)
        ell, remainder_l = divmod(cross(a, rhs), determinant)
        if remainder_k == remainder_l == 0 and k >= 1 and ell >= 1:
            return k, ell
        return None
    total = _integer_multiple(a, rhs)
    if total is None:
        return None
    if a == b:
        return (1, total - 1) if total >= 2 else None
    k = max(1, total + 1)
    return k, k - total


def ray_atom_violation(pin, direction, sites):
    for atom, point in sorted(sites.items()):
        for displacement in CLOSE:
            indices = positive_integer_solution((direction,), sub(add(point, displacement), pin))
            if indices is None:
                continue
            k = indices[0]
            # The first ray atom must attach to its own pin, and only that pin.
            if point == pin and k == 1 and norm2(displacement) == 1:
                continue
            return {"atom": atom, "ray_index": k, "distance_squared": norm2(displacement)}
    return None


def ray_pair_violation(p, d, q, e):
    for displacement in CLOSE:
        indices = positive_integer_solution((d, scale(-1, e)), add(sub(q, p), displacement))
        if indices is not None:
            k, ell = indices
            left, right = add(p, scale(k, d)), add(q, scale(ell, e))
            return {
                "indices": [k, ell],
                "sites": [left, right],
                "distance_squared": norm2(sub(left, right)),
            }
    return None


def strict_support(point, cloud):
    """Return a strict exposing linear functional, rejecting hull-edge interiors.

    All candidate edge normals whose closed halfplanes contain the cloud are
    summed. At a strict vertex this sum lies inside its normal cone. Verify the
    resulting strict margins explicitly, so a hull algorithm is unnecessary.
    """
    vectors = sorted({sub(p, point) for p in cloud if p != point})
    normals = []
    for v in vectors:
        for normal in ((v[1], -v[0]), (-v[1], v[0])):
            if all(dot(normal, w) >= 0 for w in vectors):
                normals.append(normal)
    normal = tuple(sum(n[i] for n in normals) for i in (0, 1))
    margin = min((dot(normal, v) for v in vectors), default=0)
    return {"passed": margin > 0, "normal_in_axial_dual": normal, "minimum_strict_margin": margin}


def cyclic_order(interfaces):
    total = tuple(sum(p[i] for p in interfaces) for i in (0, 1))
    vectors = [sub(scale(4, p), total) for p in interfaces]

    def compare(i, j):
        a, b = vectors[i], vectors[j]
        half_a = 0 if a[1] > 0 or a[1] == 0 and a[0] >= 0 else 1
        half_b = 0 if b[1] > 0 or b[1] == 0 and b[0] >= 0 else 1
        if half_a != half_b:
            return -1 if half_a < half_b else 1
        determinant = cross(a, b)
        return -1 if determinant > 0 else (1 if determinant < 0 else 0)

    return tuple(sorted(range(4), key=cmp_to_key(compare)))


def geometry_certificate(sites, rays):
    """Check G1-G4 separately for the core and its four infinite straight rays."""
    if set(rays) != set(PINS) or not set(PINS) <= set(sites):
        raise ValueError("geometry requires four existing distinct named pins and rays")
    rays = {p: tuple(rays[p]) for p in PINS}
    if any(ray not in STEPS or any(type(v) is not int for v in ray) for ray in rays.values()):
        raise ValueError("geometry rays must be integer triangular unit steps")
    interfaces = {p: add(sites[p], rays[p]) for p in PINS}
    points = list(interfaces.values())
    cloud = list(sites.values()) + points
    supports = {p: strict_support(interfaces[p], cloud) for p in PINS}
    order = cyclic_order(points)
    total = tuple(sum(p[i] for p in points) for i in (0, 1))
    margins = {}
    for pin in PINS:
        v, d = sub(scale(4, interfaces[pin]), total), rays[pin]
        margins[pin] = 2 * v[0] * d[0] + v[0] * d[1] + v[1] * d[0] + 2 * v[1] * d[1]
    core_conflicts = {}
    pair_conflicts = []
    for pin in PINS:
        conflict = ray_atom_violation(sites[pin], rays[pin], sites)
        if conflict is not None:
            core_conflicts[pin] = conflict
    for a, b in combinations(PINS, 2):
        conflict = ray_pair_violation(sites[a], rays[a], sites[b], rays[b])
        if conflict is not None:
            pair_conflicts.append({"pins": [a, b], **conflict})
    return {
        "rays": rays,
        "interfaces": interfaces,
        "ray_extent": "all integer steps k >= 1",
        "G1": {
            "passed": len(set(points)) == 4 and all(s["passed"] for s in supports.values()),
            "strict_supports": supports,
        },
        "G2": {
            "passed": all((order.index(a) - order.index(b)) % 4 == 2 for a, b in ((0, 2), (1, 3))),
            "counterclockwise_pin_cycle": [PINS[i] for i in order],
        },
        "G3": {"passed": min(margins.values()) > 0, "eight_times_outward_dot": margins},
        "G4": {
            "passed": not core_conflicts and not pair_conflicts,
            "method": "exact integer equations for collision and all six neighbor offsets",
            "core_conflicts": core_conflicts,
            "inter_ray_conflicts": pair_conflicts,
        },
    }


def canonical_geometry(sites):
    """Choose the first passing frame in lexicographic unit-direction order."""
    local = {(pin, d): ray_atom_violation(sites[pin], d, sites) for pin in PINS for d in STEPS}
    for directions in product(STEPS, repeat=4):
        if any(local[pin, d] is not None for pin, d in zip(PINS, directions, strict=True)):
            continue
        rays = dict(zip(PINS, directions, strict=True))
        result = geometry_certificate(sites, rays)
        if all(result[name]["passed"] for name in ("G1", "G2", "G3", "G4")):
            result["frame_selection"] = "lexicographically first passing tuple of four unit rays"
            return result
    raise ValueError("geometry has no valid G1-G4 unit-ray frame")
