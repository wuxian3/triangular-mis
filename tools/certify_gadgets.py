"""Emit reproducible X25/CE9 certificates using only the Python standard library."""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from _exact_oracle import edges_from_coordinates, maximum_independent_set  # noqa: E402
from _gadget_geometry import PINS, canonical_geometry, geometry_certificate  # noqa: E402, F401

from crossing_lattice import gadgets  # noqa: E402

TARGET_NODES = (*PINS, "a", "b")
TARGET_EDGES = (("p1", "a"), ("a", "p3"), ("p2", "b"), ("b", "p4"))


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


def build_certificate():
    records = {}
    for kind, offset in (("X25", 7), ("CE9", 1)):
        sites = dict(gadgets.core(kind))
        if sites != dict(gadgets.core(kind, profile="baseline")):
            raise ValueError(f"{kind} cores differ between geometry profiles")
        edges = edges_from_coordinates(sites)
        target_edges = TARGET_EDGES + ((("p1", "p4"),) if kind == "CE9" else ())
        physical, target = boundary_table(sites, edges), boundary_table(TARGET_NODES, target_edges)
        records[kind] = {
            "coordinates": sites,
            "edges": edges,
            "target": {"nodes": TARGET_NODES, "edges": target_edges},
            "core_offset": offset,
            "physical_boundary": physical,
            "target_boundary": target,
            "tensor_contract": verify_tensor_contract(physical, target, offset),
            "geometry": canonical_geometry(sites),
        }
    return {
        "schema_version": 1,
        "passed": True,
        "pin_order": PINS,
        "scope": "Accepted X25 and CE9 cores; both packaged profiles use identical cores. "
        "Straight core rays are not the routed arms or outer cell interface.",
        "source": {
            "authority": "User-authorized figure digitization and independent construction; "
            "not original author machine records or supplemental definitions.",
            "data_sha256": {
                profile: gadgets.data_hash(profile=profile) for profile in gadgets.PROFILES
            },
        },
        "definitions": {
            "raw": "A(s) is the maximum cardinality with exactly the selected pins s; "
            "selected pins themselves count toward cardinality. Bit i names pin_order[i].",
            "infeasibility": "raw and witness are null exactly for infeasible fixed states.",
            "reduction": "A proper occupied-pin subset t dominates s when A(t) >= A(s), "
            "including equal values. reduced is null for dominated or infeasible "
            "states; reduction_status and the original raw value distinguish them.",
            "allowed": "F(B) = max(A(s) for s subset of B). All 16 F values differ by core_offset.",
            "G1": "Every first interface p_i+r_i is a strict hull vertex of cores plus interfaces.",
            "G2": "Channels p1-p3 and p2-p4 alternate around the four first interfaces.",
            "G3": "Each ray has positive Euclidean dot with interface minus their centroid; "
            "the triangular Gram matrix is used exactly, with margins multiplied by eight.",
            "G4": "Infinite integer rays avoid all core sites and extra core adjacency; only k=1 "
            "touches its matching pin. Distinct rays never coincide or become neighbors.",
        },
        "gadgets": records,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = build_certificate()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes((json.dumps(result, indent=2, sort_keys=True) + "\n").encode("utf-8"))
    print("PASS X25/CE9: 16 fixed and allowed boundaries each; reduced offsets 7/1; G1-G4")


if __name__ == "__main__":
    main()
