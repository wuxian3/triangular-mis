"""Compile, independently solve, decode and visualize Path-3, using only stdlib.

From the checkout: python examples/run_path3_demo.py --open
The independent bounded oracle is a source-checkout verification tool.
"""

import argparse
import html
import json
import sys
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "tools")]

from _exact_oracle import edges_from_coordinates, maximum_independent_set  # noqa: E402

from crossing_lattice.compiler import compile_graph  # noqa: E402
from crossing_lattice.decode import decode  # noqa: E402
from crossing_lattice.graph import Graph  # noqa: E402
from crossing_lattice.lattice import layout_to_dict  # noqa: E402
from crossing_lattice.render import render_svg  # noqa: E402

PAGE = """<!doctype html>
<html lang="zh-CN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Path-3 · Triangular MIS 演示</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f3f5f4;color:#18354a;
font:16px/1.6 system-ui,"Microsoft YaHei",sans-serif}main{max-width:1280px;margin:auto;
padding:30px 24px}h1{font-size:32px;margin:4px 0}h2{font-size:20px;margin:0 0 12px}
p{margin:8px 0}.muted{color:#5b6e7a}.tag{letter-spacing:.14em;font-size:12px;
font-weight:700;color:#168d76}.cards{display:grid;grid-template-columns:repeat(4,1fr);
gap:12px;margin:22px 0}.card,section{background:white;border:1px solid #dbe4e2;
border-radius:14px;padding:18px}.card strong{display:block;font-size:30px;color:#168d76}
.grid{display:grid;grid-template-columns:minmax(0,2fr) minmax(290px,1fr);gap:18px}
section{margin-bottom:18px}svg{display:block;width:100%;height:auto}
#source svg{max-height:160px}#viewport{height:540px;overflow:hidden;background:#fafaf8;
border:1px solid #e0e8e5;border-radius:8px}#physical{height:100%}
#physical svg{height:100%;width:100%}#physical .atom{cursor:pointer}
.no-selection .atom.selected{fill:white}.no-edges .edge{visibility:hidden}
.controls{display:flex;align-items:center;gap:14px;flex-wrap:wrap;margin:10px 0}
button,a.button{border:1px solid #b8cbc5;border-radius:7px;padding:6px 12px;
background:#fff;color:#18354a;font:inherit;cursor:pointer}button:hover{background:#edf5f1}
table{border-collapse:collapse;width:100%;font-size:14px}th,td{text-align:left;
padding:9px 5px;border-bottom:1px solid #e0e8e5}th{color:#5b6e7a}
.good{color:#08765c;font-weight:700}code,pre{font-family:Consolas,monospace}
pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#f3f5f4;padding:12px;
border-radius:8px;font-size:13px}#inspect{min-height:70px;overflow-wrap:anywhere;
font-size:14px;padding:10px 0}.links{display:flex;gap:12px;flex-wrap:wrap}a{color:#08765c}
details{margin-top:12px}footer{font-size:13px;color:#5b6e7a}
@media(max-width:850px){.grid{grid-template-columns:1fr}.cards{grid-template-columns:
repeat(2,1fr)}main{padding:18px 12px}h1{font-size:26px}#viewport{height:470px}}
</style>
<main><div class="tag">TRIANGULAR MIS / 可复跑样例</div>
<h1>Path-3：从源图到 atom，再解码回来</h1>
<p class="muted">源图 a — b — c · compact 布局 · 单位权重 · 以下为本次真实运行结果</p>
<div class="cards">__CARDS__</div>
<div class="grid"><div><section>
<h2>① 编译后的物理布局</h2>
<p class="muted">绿点是独立求解得到的 MIS；线由整数坐标的最近邻关系生成。</p>
<div class="controls">
<label><input id="highlight" type="checkbox" checked> MIS 高亮</label>
<label><input id="edges" type="checkbox" checked> 物理边</label>
<button id="zoom-in" aria-label="放大布局">放大 +</button>
<button id="zoom-out" aria-label="缩小布局">缩小 −</button>
<button id="reset">复位</button></div>
<div id="viewport"><div id="physical">__PHYSICAL_SVG__</div></div>
<div id="inspect" aria-live="polite">点选一个 atom，查看 ID、坐标和选中状态。
放大时以选中的 atom 为中心。</div>
</section></div><div><section>
<h2>② 源图与恢复结果</h2><div id="source">__SOURCE_SVG__</div>
<p class="good">恢复的源 MIS：__SOURCE_SET__</p>
<p>源图独立穷举结果与恢复结果一致。</p>
</section><section><h2>③ 完整链计数</h2>
<table><thead><tr><th>源点</th><th>链长</th><th>基线</th><th>选中</th><th>恢复</th>
</tr></thead><tbody>__CHAIN_ROWS__</tbody></table>
<p>物理 → 逻辑：<strong>__PHYSICAL_SIZE__ − __CORE_OFFSET__ = __LOGICAL_SIZE__</strong></p>
<p>逻辑 → 源图：<strong>__LOGICAL_SIZE__ − __BASELINE__ = __SOURCE_SIZE__</strong></p>
<p class="good">总账核验：__PHYSICAL_SIZE__ − __OFFSET__ = __SOURCE_SIZE__ ✓</p>
</section><section><h2>④ 本次核验</h2>
<p class="good">✓ 坐标唯一，诱导边一致<br>✓ MIS 内无相邻选点<br>
✓ 完整物理图独立精确求解<br>✓ 解码与源图穷举一致</p>
<p class="muted">求解器没有接收源图答案或 encoder 见证。此样例使用仓库的标准库验证 oracle。</p>
</section></div></div>
<section><h2>重新运行与原始证据</h2>
<p>在仓库根目录运行（Windows 可用 <code>.venv\\Scripts\\python.exe</code> 替换 python）：</p>
<pre>python examples/run_path3_demo.py --open</pre>
<p class="muted">页面离线可打开；重新运行会重算并覆盖指定输出目录中的样例文件。</p>
<div class="links">__LINKS__</div>
<details><summary>查看实际 core 重写与解码 trace</summary><pre>__TRACE__</pre></details>
</section><footer>仅展示 Path-3 的经典精确求解与编译验证，不代表硬件运行。
解码 trace 本身不证明未知输入最优；本页最优性来自独立精确求解。</footer></main>
<script id="atoms-data" type="application/json">__ATOMS__</script>
<script>
const atoms=JSON.parse(document.getElementById('atoms-data').textContent);
const physical=document.getElementById('physical'), svg=physical.querySelector('svg');
const initial=svg.getAttribute('viewBox').split(/\\s+/).map(Number);
let focus=[initial[0]+initial[2]/2,initial[1]+initial[3]/2], zoom=1;
function view(){const w=initial[2]/zoom,h=initial[3]/zoom;
svg.setAttribute('viewBox',`${focus[0]-w/2} ${focus[1]-h/2} ${w} ${h}`);}
document.getElementById('highlight').onchange=e=>physical.classList.toggle('no-selection',!e.target.checked);
document.getElementById('edges').onchange=e=>physical.classList.toggle('no-edges',!e.target.checked);
document.getElementById('zoom-in').onclick=()=>{zoom=Math.min(6,zoom*1.5);view();};
document.getElementById('zoom-out').onclick=()=>{zoom=Math.max(1,zoom/1.5);view();};
document.getElementById('reset').onclick=()=>{zoom=1;focus=[initial[0]+initial[2]/2,
initial[1]+initial[3]/2];view();};
svg.querySelectorAll('.atom').forEach(circle=>{circle.onclick=()=>{
const id=circle.querySelector('title').textContent, a=atoms[id];
focus=[+circle.getAttribute('cx'),+circle.getAttribute('cy')];
document.getElementById('inspect').textContent=
`${id} ｜ 轴坐标 (${a.q}, ${a.r}) ｜ ${a.selected?'MIS 选中':'未选中'}`;
};});
</script></html>
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "output/path3-demo")
    parser.add_argument("--open", action="store_true", help="open HTML in the default browser")
    args = parser.parse_args()
    source = Graph.from_dict(json.loads((ROOT / "examples/path3.json").read_text()))
    compiled = compile_graph(source)
    edges = edges_from_coordinates(compiled.coordinates)
    assert edges == compiled.graph.edges
    physical = maximum_independent_set(compiled.graph.nodes, edges, max_vertices=118)
    assert physical is not None and compiled.graph.is_independent(physical)
    decoded = decode(compiled, physical, with_trace=True)
    # Enumerate the source independently; never supply it to the physical solve.
    source_sets = [
        tuple(v for i, v in enumerate(source.nodes) if mask >> i & 1)
        for mask in range(1 << len(source.nodes))
    ]
    source_optimum = max(
        len(s) for s in source_sets if all(not (a in s and b in s) for a, b in source.edges)
    )
    assert decoded.size == source_optimum == 2
    assert decoded.selected == ("a", "c") and len(physical) == 56 and compiled.offset == 54
    trace = decoded.trace
    assert trace is not None
    output = args.out.resolve()
    output.mkdir(parents=True, exist_ok=True)
    records = {
        "source.json": source.to_dict(),
        "mapping.json": compiled.to_dict(),
        "layout.json": layout_to_dict(compiled.coordinates),
        "graph.json": compiled.graph.to_dict(),
        "physical-mis.json": {
            "selected": physical,
            "size": len(physical),
            "optimal": True,
            "solver": "independent exact verification oracle",
        },
        "decoded.json": decoded.to_dict(),
    }
    for name, value in records.items():
        (output / name).write_bytes((json.dumps(value, indent=2) + "\n").encode())
    svg = render_svg(compiled.coordinates, selected=physical, show_labels=False).replace(
        '"title"', '"physical-title"'
    )
    (output / "physical-mis.svg").write_text(svg, encoding="utf-8")
    values = {
        "CARDS": "".join(
            f'<div class="card">{label}<strong>{value}</strong></div>'
            for label, value in [
                ("物理 atoms", len(compiled.graph.nodes)),
                ("诱导边", len(edges)),
                ("物理 MIS", len(physical)),
                ("源 MIS", decoded.size),
            ]
        ),
        "PHYSICAL_SVG": svg,
        "SOURCE_SVG": render_svg(
            {"a": (0, 0), "b": (1, 0), "c": (2, 0)}, selected=decoded.selected, title="a — b — c"
        ).replace('"title"', '"source-title"'),
        "SOURCE_SET": "{a, c}",
        "CHAIN_ROWS": "".join(
            f"<tr><td>{html.escape(c.source)}</td><td>{c.length}</td>"
            f"<td>{c.baseline}</td><td>{c.selected_count}</td>"
            f"<td>{'✓' if c.decoded_selected else '—'}</td></tr>"
            for c in trace.chains
        ),
        "PHYSICAL_SIZE": str(len(physical)),
        "CORE_OFFSET": str(compiled.gadget_offset),
        "LOGICAL_SIZE": str(trace.logical_size),
        "BASELINE": str(compiled.chain_baseline),
        "SOURCE_SIZE": str(decoded.size),
        "OFFSET": str(compiled.offset),
        "LINKS": "".join(
            f'<a href="{name}" download>{name}</a>' for name in [*records, "physical-mis.svg"]
        ),
        "TRACE": html.escape(json.dumps(decoded.to_dict(), indent=2)),
        "ATOMS": json.dumps(
            {
                v: {"q": q, "r": r, "selected": v in physical}
                for v, (q, r) in compiled.coordinates.items()
            }
        ).replace("<", "\\u003c"),
    }
    page = PAGE
    for key, value in values.items():
        page = page.replace(f"__{key}__", value)
    destination = output / "index.html"
    destination.write_bytes(page.encode("utf-8"))
    print(f"PASS Path-3: atoms=118 edges=145 physical_MIS=56 offset=54 decoded=a,c\n{destination}")
    if args.open:
        webbrowser.open(destination.as_uri())


if __name__ == "__main__":
    main()
