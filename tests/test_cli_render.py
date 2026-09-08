import json
import subprocess
import sys
from xml.etree import ElementTree

import pytest

from triangular_mis.render import render_svg


def test_svg_uses_induced_edges_and_escapes_labels():
    svg = render_svg(
        {"a<&": (0, 0), "b": (1, 0), "c": (2, 0)}, selected=("a<&", "c"), title="A < B & C"
    )
    root = ElementTree.fromstring(svg)
    ns = {"s": "http://www.w3.org/2000/svg"}
    assert root.find("s:title", ns).text == "A < B & C"
    assert len(root.findall(".//s:line[@class='edge']", ns)) == 2
    assert len(root.findall(".//s:circle[@class='atom selected']", ns)) == 2
    assert "a<&" in [label.text for label in root.findall(".//s:text", ns)]
    ElementTree.fromstring(render_svg({}))
    with pytest.raises(ValueError):
        render_svg({"a": (0, 0), "b": (1, 0)}, selected=("a", "b"))


def run_cli(*args):
    return subprocess.run(
        [sys.executable, "-m", "triangular_mis", *map(str, args)],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )


def test_render_is_invariant_under_large_integer_translation():
    base = {"a": (0, 0), "b": (1, 0), "c": (2, 0)}
    shifted = {node: (q + 10**100, r - 10**100) for node, (q, r) in base.items()}
    assert render_svg(base) == render_svg(shifted)
    with pytest.raises(ValueError, match="range"):
        render_svg({"a": (-2 * 10**306, 0), "b": (2 * 10**306, 0)})


@pytest.mark.parametrize("text", ["a\x00b", "bad\x0b", "\ud800", "\ufffe"])
def test_renderer_rejects_xml_forbidden_text(text):
    with pytest.raises(ValueError, match="XML"):
        render_svg({text: (0, 0)})
    with pytest.raises(ValueError, match="XML"):
        render_svg({"a": (0, 0)}, title=text)


def test_cli_demo_known_answer_and_json_solver(tmp_path):
    result = run_cli("demo", "--out", tmp_path / "demo")
    assert result.returncode == 0, result.stderr
    assert "PASS" in result.stdout and "alpha=2" in result.stdout
    result_file = tmp_path / "demo" / "solution.json"
    solution = json.loads(result_file.read_text())
    assert solution["size"] == 2 and solution["selected"] == ["a", "c"]
    assert solution["optimal"] is True
    solved = run_cli("solve", tmp_path / "demo" / "graph.json")
    assert solved.returncode == 0, solved.stderr
    assert json.loads(solved.stdout)["selected"] == ["a", "c"]
    svg = tmp_path / "draw.svg"
    rendered = run_cli("render", tmp_path / "demo" / "layout.json", "--out", svg)
    assert rendered.returncode == 0, rendered.stderr
    ElementTree.parse(svg)


def test_cli_bad_weight_malformed_json_and_missing_file(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text(
        json.dumps(
            {"problem_kind": "mis", "graph": {"nodes": ["a"], "edges": []}, "weights": {"a": 2}}
        )
    )
    output = tmp_path / "result.json"
    bad = run_cli("solve", path, "--out", output)
    assert bad.returncode == 2 and "unit" in bad.stderr
    assert not output.exists()
    path.write_text("{")
    for bad_path in [path, tmp_path / "missing.json"]:
        bad = run_cli("solve", bad_path)
        assert bad.returncode == 2 and "Traceback" not in bad.stderr
