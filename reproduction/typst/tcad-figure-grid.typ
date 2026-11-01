// TCAD copy of mis-figure-3.typ: Times text to match IEEEtran; "placement" terminology.
#import "mis-draw.typ": *
#import "@preview/cetz:0.4.2"
#set page(width:auto,height:auto,margin:4pt)
#set text(font:"Times New Roman",size:7pt)
#show math.equation: set text(font:"STIX Two Math")

// Tile schematic of a crossing-lattice map. Each source vertex is a copy line
// through tile centers. Open square: CROSS. Filled square: CROSS+EDGE. Dot: direct
// edge, where a line ends touching a neighbor's line; nothing crosses.
// Turns and single-line passes are plain line pieces.
#let scheme(s, u: .5, labels: true) = cetz.canvas({
  import cetz.draw: *
  let xy(t) = (u*t.col, -u*t.row)
  let key(t) = str(t.row)+","+str(t.col)
  let kind = (:)
  for t in s.tiles { kind.insert(key(t), t.kind) }
  let unit(a, b) = {
    let d = (b.at(0)-a.at(0), b.at(1)-a.at(1))
    let n = calc.sqrt(d.at(0)*d.at(0)+d.at(1)*d.at(1))
    (d.at(0)/n, d.at(1)/n)
  }
  // Where each line is drawn to at a contact tile: its shortened end, or the
  // tile center if it passes through.
  let top = calc.min(..s.tiles.map(t=>t.row)); let left = calc.min(..s.tiles.map(t=>t.col))
  // Faint outlines of the tiles that lines occupy; each becomes a block of atoms.
  for t in s.tiles {
    rect((u*t.col - u/2, -u*t.row - u/2),(u*t.col + u/2, -u*t.row + u/2),stroke:(paint:luma(88%),thickness:.3pt))
  }
  for (v,pts) in s.lines {
    let ps = pts.map(xy)
    let d = if ps.len() > 1 {unit(ps.at(0), ps.at(1))} else {(1,0)}
    let e = if ps.len() > 1 {unit(ps.at(-2), ps.at(-1))} else {(1,0)}
    // Gadget ends run on to the tile edge; contact ends stop at the dot.
    let reach(t) = if kind.at(key(t), default: none) in ("X25","CE9") {.45} else {0}
    let a = reach(pts.at(0)); let b = reach(pts.at(-1))
    let start = (ps.at(0).at(0)-d.at(0)*u*a, ps.at(0).at(1)-d.at(1)*u*a)
    let end = (ps.at(-1).at(0)+e.at(0)*u*b, ps.at(-1).at(1)+e.at(1)*u*b)
    let body = if ps.len() > 1 {ps.slice(1, ps.len() - 1)} else {()}
    line(start,..body,end,stroke:.8pt)
  }
  // Row i and column i belong to the i-th vertex of the order, whether or
  // not its copy line has a horizontal or a vertical segment there.
  let order = s.at("order", default: s.lines.keys())
  let bottom = calc.max(..s.tiles.map(t=>t.row)); let right = calc.max(..s.tiles.map(t=>t.col))
  if labels {
    for c in range(left, right + 1) { content((u*c, -u*top + u*.5 + .22), anchor:"south", text(size:6pt,order.at(c))) }
    for r in range(top, bottom + 1) { content((u*left - u*.5 - .35, -u*r), anchor:"east", text(size:6pt,order.at(r))) }
  }
  for t in s.tiles {
    let p = xy(t)
    let h = u*.3
    if t.kind == "X25" { rect((p.at(0)-h,p.at(1)-h),(p.at(0)+h,p.at(1)+h),fill:white,stroke:.7pt) }
    else if t.kind == "CE9" { rect((p.at(0)-h,p.at(1)-h),(p.at(0)+h,p.at(1)+h),fill:black,stroke:none) }
    else if t.kind == "contact" { circle(p,radius:u*.13,fill:black,stroke:none) }
  }
})

#let glyph(kind) = cetz.canvas({
    import cetz.draw: *
    rect((0,-.16),(.34,.16),stroke:none)
    if kind == "X25" { rect((.06,-.1),(.26,.1),fill:white,stroke:.7pt) }
    else if kind == "CE9" { rect((.06,-.1),(.26,.1),fill:black,stroke:none) }
    else if kind == "end" {
      // Two line ends meet (L).
      line((.34,.08),(.1,.08),(.1,-.16),stroke:.8pt)
      circle((.1,.08),radius:.055,fill:black,stroke:none)
    } else {
      // One line ends on another that passes (T).
      line((0,.08),(.34,.08),stroke:.8pt); line((.17,.08),(.17,-.16),stroke:.8pt)
      circle((.17,.08),radius:.055,fill:black,stroke:none)
    }
  })
#let legend-item(kind, label) = grid(columns:2,column-gutter:3pt,align:horizon,
  glyph(kind), text(size:6.5pt,label))
#let key = grid(columns:3,column-gutter:14pt,align:horizon,
  legend-item("X25",[CROSS]),legend-item("CE9",[CROSS+EDGE]),
  // Both direct-edge shapes share one label.
  grid(columns:3,column-gutter:3pt,align:horizon,
    glyph("end"),glyph("side"),
    text(size:6.5pt,[Direct edge])))

// One row: the full lattice as tiles and as atoms, then the placement's tiles. The
// atoms of the crossing-lattice placement are in the flow figure.
// Every panel sits in a box of the same height, centered vertically; both
// schemes keep the same tile size so that their sizes compare directly.
#let H = 3.7cm
#let cell(body) = box(height: H, align(center + horizon, body))
#grid(columns:3,column-gutter:14pt,row-gutter:5pt,align:center+top,
  cell(scheme(data.grid.plain, u: .32)),
  cell(graph(data.grid.plain_atoms,width:5.4,height:3.6,atoms:false)),
  cell(scheme(data.grid.optimized, u: .32)),
  [(a) Full lattice: #data.grid.plain.tiles.filter(t=>t.kind in ("X25","CE9")).len() gadgets],
  [(b) Full lattice: #data.grid.plain_atoms.nodes.len() atoms],
  [(c) After reordering: #data.grid.optimized.tiles.filter(t=>t.kind in ("X25","CE9")).len() gadgets],
)
#v(2pt)
#align(center,key)
