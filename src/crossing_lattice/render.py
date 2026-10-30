"""SVG rendering adapted from QudeAnalog's triangular renderer; see UPSTREAM.md.

Changed: implicit single-species sites, induced edges, independent-set highlighting,
compact neighborhood grid and empty-layout support. No external asset dependencies.
"""

from collections.abc import Iterable, Mapping
from math import cos, isfinite, pi, sin, sqrt
from xml.etree import ElementTree as ET

from .graph import Graph
from .lattice import RING, Coord, induced_graph, validate_coordinates

SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)


def render_graph_svg(
    graph: Graph,
    *,
    selected: Iterable[str] = (),
    title: str = "Source graph",
    show_labels: bool = True,
) -> str:
    """Draw an abstract graph on a circle, with its actual edges and selected IDs."""
    for value in (title, *graph.nodes):
        _validate_xml_text(value)
    selected = tuple(selected)
    if not graph.is_independent(selected):
        raise ValueError("selected vertices must form an independent set of this graph")
    chosen = set(selected)
    points = {
        v: (
            200 + 140 * cos(2 * pi * i / len(graph.nodes)),
            200 - 140 * sin(2 * pi * i / len(graph.nodes)),
        )
        for i, v in enumerate(graph.nodes)
    }

    def tag(name):
        return f"{{{SVG_NS}}}{name}"

    root = ET.Element(
        tag("svg"), {"viewBox": "0 0 400 430", "role": "img", "aria-labelledby": "title"}
    )
    ET.SubElement(root, tag("title"), {"id": "title"}).text = title
    ET.SubElement(root, tag("rect"), {"width": "100%", "height": "100%", "fill": "#fafaf8"})
    for a, b in graph.edges:
        (x1, y1), (x2, y2) = points[a], points[b]
        ET.SubElement(
            root,
            tag("line"),
            {
                "class": "edge",
                "x1": str(x1),
                "y1": str(y1),
                "x2": str(x2),
                "y2": str(y2),
                "stroke": "#6b7c87",
                "stroke-width": "1.5",
            },
        )
    for v, (x, y) in points.items():
        node = ET.SubElement(
            root,
            tag("circle"),
            {
                "class": "atom selected" if v in chosen else "atom",
                "cx": str(x),
                "cy": str(y),
                "r": "8",
                "stroke": "#18354a",
                "fill": "#168d76" if v in chosen else "#ffffff",
            },
        )
        ET.SubElement(node, tag("title")).text = v
        if show_labels:
            ET.SubElement(
                root,
                tag("text"),
                {
                    "x": str(x + 10),
                    "y": str(y - 10),
                    "font-family": "sans-serif",
                    "font-size": "13",
                },
            ).text = v
    ET.SubElement(
        root, tag("text"), {"x": "20", "y": "410", "font-family": "sans-serif", "font-size": "12"}
    ).text = (
        f"{len(graph.nodes)} vertices | {len(graph.edges)} edges | {len(chosen)} selected (green)"
    )
    return ET.tostring(root, encoding="unicode") + "\n"


def _validate_xml_text(text: str) -> None:
    if not isinstance(text, str) or any(
        not (
            ord(char) in (9, 10, 13)
            or 0x20 <= ord(char) <= 0xD7FF
            or 0xE000 <= ord(char) <= 0xFFFD
            or 0x10000 <= ord(char) <= 0x10FFFF
        )
        for char in text
    ):
        raise ValueError("labels and title must contain valid XML 1.0 text")


def render_svg(
    coordinates: Mapping[str, Coord],
    *,
    selected: Iterable[str] = (),
    title: str = "Unit-weight triangular lattice",
    show_labels: bool = True,
) -> str:
    sites = validate_coordinates(coordinates)
    for text in (title, *sites):
        _validate_xml_text(text)
    graph = induced_graph(sites)
    selected = tuple(selected)
    if not graph.is_independent(selected):
        raise ValueError("selected atoms must form an independent set of this layout")
    chosen = set(selected)
    grid = set(sites.values())
    for q, r in sites.values():
        grid.update((q + dq, r + dr) for dq, dr in RING)
    origin_q = min((p[0] for p in grid), default=0)
    origin_r = min((p[1] for p in grid), default=0)
    try:
        projected = {
            p: (
                float(26 * (2 * (p[0] - origin_q) + (p[1] - origin_r))),
                -26 * sqrt(3) * (p[1] - origin_r),
            )
            for p in grid
        }
    except OverflowError as error:
        raise ValueError("coordinate range is too large to render") from error
    if any(not isfinite(v) for xy in projected.values() for v in xy):
        raise ValueError("coordinate range is too large to render")
    xs = [v[0] for v in projected.values()] or [0.0]
    ys = [v[1] for v in projected.values()] or [0.0]
    min_x, min_y = min(xs), min(ys)
    width = max(320, max(xs) - min_x + 100)
    height = max(180, max(ys) - min_y + 140)
    if not all(isfinite(value) for value in (width, height)):
        raise ValueError("coordinate range is too large to render")

    def point(p: Coord) -> tuple[float, float]:
        x, y = projected[p]
        return x - min_x + 50, y - min_y + 60

    def tag(name: str) -> str:
        return f"{{{SVG_NS}}}{name}"

    root = ET.Element(
        tag("svg"),
        {"viewBox": f"0 0 {width:.2f} {height:.2f}", "role": "img", "aria-labelledby": "title"},
    )
    ET.SubElement(root, tag("title"), {"id": "title"}).text = title
    ET.SubElement(root, tag("rect"), {"width": "100%", "height": "100%", "fill": "#fafaf8"})
    for p in sorted(grid):
        x, y = point(p)
        ET.SubElement(
            root, tag("circle"), {"cx": f"{x:.2f}", "cy": f"{y:.2f}", "r": "2", "fill": "#cdd4d5"}
        )
    for left, right in graph.edges:
        x1, y1 = point(sites[left])
        x2, y2 = point(sites[right])
        ET.SubElement(
            root,
            tag("line"),
            {
                "class": "edge",
                "x1": f"{x1:.2f}",
                "y1": f"{y1:.2f}",
                "x2": f"{x2:.2f}",
                "y2": f"{y2:.2f}",
                "stroke": "#6b7c87",
                "stroke-width": "2",
            },
        )
    for atom, p in sites.items():
        x, y = point(p)
        circle = ET.SubElement(
            root,
            tag("circle"),
            {
                "class": "atom selected" if atom in chosen else "atom",
                "cx": f"{x:.2f}",
                "cy": f"{y:.2f}",
                "r": "9",
                "stroke": "#18354a",
                "fill": "#168d76" if atom in chosen else "#ffffff",
                "stroke-width": "2",
            },
        )
        if show_labels:
            ET.SubElement(
                root,
                tag("text"),
                {
                    "x": f"{x:.2f}",
                    "y": f"{y + 26:.2f}",
                    "text-anchor": "middle",
                    "font-family": "sans-serif",
                    "font-size": "13",
                },
            ).text = atom
        else:
            ET.SubElement(circle, tag("title")).text = atom
    ET.SubElement(
        root,
        tag("text"),
        {
            "x": "20",
            "y": f"{height - 20:.2f}",
            "font-family": "sans-serif",
            "font-size": "12",
            "fill": "#18354a",
        },
    ).text = (
        f"Unit weights | {len(sites)} atoms | {len(graph.edges)} induced edges | "
        f"{len(chosen)} selected (green)"
    )
    return ET.tostring(root, encoding="unicode") + "\n"
