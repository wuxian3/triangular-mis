"""Verify built-wheel installation independently of any source checkout."""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    wheels = sorted((ROOT / "dist").glob("triangular_mis-*.whl"))
    if len(wheels) != 1:
        raise SystemExit("FAIL: build exactly one wheel in dist before checking")
    env = {
        key: value for key, value in os.environ.items() if key not in {"PYTHONPATH", "PYTHONHOME"}
    }
    with tempfile.TemporaryDirectory(prefix="triangular-mis-wheel-") as directory:
        work = Path(directory)
        venv = work / "venv"
        subprocess.run([sys.executable, "-m", "venv", str(venv)], check=True, env=env)
        interpreter = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        command = venv / ("Scripts/triangular-mis.exe" if os.name == "nt" else "bin/triangular-mis")
        subprocess.run(
            [
                str(interpreter),
                "-I",
                "-m",
                "pip",
                "install",
                "--no-index",
                "--no-deps",
                str(wheels[0]),
            ],
            check=True,
            cwd=work,
            env=env,
        )
        result = subprocess.run(
            [str(command), "demo", "--out", "demo"],
            check=True,
            cwd=work,
            env=env,
            capture_output=True,
            text=True,
        )
        solution = json.loads((work / "demo/solution.json").read_text())
        if solution != {"size": 2, "selected": ["a", "c"], "optimal": True}:
            raise SystemExit("FAIL installed wheel returned the wrong MIS")
        ElementTree.parse(work / "demo/layout.svg")
        # Exercise packaged cells and installed mapping commands outside the
        # checkout, without globally solving a graph larger than the default cap.
        source = {
            "problem_kind": "mis",
            "graph": {"nodes": ["a", "b", "c"], "edges": [["a", "b"], ["b", "c"]]},
        }
        (work / "source.json").write_text(json.dumps(source), encoding="utf-8")
        (work / "chosen.json").write_text(json.dumps({"selected": ["a", "c"]}), encoding="utf-8")
        for profile, options, optimum, rewrites in [
            ("compact", [], 56, 3),
            ("baseline", ["--profile", "baseline"], 242, 3),
            ("compact", ["--optimize"], 5, 0),
        ]:
            for arguments in [
                ["compile", "source.json", *options, "--out", "compiled"],
                ["encode", "compiled/mapped.json", "chosen.json", "--out", "physical.json"],
                ["decode", "compiled/mapped.json", "physical.json", "--out", "recovered.json"],
            ]:
                subprocess.run(
                    [str(interpreter), "-I", "-m", "crossing_lattice", *arguments],
                    check=True,
                    cwd=work,
                    env=env,
                    capture_output=True,
                    text=True,
                )
            physical = json.loads((work / "physical.json").read_text())
            recovered = json.loads((work / "recovered.json").read_text())
            if physical["size"] != optimum or recovered != {
                "selected": ["a", "c"],
                "size": 2,
                "physical_size": optimum,
                "offset": optimum - 2,
            }:
                raise SystemExit(f"FAIL installed {profile} compiler/decoder round trip")
            subprocess.run(
                [
                    str(interpreter),
                    "-I",
                    "-m",
                    "crossing_lattice",
                    "decode",
                    "compiled/mapped.json",
                    "physical.json",
                    "--trace",
                    "--out",
                    "traced.json",
                ],
                check=True,
                cwd=work,
                env=env,
                capture_output=True,
                text=True,
            )
            traced = json.loads((work / "traced.json").read_text())
            trace = traced.pop("trace")
            if (
                traced != recovered
                or trace["profile"] != profile
                or len(trace["rewrites"]) != rewrites
                or trace["logical_size"] != optimum - (9 if rewrites else 0)
                or [c["source"] for c in trace["chains"] if c["decoded_selected"]] != ["a", "c"]
            ):
                raise SystemExit(f"FAIL installed {profile} extraction trace")
        location = subprocess.check_output(
            [
                str(interpreter),
                "-I",
                "-c",
                "import crossing_lattice; print(crossing_lattice.__file__)",
            ],
            cwd=work,
            env=env,
            text=True,
        )
        if not Path(location.strip()).resolve().is_relative_to(venv.resolve()):
            raise SystemExit("FAIL package imported from outside isolated environment")
        print(result.stdout.strip())
        print("PASS wheel installation outside source tree; no runtime dependencies")
        print("PASS installed compact, baseline and optimized compile/encode/decode")
        print("PASS installed optional extraction traces and console command")


if __name__ == "__main__":
    main()
