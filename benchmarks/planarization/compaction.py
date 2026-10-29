"""Time the compaction stage alone on the scaffold of random graphs.

    python benchmarks/planarization/compaction.py \
        --families cubic reg5 gnp50 --sizes 12 16 20 24 --seconds 300

Prints one JSON line per graph: the scaffold's total wire length and the
(seconds, length) of every improved drawing, on the largest component.
"""

import argparse
import json
import sys
import time
from pathlib import Path

import networkx as nx

sys.path.insert(0, str(Path(__file__).resolve().parent))
from instances import FAMILIES, instance

from planarization.compaction import improve
from planarization.compiler import fewest_crossings
from planarization.scaffold import scaffold


def measure(family, n, seed, seconds):
    graph = instance(family, n, seed)
    graph = graph.subgraph(max(nx.connected_components(graph), key=len)).copy()
    relabeled, _ = fewest_crossings(graph)[0]
    drawing, blocks, _, _, wires, _ = scaffold(relabeled)
    start = time.monotonic()
    steps, stats = [], {}
    for _, stats in improve(drawing, wires, blocks, {}, deadline=start + seconds):
        if not steps or stats.get("final_length") != steps[-1][1]:
            steps.append((round(time.monotonic() - start, 1), stats.get("final_length")))
    return dict(
        family=family,
        n=n,
        seed=seed,
        largest_component=len(graph),
        initial=stats["initial_length"],
        steps=steps,
        stop=stats.get("compaction_stop"),
    )


def main():
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--families", nargs="+", default=["cubic", "reg5", "gnp50"], choices=FAMILIES
    )
    parser.add_argument("--sizes", nargs="+", type=int, default=[12, 16, 20, 24])
    parser.add_argument("--seeds", nargs="+", type=int, default=[0])
    parser.add_argument("--seconds", type=float, default=300)
    args = parser.parse_args()
    for family in args.families:
        for n in args.sizes:
            for seed in args.seeds:
                print(json.dumps(measure(family, n, seed, args.seconds)), flush=True)


if __name__ == "__main__":
    main()
