"""Map random graphs under a time limit and compare with the crossing-lattice mapping.

    python benchmarks/planarization/benchmark.py run out.json \
        --families cubic reg5 --sizes 12 16 --seeds 0 1
    python benchmarks/planarization/benchmark.py exact out.json
    python benchmarks/planarization/benchmark.py summary out.json

Every instance compiles in its own process group. The mapper publishes a
certified checkpoint whenever it improves; at the soft limit it returns, and
at the hard limit the process is killed and the last complete checkpoint is
kept. ``run`` resumes an existing file and skips finished rows. ``exact``
then checks the MIS offset of small maps with the exact oracle.
"""

import argparse
import json
import os
import platform
import signal
import subprocess
import sys
import time
from importlib.metadata import version
from multiprocessing.pool import ThreadPool
from pathlib import Path
from statistics import median

sys.path.insert(0, str(Path(__file__).resolve().parent))
from instances import FAMILIES, instance

HARD_EXTRA_SECONDS = 60
EXACT_SECONDS = 60
EXACT_VERTEX_LIMIT = 2000


def rows(families, sizes, seeds):
    out = []
    for family in families:
        for n in sizes:
            for seed in seeds:
                g = instance(family, n, seed)
                out.append(
                    dict(
                        id=f"{family}-{n}-{seed}",
                        family=family,
                        n=n,
                        seed=seed,
                        m=g.number_of_edges(),
                        nodes=list(map(str, g)),
                        edges=sorted([str(a), str(b)] for a, b in g.edges),
                        status="not_run",
                    )
                )
    return out


def worker(action, row):
    """Runs in the child process; prints one JSON line per result."""
    from planarization.verify import edges_from_coordinates, maximum_independent_set

    if action == "compile":
        from crossing_lattice.graph import Graph
        from planarization import map_graph

        source = Graph(tuple(row["nodes"]), tuple(map(tuple, row["edges"])))
        start = time.monotonic()

        def publish(result):
            coordinates, _, _, certificate = result
            line = dict(
                status="certified",
                seconds=time.monotonic() - start,
                atoms=len(coordinates),
                certificate=certificate,
            )
            if len(coordinates) <= EXACT_VERTEX_LIMIT:
                line["coordinates"] = coordinates
            print(json.dumps(line), flush=True)

        map_graph(source, deadline=start + row["seconds"], on_result=publish)
        return
    start = time.monotonic()
    alpha = len(maximum_independent_set(row["nodes"], row["edges"]))
    coordinates = {a: tuple(p) for a, p in row["coordinates"].items()}
    actual = len(
        maximum_independent_set(
            coordinates, edges_from_coordinates(coordinates), max_vertices=len(coordinates)
        )
    )
    offset = row["certificate"]["offset"]
    print(
        json.dumps(
            dict(
                status="passed" if actual == alpha + offset else "failed",
                source_mis=alpha,
                physical_mis=actual,
                seconds=time.monotonic() - start,
            )
        ),
        flush=True,
    )


def execute(action, row, soft, hard):
    """Run ``worker`` in a child; keep its last complete line if it must be killed."""
    start = time.monotonic()
    process = subprocess.Popen(
        [sys.executable, __file__, "worker", action],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )
    try:
        stdout, stderr = process.communicate(json.dumps(dict(row, seconds=soft)), timeout=hard)
        termination = "returned"
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        stdout, stderr = process.communicate()
        termination = "hard_timeout"
    lines = [line for line in stdout.split("\n")[:-1] if line]
    if not lines:
        status = "error" if termination == "returned" and process.returncode else "timeout"
        return dict(status=status, seconds=time.monotonic() - start, error=stderr[-2000:])
    return json.loads(lines[-1]) | dict(seconds=time.monotonic() - start, termination=termination)


def compare(certificate):
    """Atoms of the crossing-lattice map and of the planarization maps alone."""
    grid = ours = 0
    for report in certificate["component_reports"].values():
        if "isolated" in report:
            grid, ours = grid + 1, None if ours is None else ours + 1
            continue
        # An early checkpoint may predate the optimized grid.
        grid += min(r["atoms"] for label, r in report.items() if label.startswith("grid"))
        mapped = [
            r["atoms"]
            for label, r in report.items()
            if not label.startswith("grid") and r.get("status") == "certified"
        ]
        ours = None if ours is None or not mapped else ours + min(mapped)
    return grid, ours


def run(path, args):
    settings = dict(
        soft_seconds=args.seconds,
        hard_seconds=args.seconds + HARD_EXTRA_SECONDS,
        platform=platform.platform(),
        python=platform.python_version(),
        packages={p: version(p) for p in ("networkx", "numpy", "scipy")},
        threads=os.environ.get("OMP_NUM_THREADS"),
    )
    data = json.loads(path.read_text()) if path.exists() else dict(settings=settings, rows=[])
    if data["settings"]["soft_seconds"] != args.seconds:
        raise SystemExit(f"{path} was run with a different time limit; use a new file")
    known = {r["id"] for r in data["rows"]}
    data["rows"] += [r for r in rows(args.families, args.sizes, args.seeds) if r["id"] not in known]
    pending = [r for r in data["rows"] if r["status"] in ("not_run", "error")]

    def save():
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(data, indent=1) + "\n")
        temporary.replace(path)

    def one(row):
        result = execute("compile", row, settings["soft_seconds"], settings["hard_seconds"])
        if result["status"] == "certified":
            result["grid_optimized"], result["ours"] = compare(result["certificate"])
            result["shape"] = "+".join(result["certificate"]["shapes"].values())
        return row, result

    save()
    with ThreadPool(args.workers) as pool:
        for row, result in pool.imap_unordered(one, pending):
            row.update(result)
            save()
            print(
                row["id"],
                row["status"],
                row.get("atoms", ""),
                row.get("grid_optimized", ""),
                round(row["seconds"], 1),
                flush=True,
            )


def exact(path, _args):
    data = json.loads(path.read_text())
    for row in data["rows"]:
        if row["status"] != "certified" or "exact" in row or "coordinates" not in row:
            continue
        row["exact"] = execute("exact", row, EXACT_SECONDS, EXACT_SECONDS)
        path.write_text(json.dumps(data, indent=1) + "\n")
        print(row["id"], row["exact"]["status"], flush=True)


def summary(path, _args):
    data = json.loads(path.read_text())
    print("| family | n | certified | atoms | grid | ours alone | ours used | seconds | exact |")
    print("|---|---|---|---|---|---|---|---|---|")
    groups = {}
    for row in data["rows"]:
        groups.setdefault((row["family"], row["n"]), []).append(row)
    for (family, n), group in sorted(
        groups.items(), key=lambda k: (FAMILIES.index(k[0][0]), k[0][1])
    ):
        done = [r for r in group if r["status"] == "certified"]
        ours = [r["ours"] for r in done if r["ours"] is not None]
        used = sum(r["ours"] is not None and r["ours"] < r["grid_optimized"] for r in done)
        checked = [r["exact"]["status"] for r in done if "exact" in r]

        def mid(values, fmt="{:.0f}"):
            return fmt.format(median(values)) if values else "--"

        print(
            f"| {family} | {n} | {len(done)}/{len(group)} | {mid([r['atoms'] for r in done])} "
            f"| {mid([r['grid_optimized'] for r in done])} | {mid(ours)} | {used}/{len(done)} "
            f"| {mid([r['seconds'] for r in done], '{:.1f}')} "
            f"| {checked.count('passed')}/{len(checked)} |"
        )


def main():
    if sys.argv[1:2] == ["worker"]:
        worker(sys.argv[2], json.load(sys.stdin))
        return
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("action", choices=("run", "exact", "summary"))
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--families", nargs="+", default=["cubic", "reg5", "gnp25", "gnp50"], choices=FAMILIES
    )
    parser.add_argument("--sizes", nargs="+", type=int, default=[8, 12, 16, 20, 24])
    parser.add_argument("--seeds", nargs="+", type=int, default=[0, 1, 2])
    parser.add_argument("--seconds", type=float, default=120, help="soft limit per instance")
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    dict(run=run, exact=exact, summary=summary)[args.action](args.output, args)


if __name__ == "__main__":
    main()
