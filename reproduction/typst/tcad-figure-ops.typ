// TCAD schematic of joining u to a pending neighbor v in planarize.
// Styles match tcad-figure-planar.typ: one color per vertex, solid branches,
// dotted direct edges, open square for CROSS.
#import "@preview/cetz:0.4.2"
#set page(width:auto,height:auto,margin:4pt)
#set text(font:"Times New Roman",size:7pt)
#show math.equation: set text(font:"STIX Two Math")

#let tone = (u:rgb("#4e79a7"), v:rgb("#f28e2b"), x:rgb("#59a14f"), y:rgb("#b07aa1"))

#let branch(owner, ..ps) = cetz.draw.line(..ps, stroke:1.1pt+tone.at(owner))
#let direct(p, q) = cetz.draw.line(p, q, stroke:(paint:black, thickness:.6pt, dash:"densely-dotted"))
#let copy(p, owner, label: none, side: "south") = {
  import cetz.draw: *
  circle(p, radius:.13, fill:white, stroke:.7pt+tone.at(owner))
  content(p, text(size:5.5pt, emph(owner)))
  if label != none {
    let d = (south:(0,-.26), north:(0,.26), east:(.27,0), west:(-.27,0)).at(side)
    content((p.at(0)+d.at(0), p.at(1)+d.at(1)), text(size:6.5pt, emph(label)))
  }
}
#let crossedge(p) = cetz.draw.rect((p.at(0)-.1,p.at(1)-.1),(p.at(0)+.1,p.at(1)+.1),fill:black,stroke:none)
#let cross(p) = cetz.draw.rect((p.at(0)-.1,p.at(1)-.1),(p.at(0)+.1,p.at(1)+.1),fill:white,stroke:.8pt)

// Joining u to a pending neighbor v. Branches of x and y cross T_u and, with the direct
// edge xy and T_u, enclose the face that holds T_v. The endpoints of T_u
// lie outside it.
// (a) The route leaves from a new copy s inside that face: no crossing.
// (b) Without a branch, T_v crosses T_u, which needs a CROSS+EDGE.
#let route-panel(mode) = cetz.canvas({
  import cetz.draw: *
  rect((0,0),(3.5,2.3),stroke:none)
  branch("u", (.2,.5), (3.3,.5))
  branch("x", (.9,.1), (.9,2.1))
  branch("y", (2.75,.1), (2.75,2.1))
  direct((.9,2.1), (2.75,2.1))
  branch("v", (2.35,.9), (2.35,1.8))
  cross((.9,.5)); cross((2.75,.5))
  if mode == "tree" {
    branch("u", (1.25,.5), (1.25,.9), (1.85,.9))
    direct((1.85,.9), (2.35,.9))
    copy((1.85,.9), "u")
    copy((1.25,.5), "u", label:"s", side:"south")
  } else if mode == "path" {
    branch("v", (2.35,.9), (2.35,.12))
    crossedge((2.35,.5))
    copy((2.35,.12), "v")
  }
  copy((.2,.5), "u"); copy((3.3,.5), "u")
  copy((.9,.1), "x"); copy((.9,2.1), "x")
  copy((2.75,.1), "y"); copy((2.75,2.1), "y")
  if mode != "path" { copy((2.35,.9), "v") }
  copy((2.35,1.8), "v")
})

#let title(body) = align(center, text(size:7.5pt, body))

#grid(columns:2, column-gutter:10pt, row-gutter:3pt, align:center+horizon,
  route-panel("tree"), route-panel("path"),
  title[(a) Branching $T_u$: no new crossing], title[(b) Path-shaped $T_u$: one new crossing],
)
