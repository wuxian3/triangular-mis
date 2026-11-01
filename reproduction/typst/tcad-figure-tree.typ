// TCAD BRANCH-COPY gadget, set inline in the planarization section:
// K1 -> tree of copies (white) whose edges are subdivided by middle vertices (black).
// Same drawing conventions as tcad-figure-blocks.typ. Atoms sit on the
// triangular lattice: every edge joins lattice neighbors, and no other pair
// is at unit distance, so the gadget is an induced subgraph.
#import "@preview/cetz:0.4.2"
#set page(width:auto,height:auto,margin:4pt)
#set text(font:"Times New Roman",size:8pt)
#show math.equation: set text(font:"STIX Two Math")

#cetz.canvas({
  import cetz.draw: *
  let r = .1
  let u = .62
  let h3 = calc.sqrt(3) / 2
  let cx = 3.0
  // Three arms leave the branch copy a2 along lattice directions 0, 120, 240 degrees.
  let dirs = ((1, 0), (-.5, h3), (-.5, -h3))
  let c = (cx, 0)
  let at(d, k) = (c.at(0) + k * u * d.at(0), c.at(1) + k * u * d.at(1))
  // Tree edges.
  for d in dirs { line(c, at(d, 2), stroke:.6pt) }
  // Rewrite arrow with the MIS offset.
  line((.35,0),(1.45,0),stroke:.7pt,mark:(end:(symbol:">",fill:black,scale:.6)))
  content((.9,-.22),$+|B_v|$)
  // One-to-many boundary correspondence.
  let copies = ((c, none),)
  for d in dirs { copies.push((at(d, 2), d)) }
  // Control heights keep the arcs apart: a2 lowest, then a3, then a1 above.
  let lift = (.15, .38, .3 + .035 * (c.at(0) - u), .3 + .035 * (c.at(0) - u))
  for (j, (p, d)) in copies.enumerate() {
    let (x, y) = p
    let sg = if y < -.01 { -1 } else { 1 }
    let hh = y + sg * lift.at(j)
    bezier((.03, sg * r),(x - .03, y + sg * r + sg * .01),(x * .3, hh),(x * .8, hh),
      stroke:(paint:luma(45%),thickness:.45pt,dash:"dashed"),
      mark:(end:(symbol:">",fill:luma(45%),scale:.45)))
  }
  circle((0,0),radius:r,fill:white,stroke:.6pt)
  // Vertices and labels.
  circle(c,radius:r,fill:white,stroke:.6pt)
  content((c.at(0) + .02, c.at(1) - .3),text(size:7pt,$a_2$))
  let names = (($a_3$, $b_2$), ($a_1$, $b_1$), ($a_4$, $b_3$))
  for (i, d) in dirs.enumerate() {
    let b = at(d, 1)
    let a = at(d, 2)
    circle(b,radius:r,fill:black,stroke:.6pt)
    circle(a,radius:r,fill:white,stroke:.6pt)
    let off = (d.at(0) * .3, d.at(1) * .3)
    if i == 0 { off = (.05, -.3) }
    content((a.at(0) + off.at(0), a.at(1) + off.at(1)),text(size:7pt,names.at(i).at(0)))
    let boff = if i == 0 { (0, -.3) } else { (-.28, 0) }
    content((b.at(0) + boff.at(0), b.at(1) + boff.at(1)),text(size:7pt,names.at(i).at(1)))
  }
})
