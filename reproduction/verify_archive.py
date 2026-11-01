"""Check archived data integrity and independently recompute reported summaries.

This step reads exported results only. It does not compile graphs, run benchmarks,
evolve quantum states, or render figures. Those are separate activities.
"""

import argparse
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load(root, name):
    return json.loads((root / "data" / name).read_text())


def fit(points, low, high):
    rows = [(p["n"], p["atoms"]["median"]) for p in points if low <= p["n"] <= high]
    require(len(rows) >= 2, "not enough scaling points")
    a = math.fsum(n**4 for n, _ in rows)
    b = math.fsum(n**3 for n, _ in rows)
    c = math.fsum(n**2 for n, _ in rows)
    d = math.fsum(n * n * y for n, y in rows)
    e = math.fsum(n * y for n, y in rows)
    determinant = a * c - b * b
    require(determinant > 0, "singular scaling fit")
    return {
        "quadratic": (d * c - e * b) / determinant,
        "linear": (a * e - b * d) / determinant,
        "points": len(rows),
        "range": [min(n for n, _ in rows), max(n for n, _ in rows)],
    }


def source_optimum(source):
    ids = [n["id"] for n in source["nodes"]]
    best = 0
    for mask in range(1 << len(ids)):
        selected = {v for i, v in enumerate(ids) if mask >> i & 1}
        if not any(a in selected and b in selected for a, b in source["edges"]):
            best = max(best, len(selected))
    return best


def verify(root=ROOT):
    manifest = json.loads((root / "manifest.json").read_text())
    require(manifest["schema_version"] == 1, "unsupported manifest")
    for record in manifest["files"]:
        path = root / record["path"]
        require(path.resolve().is_relative_to(root.resolve()), "path outside archive")
        require(
            hashlib.sha256(path.read_bytes()).hexdigest() == record["sha256"],
            f"hash mismatch: {record['path']}",
        )
    expected = manifest["reported_checks"]
    example = load(root, "mis-figures.json")["maps"]["Example"]
    count = expected["example"]
    require(len(example["source"]["nodes"]) == count["source_vertices"], "source count")
    # The figure export uses position instead of xy, but source_optimum needs only IDs and edges.
    source = example["source"] | {
        "edges": [(e["source"], e["target"]) for e in example["source"]["edges"]]
    }
    require(source_optimum(source) == count["source_mis"], "example source optimum")
    require(len(example["grid"]["nodes"]) == count["crossing_atoms"], "crossing atom count")
    require(len(example["mapped"]["nodes"]) == count["planarization_atoms"], "planar atom count")

    methods = load(root, "mis-runtime.json")["methods"]
    fits = {}
    low, high = expected["scaling"]["range"]
    for method in ("construction", "planarization"):
        result = fit(methods[method]["cubic"]["points"], low, high)
        target = expected["scaling"][method]
        require(
            round(result["quadratic"], 2) == target["quadratic_rounded"], method + " quadratic fit"
        )
        require(round(result["linear"]) == target["linear_rounded"], method + " linear fit")
        fits[method] = result

    graphs = load(root, "mis-large-graphs.json")["rows"]
    wanted = expected["dynamics"]
    require(len(graphs) == wanted["source_graphs"], "simulation source-graph count")
    optima = {g["instance"]: source_optimum(g["source"]) for g in graphs}
    require(all(optima[g["instance"]] == len(g["mis"]) for g in graphs), "source MIS labels")
    curves = load(root, "mis-large.json")["dynamics"]
    require(len(curves) == wanted["curves"], "simulation curve count")
    paired = {}
    for curve in curves:
        require(curve["instance"] in optima, "unrecognized simulation source")
        require(sorted(p["T"] for p in curve["points"]) == wanted["times_us"], "sweep times")
        for point in curve["points"]:
            require(
                all(
                    math.isfinite(point[k]) and 0 <= point[k] <= 1
                    for k in ("p_v", "P_succ", "P_indep")
                ),
                "invalid probability",
            )
            key = curve["instance"], curve["delta"], point["T"]
            record = paired.setdefault(key, {})
            require(curve["kind"] not in record, "duplicate simulation observation")
            record[curve["kind"]] = point
    require(len(paired) == wanted["paired_conditions"], "paired simulation count")
    ratios = {}
    for (_, delta, _), pair in paired.items():
        require(set(pair) == {"tri", "kings"}, "unpaired lattice results")
        require(0 < pair["tri"]["p_v"] < pair["kings"]["p_v"], "violation comparison")
        require(pair["tri"]["P_succ"] > pair["kings"]["P_succ"], "decoded probability comparison")
        ratios.setdefault(str(delta), []).append(pair["kings"]["p_v"] / pair["tri"]["p_v"])
    reductions = {
        key: math.exp(math.fsum(map(math.log, values)) / len(values))
        for key, values in ratios.items()
    }
    require(
        {k: round(v, 1) for k, v in reductions.items()}
        == wanted["geometric_mean_violation_reduction_rounded"],
        "reported geometric means",
    )
    return {
        "passed": True,
        "scope": "archived exports and reported arithmetic only",
        "files_checked": len(manifest["files"]),
        "example": count,
        "scaling_fits": fits,
        "paired_simulation_conditions": len(paired),
        "geometric_mean_violation_reduction": reductions,
        "source_mis_sizes": optima,
        "not_included": manifest["not_included"],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, help="save the check results as JSON")
    args = parser.parse_args()
    try:
        result = verify()
    except (ValueError, KeyError, OSError) as error:
        parser.exit(2, f"FAIL: {error}\n")
    text = json.dumps(result, indent=2) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(text)
    print(text, end="")


if __name__ == "__main__":
    main()
