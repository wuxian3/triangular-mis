// TCAD copy of mis-figure-7.typ: Times text to match IEEEtran; stage names match the text.
// The planarization placement on the running example, one stage per panel.
// Copies are numbered by their source vertex.
#import "mis-draw.typ": data
#import "@preview/cetz:0.4.2"
#set page(width:auto,height:auto,margin:4pt)
#set text(font:"Times New Roman",size:7pt)
#show math.equation: set text(font:"STIX Two Math")

// Black and white: numbered copies carry the vertex identity; gadgets are
// open (CROSS) or filled (CROSS+EDGE) squares, as in the crossing-lattice figure.
#let W = 3.4
#let H = 3.6
#let WB = 4.0  // the plane-graph panels need the most room

// Fit a list of points into a W x H box; returns the mapping.
// With stretch, x and y scale separately (for the schematic network only).
#let fit(points, width: W, height: H, flip: false, stretch: false) = {
  let xs = points.map(p => p.at(0)); let ys = points.map(p => p.at(1))
  let (x0, x1, y0, y1) = (calc.min(..xs), calc.max(..xs), calc.min(..ys), calc.max(..ys))
  let sx = (width - .4) / calc.max(x1 - x0, 1e-9)
  let sy = (height - .4) / calc.max(y1 - y0, 1e-9)
  let (sx, sy) = if stretch { (sx, sy) } else { (calc.min(sx, sy), calc.min(sx, sy)) }
  p => (width/2 + sx*(p.at(0) - (x0 + x1)/2), height/2 + (if flip {-1} else {1})*sy*(p.at(1) - (y0 + y1)/2))
}
#let axial(p) = (p.at(0) + p.at(1)/2, calc.sqrt(3)*p.at(1)/2)

// One color per source vertex, so each BRANCH-COPY gadget (its copies and
// branches) reads as one connected tree. Tableau 10 palette, with a darker
// gray for legibility.
#let palette = (rgb("#4e79a7"), rgb("#f28e2b"), rgb("#e15759"), rgb("#76b7b2"),
  rgb("#59a14f"), rgb("#edc948"), rgb("#b07aa1"), rgb("#ff9da7"),
  rgb("#9c755f"), rgb("#79706e"))
#let tone(owner) = palette.at(calc.rem(int(owner), palette.len()))

#let source-panel = cetz.canvas({
  import cetz.draw: *
  let g = data.maps.Example.source
  let at = (:)
  for n in g.nodes { at.insert(n.id, n.position) }
  let f = fit(g.nodes.map(n => n.position), width: 2.9)
  rect((0,0),(2.9,H),stroke:none)
  for e in g.edges { line(f(at.at(e.source)), f(at.at(e.target)), stroke:.5pt+luma(45%)) }
  for n in g.nodes {
    circle(f(n.position), radius:.15, fill:white, stroke:.8pt+tone(n.id))
    content(f(n.position), text(size:5.5pt, n.id))
  }
})

// Panel (b) shows only the combinatorial embedding: a straight-line drawing
// of the plane graph with the same rotation at every node and no crossing
// (data/mis-figure-plane.json, relaxed from the orthogonal drawing). The
// angles, bends and coordinates come later, in shape.
#let plane = json("../data/mis-figure-plane.json")
// With orth, the same plane graph as drawn by shape: Tamassia's orthogonal
// drawing, with its angles, bends and coordinates (data.topology routes).
#let plane-panel(orth: false) = cetz.canvas({
  import cetz.draw: *
  let g = data.topology
  // The straight-line drawing is turned by 180 degrees (an orientation-
  // preserving map) so that it faces the same way as the orthogonal one.
  let at(id) = if orth { g.nodes.find(n => n.id == id).position } else { plane.at(id).map(c => -c) }
  let pts = g.nodes.map(n => at(n.id))
  if orth { for e in g.edges { for p in e.route { pts.push(p) } } }
  let f = fit(pts, flip: true, width: WB, stretch: true)
  rect((0,0),(WB,H),stroke:none)
  for e in g.edges {
    let ps = (if orth { e.route } else { (at(e.source), at(e.target)) }).map(f)
    if e.kind == "copy" { line(..ps, stroke:1.1pt+tone(e.owner)) }
    else { line(..ps, stroke:(paint:black, thickness:.6pt, dash:"densely-dotted")) }
  }
  for n in g.nodes {
    let p = f(at(n.id))
    if n.kind == "X25" { rect((p.at(0)-.08,p.at(1)-.08),(p.at(0)+.08,p.at(1)+.08),fill:white,stroke:.8pt) }
    else if n.kind == "CE9" { rect((p.at(0)-.08,p.at(1)-.08),(p.at(0)+.08,p.at(1)+.08),fill:black,stroke:none) }
    else {
      circle(p, radius:.085, fill:white, stroke:.7pt+tone(n.owner))
      content(p, text(size:4pt, n.owner))
    }
  }
})

#let atoms-panel(g) = cetz.canvas({
  import cetz.draw: *
  let f = fit(g.nodes.map(n => axial(n.position)))
  rect((0,0),(W,H),stroke:none)
  let n = g.nodes.len()
  let r = if n > 1000 { .016 } else { .03 }
  for a in g.nodes {
    circle(f(axial(a.position)), radius:r, fill:black, stroke:none)
  }
})

#let step(label) = cetz.canvas({
  import cetz.draw: *
  rect((0,0),(1.1,H),stroke:none)
  line((.05,H/2),(1.05,H/2),stroke:.7pt,mark:(end:(symbol:">",fill:black)))
  content((.55,H/2+.34),text(size:7pt,label))
})

#let count(kind) = data.topology.nodes.filter(n => n.kind == kind).len()
#let stage2 = data.initial
#let stage3 = data.maps.Example.mapped

#let title(body) = align(center, text(size:7.5pt, body))
#grid(columns:7, column-gutter:0pt, row-gutter:3pt, align:center+horizon,
  source-panel, step[], plane-panel(), step[],
  plane-panel(orth: true), step[], atoms-panel(stage3),
  title[(a) Source graph $G$], [], title[(b) Plane graph: #count("X25") CROSS, #count("CE9") CROSS+EDGE],
  [], title[(c) Orthogonal drawing], [], title[(d) Compacted: #stage3.nodes.len() atoms],
)
#v(4pt)
#align(center, grid(columns:8, column-gutter:5pt, align:horizon,
  cetz.canvas({import cetz.draw: *; circle((0,0),radius:.085,fill:white,stroke:.7pt+tone("7")); content((0,0),text(size:4pt)[7])}), [copy of vertex 7],
  cetz.canvas({import cetz.draw: *; line((0,0),(.45,0),stroke:.8pt)}), [branch],
  cetz.canvas({import cetz.draw: *; line((0,0),(.45,0),stroke:(paint:black,thickness:.6pt,dash:"densely-dotted"))}), [direct edge],
  cetz.canvas({import cetz.draw: *; rect((-.08,-.08),(.08,.08),fill:white,stroke:.8pt); rect((.18,-.08),(.34,.08),fill:black,stroke:none)}), [CROSS / CROSS+EDGE gadget],
))
