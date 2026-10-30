"""Regenerate and independently verify the paper's Figure 1 graph mappings.

Install this checkout and the verification/plotting dependencies scipy and
matplotlib. Add --planarization after following docs/planarization.md setup.
The source graph and coordinate hashes come from the manuscript's
data/mis-figures.json, maps.Example. No manuscript files are needed at runtime.
"""

import argparse
import hashlib
import json
import math
import subprocess
import time
from importlib.metadata import version
from itertools import combinations
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from scipy.optimize import Bounds, LinearConstraint, milp
from scipy.sparse import coo_array

from crossing_lattice.decode import decode
from crossing_lattice.graph import Graph
from crossing_lattice.optimization import optimize

ROOT = Path(__file__).resolve().parents[1]
EXPECTED = {
    "Crossing lattice": (
        510,
        241,
        "1d4c938ff9cf53cb4f18cf999feb50e54a148d3874e5cb90a471af39a5b60391",
    ),
    "Planarization": (343, 163, "e3997e347d3b1d554ed2921b41c93f81ecf1476159a928ca6a156817205b34c6"),
}


def write_json(path, payload):
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def exact_mis(graph):
    """Solve only the supplied graph, with no source answer or offset constraint."""
    index = {v: i for i, v in enumerate(graph.nodes)}
    columns = [index[v] for edge in graph.edges for v in edge]
    rows = [i for i, edge in enumerate(graph.edges) for _ in edge]
    matrix = coo_array(
        (
            np.ones(len(columns)),
            (np.asarray(rows, dtype=np.int32), np.asarray(columns, dtype=np.int32)),
        ),
        shape=(len(graph.edges), len(graph.nodes)),
    ).tocsc()
    result = milp(
        -np.ones(len(graph.nodes)),
        integrality=np.ones(len(graph.nodes)),
        bounds=Bounds(0, 1),
        constraints=LinearConstraint(matrix, -np.inf, 1),
        options={"time_limit": 30, "mip_rel_gap": 0},
    )
    if result.status != 0 or result.x is None or result.mip_gap > 1e-9:
        raise RuntimeError(f"Physical optimum not certified: {result.message}")
    selected = tuple(v for v, x in zip(graph.nodes, result.x, strict=True) if x > 0.5)
    if not graph.is_independent(selected) or abs(result.fun + len(selected)) > 1e-6:
        raise RuntimeError("Solver output failed independent-set or objective checks")
    return selected


def physical_graph(coords):
    """Reconstruct unit-distance adjacency independently of the compiler."""
    edges = []
    for a, b in combinations(coords, 2):
        dq, dr = coords[a][0] - coords[b][0], coords[a][1] - coords[b][1]
        if dq * dq + dq * dr + dr * dr == 1:
            edges.append((a, b))
    return Graph(tuple(coords), tuple(edges))


def draw(ax, graph, positions, selected, title, physical=False):
    for a, b in graph.edges:
        ax.plot(
            *zip(positions[a], positions[b], strict=True),
            color="#a4adb5",
            linewidth=0.55 if physical else 1.2,
            zorder=1,
        )
    for chosen, color in ((False, "#d5dbe0"), (True, "#0072b2")):
        nodes = [v for v in graph.nodes if (v in selected) == chosen]
        ax.scatter(
            [positions[v][0] for v in nodes],
            [positions[v][1] for v in nodes],
            s=9 if physical else 190,
            c=color,
            edgecolors="none",
            zorder=2,
        )
    if not physical:
        for v, (x, y) in positions.items():
            ax.annotate(v, (x, y), xytext=(8, 8), textcoords="offset points", fontsize=9)
    ax.set_title(title, fontsize=11, loc="left", pad=12)
    ax.set_aspect("equal")
    ax.set_anchor("N")
    ax.margins(0.13)
    ax.axis("off")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "output/paper-figure1")
    parser.add_argument("--planarization", action="store_true")
    args = parser.parse_args()
    output = args.out.resolve()
    output.mkdir(parents=True, exist_ok=True)
    source = Graph.from_dict(json.loads((ROOT / "examples/paper-figure1.json").read_text()))
    # Exhaust all 1024 source subsets independently of both compilers and HiGHS.
    source_alpha = max(
        mask.bit_count()
        for mask in range(1 << len(source.nodes))
        if source.is_independent(v for i, v in enumerate(source.nodes) if mask >> i & 1)
    )
    compiled = optimize(source)
    layouts = [("Crossing lattice", dict(compiled.coordinates), compiled.offset)]
    write_json(output / "source.json", source.to_dict())
    write_json(output / "crossing-mapping.json", compiled.to_dict())
    if args.planarization:
        from planarization import map_graph

        coords, _, _, certificate = map_graph(source, deadline=time.monotonic() + 30)
        write_json(output / "planarization-certificate.json", certificate)
        layouts.append(("Planarization", coords, certificate["offset"]))
    figure, axes = plt.subplots(1, 1 + len(layouts), figsize=(4 * (1 + len(layouts)), 4.4))
    results = []
    for ax, (name, coords, offset) in zip(axes[1:], layouts, strict=True):
        physical = physical_graph(coords)
        digest = hashlib.sha256(
            json.dumps(coords, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        expected_atoms, expected_offset, expected_hash = EXPECTED[name]
        if (len(physical.nodes), offset, digest) != (
            expected_atoms,
            expected_offset,
            expected_hash,
        ):
            raise RuntimeError(f"{name} differs from the paper's Figure 1 coordinates")
        selection = exact_mis(physical)
        if len(selection) - offset != source_alpha:
            raise RuntimeError(f"{name} MIS offset does not match the source optimum")
        if name == "Crossing lattice":
            recovered = decode(compiled, selection, with_trace=True)
            if recovered.size != source_alpha:
                raise RuntimeError("Decoded source optimum disagrees with exhaustive search")
            write_json(output / "decoded.json", recovered.to_dict())
        stem = name.lower().replace(" ", "-")
        write_json(output / f"{stem}-layout.json", coords)
        write_json(
            output / f"{stem}-optimum.json",
            {
                "selected": selection,
                "size": len(selection),
                "optimal": True,
                "solver": "SciPy/HiGHS",
            },
        )
        positions = {v: (q + r / 2, math.sqrt(3) * r / 2) for v, (q, r) in coords.items()}
        draw(
            ax,
            physical,
            positions,
            selection,
            f"{name}: {len(coords)} atoms\nMIS {len(selection)} = {source_alpha} + {offset}",
            physical=True,
        )
        results.append(
            {
                "method": name,
                "atoms": len(coords),
                "offset": offset,
                "physical_mis": len(selection),
                "coordinate_sha256": digest,
            }
        )
    positions = {
        v: (
            math.cos(2 * math.pi * i / len(source.nodes)),
            math.sin(2 * math.pi * i / len(source.nodes)),
        )
        for i, v in enumerate(source.nodes)
    }
    draw(
        axes[0],
        source,
        positions,
        recovered.selected,
        f"Paper input: {len(source.nodes)} vertices, {len(source.edges)} edges\nMIS {source_alpha}",
    )
    figure.text(
        0.5,
        0.025,
        "Blue marks an independently verified maximum independent set.",
        ha="center",
        fontsize=10,
    )
    figure.subplots_adjust(left=0.035, right=0.98, top=0.81, bottom=0.15, wspace=0.15)
    for ext in ("png", "svg", "pdf"):
        figure.savefig(output / f"input-output.{ext}", dpi=220)
    plt.close(figure)
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    write_json(
        output / "environment.json",
        {name: version(name) for name in ("triangular-mis", "numpy", "scipy", "matplotlib")},
    )
    write_json(
        output / "verification.json",
        {
            "base_commit": sha,
            "source_mis": source_alpha,
            "layouts": results,
            "passed": True,
            "scope": "Figure 1 graph compilation and classical verification; no annealing",
        },
    )
    print(json.dumps(results, indent=2))
    print("PASS Figure 1 coordinates, independent physical optima and crossing-grid decoding")
    print(output)


if __name__ == "__main__":
    main()
