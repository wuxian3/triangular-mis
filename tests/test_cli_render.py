import json
import subprocess
import sys
from xml.etree import ElementTree

import pytest

from crossing_lattice.render import render_svg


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
        [sys.executable, "-m", "crossing_lattice", *map(str, args)],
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


def test_cli_render_source_and_compilation_with_selection(tmp_path):
    out = tmp_path / "compiled"
    assert run_cli("compile", "examples/triangle.json", "--out", out).returncode == 0
    chosen = tmp_path / "chosen.json"
    chosen.write_text(json.dumps({"selected": ["a"]}))
    physical = tmp_path / "physical.json"
    assert run_cli("encode", out / "mapped.json", chosen, "--out", physical).returncode == 0
    ns = {"s": "http://www.w3.org/2000/svg"}
    for source, selection, count in [
        ("examples/triangle.json", chosen, 1),
        (out / "mapped.json", physical, 52),
    ]:
        svg = tmp_path / "image.svg"
        rendered = run_cli(
            "render", source, "--selection", selection, "--hide-labels", "--out", svg
        )
        assert rendered.returncode == 0, rendered.stderr
        root = ElementTree.parse(svg)
        assert len(root.findall(".//s:circle[@class='atom selected']", ns)) == count
    chosen.write_text(json.dumps({"selected": ["a", "b"]}))
    assert (
        run_cli(
            "render",
            "examples/triangle.json",
            "--selection",
            chosen,
            "--out",
            tmp_path / "invalid.svg",
        ).returncode
        == 2
    )
    assert not (tmp_path / "invalid.svg").exists()


def test_cli_highs_solve_then_decode(tmp_path):
    pytest.importorskip("scipy")
    out = tmp_path / "compiled"
    assert run_cli("compile", "examples/triangle.json", "--out", out).returncode == 0
    solved = run_cli(
        "solve",
        out / "mapped.json",
        "--solver",
        "highs",
        "--time-limit",
        "10",
        "--out",
        tmp_path / "physical.json",
    )
    assert solved.returncode == 0, solved.stderr
    answer = json.loads((tmp_path / "physical.json").read_text())
    assert answer["size"] == answer["solver_result"]["upper_bound"] == 52
    assert answer["optimal"] is True
    decoded = run_cli("decode", out / "mapped.json", tmp_path / "physical.json")
    assert decoded.returncode == 0, decoded.stderr
    assert json.loads(decoded.stdout)["size"] == 1
    invalid = tmp_path / "invalid.json"
    for options in [
        ("--time-limit", "0", "--solver", "highs"),
        ("--time-limit", "1"),
        ("--solver", "highs", "--max-vertices", "80"),
    ]:
        bad = run_cli("solve", "examples/triangle.json", *options, "--out", invalid)
        assert bad.returncode == 2, bad.stderr
        assert not invalid.exists()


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


def test_compiled_svg_can_hide_dense_labels_and_retain_hover_ids():
    root = ElementTree.fromstring(render_svg({"a": (0, 0)}, show_labels=False))
    ns = {"s": "http://www.w3.org/2000/svg"}
    assert len(root.findall("s:text", ns)) == 1  # summary only
    assert root.find("s:circle[@class='atom']/s:title", ns).text == "a"


@pytest.mark.parametrize(
    "profile,atoms,offset,alpha", [("compact", 118, 54, 56), ("baseline", 490, 240, 242)]
)
def test_cli_compile_encode_decode_round_trip_and_mapping_guard(
    tmp_path, profile, atoms, offset, alpha
):
    source = tmp_path / "source.json"
    source.write_text(
        json.dumps(
            {
                "problem_kind": "mis",
                "graph": {"nodes": ["a", "b", "c"], "edges": [["a", "b"], ["b", "c"]]},
            }
        )
    )
    out = tmp_path / "compiled"
    profile_args = ["--profile", profile] if profile == "baseline" else []
    compiled = run_cli("compile", source, "--out", out, *profile_args)
    assert compiled.returncode == 0, compiled.stderr
    assert f"atoms={atoms}" in compiled.stdout and f"offset={offset}" in compiled.stdout
    assert {p.name for p in out.iterdir()} == {"source.json", "mapped.json"}
    solved = run_cli("solve", source, "--out", tmp_path / "source-solution.json")
    assert solved.returncode == 0, solved.stderr
    encoded = run_cli(
        "encode",
        out / "mapped.json",
        tmp_path / "source-solution.json",
        "--out",
        tmp_path / "physical.json",
    )
    assert encoded.returncode == 0, encoded.stderr
    physical = json.loads((tmp_path / "physical.json").read_text())
    assert physical["size"] == alpha and "optimal" not in physical
    decoded = run_cli("decode", out / "mapped.json", tmp_path / "physical.json")
    assert decoded.returncode == 0, decoded.stderr
    result = json.loads(decoded.stdout)
    assert result["selected"] == ["a", "c"] and result["size"] == 2
    assert "optimal" not in result
    bad = json.loads((out / "mapped.json").read_text())
    bad["mapping"]["offset"] += 1
    (out / "mapped.json").write_text(json.dumps(bad))
    rejected = run_cli("decode", out / "mapped.json", tmp_path / "physical.json")
    assert rejected.returncode == 2 and "mapping" in rejected.stderr
    assert "Traceback" not in rejected.stderr


def test_cli_rejects_malformed_selection(tmp_path):
    out = tmp_path / "compiled"
    assert run_cli("compile", "examples/path3.json", "--out", out).returncode == 0
    invalid = tmp_path / "invalid.json"
    for payload in [{}, {"selected": "a"}, {"selected": [None]}, {"selected": [["a"]]}]:
        invalid.write_text(json.dumps(payload))
        result = run_cli("encode", out / "mapped.json", invalid)
        assert result.returncode == 2 and "Traceback" not in result.stderr


def test_cli_decode_optional_trace_contains_actual_chain_counts(tmp_path):
    out = tmp_path / "compiled"
    compiled = run_cli("compile", "examples/path3.json", "--out", out)
    assert compiled.returncode == 0, compiled.stderr
    source = tmp_path / "chosen.json"
    source.write_text(json.dumps({"selected": ["a", "c"]}))
    physical = tmp_path / "physical.json"
    encoded = run_cli("encode", out / "mapped.json", source, "--out", physical)
    assert encoded.returncode == 0, encoded.stderr
    plain = run_cli("decode", out / "mapped.json", physical)
    assert plain.returncode == 0, plain.stderr
    traced = run_cli("decode", out / "mapped.json", physical, "--trace")
    assert traced.returncode == 0, traced.stderr
    decoded = json.loads(traced.stdout)
    trace = decoded.pop("trace")
    assert decoded == json.loads(plain.stdout)
    assert trace["schema_version"] == 1 and trace["profile"] == "compact"
    assert trace["logical_size"] == 47
    assert len(trace["rewrites"]) == 3
    assert [(row["source"], row["baseline"], row["selected_count"]) for row in trace["chains"]] == [
        ("a", 12, 13),
        ("b", 20, 20),
        ("c", 13, 14),
    ]
    assert "optimal" not in decoded
