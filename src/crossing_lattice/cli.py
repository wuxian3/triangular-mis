"""Portable command surface for the independently usable foundation."""

import argparse
import json
from pathlib import Path

from .compiler import compilation_from_dict, compile_graph
from .decode import decode, encode
from .gadgets import DEFAULT_PROFILE, PROFILES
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


def _mapped_graph(result):
    return result.graph.to_dict() | {
        "atoms": layout_to_dict(result.coordinates)["atoms"],
        "mapping": result.to_dict(),
    }


def _read_mapping(payload):
    # Standalone mapping records from existing releases remain readable.
    if isinstance(payload, dict) and "mapping" in payload:
        result = compilation_from_dict(payload["mapping"])
        if payload != _mapped_graph(result):
            raise ValueError("mapped graph or coordinates disagree with the mapping")
        return result
    return compilation_from_dict(payload)


def _selection(path: Path) -> list[str]:
    payload = _load(path)
    if (
        not isinstance(payload, dict)
        or not isinstance(payload.get("selected"), list)
        or any(not isinstance(atom, str) or not atom for atom in payload["selected"])
    ):
        raise ValueError("selection must contain a selected array of nonempty atom IDs")
    return payload["selected"]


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
    compile_cmd = commands.add_parser(
        "compile", help="compile a source MIS graph to the crossing grid"
    )
    compile_cmd.add_argument("input", type=Path)
    compile_cmd.add_argument("--out", type=Path, required=True)
    compile_cmd.add_argument("--profile", choices=PROFILES, default=DEFAULT_PROFILE)
    compile_cmd.add_argument(
        "--optimize", action="store_true", help="reduce the compact crossing grid deterministically"
    )
    for command in ("encode", "decode"):
        transform = commands.add_parser(command, help=f"{command} an independent-set selection")
        transform.add_argument("mapping", type=Path)
        transform.add_argument("selection", type=Path)
        transform.add_argument("--out", type=Path)
        if command == "decode":
            transform.add_argument(
                "--trace",
                action="store_true",
                help="include core rewrites and full-chain decisions",
            )
    args = parser.parse_args(argv)
    try:
        if args.command == "solve":
            payload = _load(args.input)
            graph = (
                _read_mapping(payload).graph
                if isinstance(payload, dict) and "mapping" in payload
                else Graph.from_dict(payload)
            )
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
        elif args.command == "compile":
            source = Graph.from_dict(_load(args.input))
            if args.optimize:
                if args.profile != DEFAULT_PROFILE:
                    raise ValueError("--optimize requires the compact profile")
                from .optimization import optimize

                result = optimize(source)
            else:
                result = compile_graph(source, profile=args.profile)
            outputs = {
                "source.json": _json_text(source.to_dict()),
                "mapped.json": _json_text(_mapped_graph(result)),
            }
            for name, text in outputs.items():
                _write(args.out / name, text)
            print(f"PASS compiled atoms={len(result.graph.nodes)} offset={result.offset}")
        elif args.command in ("encode", "decode"):
            result = _read_mapping(_load(args.mapping))
            selected = _selection(args.selection)
            if args.command == "encode":
                physical = encode(result, selected)
                payload = {
                    "selected": list(physical),
                    "size": len(physical),
                    "offset": result.offset,
                }
            else:
                payload = decode(result, selected, with_trace=args.trace).to_dict()
            text = _json_text(payload)
            if args.out:
                _write(args.out, text)
            else:
                print(text, end="")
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
