"""Fixed-boundary MIS tables and the CE9/X25 tensor contract.

Adapted from tools/certify_gadgets.py of triangular-mis (Apache-2.0).
"""

from .exact import maximum_independent_set

PINS = ("p1", "p2", "p3", "p4")


def _reduce_values(values):
    rows = []
    for mask, value in enumerate(values):
        dominators = [
            s
            for s in range(16)
            if s != mask
            and s & mask == s
            and values[s] is not None
            and value is not None
            and values[s] >= value
        ]
        status = "infeasible" if value is None else ("dominated" if dominators else "retained")
        rows.append(
            {
                "reduction_status": status,
                "dominated_by": dominators,
                "reduced": value if status == "retained" else None,
            }
        )
    return rows


def boundary_table(nodes, edges):
    """All strict fixed-boundary optima, independently validated witnesses included."""
    nodes, edges = tuple(nodes), tuple(edges)
    if not set(PINS) <= set(nodes):
        raise ValueError("boundary table requires four existing named pins")
    rows = []
    for mask in range(16):
        fixed = {p: (mask >> i) & 1 for i, p in enumerate(PINS)}
        witness = maximum_independent_set(nodes, edges, fixed=fixed)
        if witness is not None:
            selected = set(witness)
            if (
                len(selected) != len(witness)
                or not selected <= set(nodes)
                or any(a in selected and b in selected for a, b in edges)
                or any((p in selected) != value for p, value in fixed.items())
            ):
                raise ValueError("independent oracle returned an invalid fixed-boundary witness")
        rows.append(
            {
                "mask": mask,
                "selected_pins": [p for p in PINS if fixed[p]],
                "raw": None if witness is None else len(witness),
                "witness": None if witness is None else list(witness),
            }
        )
    reductions = _reduce_values([row["raw"] for row in rows])
    return [{**row, **reduction} for row, reduction in zip(rows, reductions, strict=True)]


def verify_tensor_contract(physical_rows, target_rows, offset):
    """Check allowed-boundary and reduced identities from raw values, never cached fields."""
    physical = [row["raw"] for row in physical_rows]
    target = [row["raw"] for row in target_rows]
    if len(physical) != 16 or len(target) != 16:
        raise ValueError("tensor requires exactly 16 ordered boundary values")
    allowed = []
    for mask in range(16):
        p = max(physical[s] for s in range(16) if s & mask == s and physical[s] is not None)
        t = max(target[s] for s in range(16) if s & mask == s and target[s] is not None)
        if p - t != offset:
            raise ValueError(f"tensor allowed-boundary mismatch at mask {mask}: {p} - {t}")
        allowed.append({"mask": mask, "physical": p, "target": t, "offset": p - t})
    reduced_p, reduced_t = _reduce_values(physical), _reduce_values(target)
    finite_offsets = {}
    for mask, (p_row, t_row) in enumerate(zip(reduced_p, reduced_t, strict=True)):
        p, t = p_row["reduced"], t_row["reduced"]
        if (p is None) != (t is None) or (p is not None and p - t != offset):
            raise ValueError(f"tensor reduced-boundary mismatch at mask {mask}")
        if p is not None:
            finite_offsets[str(mask)] = p - t
    return {
        "passed": True,
        "allowed_boundaries": allowed,
        "finite_reduced_offsets": finite_offsets,
        "all_raw_entries_have_offset": all(
            (p is None and t is None) or (p is not None and t is not None and p - t == offset)
            for p, t in zip(physical, target, strict=True)
        ),
    }
