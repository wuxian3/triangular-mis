"""Portable command surface for the independently usable foundation."""

import argparse
import json
from pathlib import Path

from .graph import Graph
from .lattice import induced_graph, layout_to_dict, parse_layout
from .render import render_svg
from .solver import solve_mis


def _json_text(payload: dict) -> str:
    return json.dumps(payload, indent=2, ensure_ascii=True, allow_nan=False) + "\n"


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _load(path: Path) -> object:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Unit-weight triangular MIS infrastructure")
    commands = parser.add_subparsers(dest="command", required=True)
    solve = commands.add_parser("solve", help="exact MIS of a validated source graph")
    solve.add_argument("input", type=Path)
    solve.add_argument("--out", type=Path)
    solve.add_argument("--max-vertices", type=int, default=80)
    render = commands.add_parser("render", help="render a native integer lattice layout")
    render.add_argument("input", type=Path)
    render.add_argument("--out", type=Path, required=True)
    demo = commands.add_parser("demo", help="solve and draw a native three-site path")
    demo.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == "solve":
            graph = Graph.from_dict(_load(args.input))
            solution = solve_mis(graph, max_vertices=args.max_vertices)
            text = _json_text(solution.to_dict())
            if args.out:
                _write(args.out, text)
            else:
                print(text, end="")
        elif args.command == "render":
            coordinates = parse_layout(_load(args.input))
            _write(args.out, render_svg(coordinates))
            print(f"PASS render atoms={len(coordinates)}")
        else:
            coordinates = {"a": (0, 0), "b": (1, 0), "c": (2, 0)}
            graph = induced_graph(coordinates)
            solution = solve_mis(graph)
            outputs = {
                "graph.json": _json_text(graph.to_dict()),
                "layout.json": _json_text(layout_to_dict(coordinates)),
                "solution.json": _json_text(solution.to_dict()),
                "layout.svg": render_svg(coordinates, selected=solution.selected),
            }
            for name, text in outputs.items():
                _write(args.out / name, text)
            print(f"PASS native-lattice demo atoms=3 alpha={solution.size}")
    except (ValueError, OSError) as error:
        parser.exit(2, f"FAIL: {error}\n")
    return 0
