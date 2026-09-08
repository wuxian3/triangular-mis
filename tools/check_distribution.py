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
            [str(interpreter), "-I", "-m", "triangular_mis", "demo", "--out", "demo"],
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
        location = subprocess.check_output(
            [str(interpreter), "-I", "-c", "import triangular_mis; print(triangular_mis.__file__)"],
            cwd=work,
            env=env,
            text=True,
        )
        if not Path(location.strip()).resolve().is_relative_to(venv.resolve()):
            raise SystemExit("FAIL package imported from outside isolated environment")
        print(result.stdout.strip())
        print("PASS wheel installation outside source tree; no runtime dependencies")


if __name__ == "__main__":
    main()
