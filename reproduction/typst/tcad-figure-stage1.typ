// TCAD Stage 1 figure: panels (a)-(c) of mis-figure-6.typ (face dual, route
// search, route insertion), with the chain styles and names of the TCAD text.
#import "mis-draw.typ": *
#import "@preview/cetz:0.4.2"
#set page(width:auto,height:auto,margin:4pt)
#set text(font:"Times New Roman",size:8pt)
#show math.equation: set text(font:"STIX Two Math")



#let red = rgb("9b2635")
#let blue = rgb("2b6cb0")
#let dual = (paint:blue,thickness:.8pt)
#let face(p, label, paint: blue, side: "south") = {
  import cetz.draw: *
  rect((p.at(0)-.12,p.at(1)-.12),(p.at(0)+.12,p.at(1)+.12),fill:paint,stroke:none)
  let at = if side == "south" {(p.at(0),p.at(1)+.17)} else if side == "north" {(p.at(0),p.at(1)-.17)} else if side == "west" {(p.at(0)+.19,p.at(1))} else {(p.at(0)-.19,p.at(1))}
  content(at,anchor:side,text(size:8pt,fill:paint,label))
}
#let site(p, l, ink: black) = {
  import cetz.draw: *
  circle(p,radius:.2,fill:white,stroke:(paint:ink,thickness:.5pt))
  content(p,text(size:7.5pt,fill:ink,l))
}

// (a) Face dual of the smallest interesting plane graph: a square with a
// diagonal. Two inner faces f1, f2 and the outer face f0. One dual edge
// crosses each of the five edges exactly once.
#let panel-a = cetz.canvas({
  import cetz.draw: *
  rect((-2.3,-2.1),(2.9,2.3),stroke:none)
  let (a,b,c,d) = ((-1,1),(1,1),(1,-1),(-1,-1))
  for (p,q) in ((a,b),(b,c),(c,d),(d,a),(a,c)) { line(p,q,stroke:(paint:luma(45%),thickness:.8pt)) }
  for p in (a,b,c,d) { circle(p,radius:.07,fill:luma(45%),stroke:none) }
  let f1 = (.35,.35); let f2 = (-.35,-.35); let f0 = (2.3,0)
  line(f1,f2,stroke:dual)                                   // across the diagonal
  line(f0,f1,stroke:dual)                                   // across the right side
  bezier(f0,f1,(2.3,1.9),(.45,1.9),stroke:dual)             // across the top
  bezier(f0,f2,(2.3,-1.9),(-.45,-1.9),stroke:dual)          // across the bottom
  bezier(f0,f2,(2.7,3.7),(-5.5,1.7),stroke:dual)           // over the top, across the left side
  face(f1,$f_1$,side:"west"); face(f2,$f_2$,side:"east"); face(f0,$f_0$,side:"west")
})

// (b, c) A complete network: the faces F1 (holding u) and F2 (holding t) are
// separated by a copy gadget of w; the outer face F0 surrounds everything.
// Solid = copy gadget (one vertex), dotted = direct edge (a source edge).
#let P = (-2,1); #let A = (0,1); #let Q = (2,1)
#let R = (-2,-1); #let B = (0,-1); #let S = (2,-1)
#let U = (-1.3,0); #let T = (1.3,0)
#let network(cut: false) = {
  import cetz.draw: *
  let copy = .7pt
  let even = (thickness:.7pt,dash:"densely-dotted")
  for (p,q) in ((P,A),(A,Q),(R,B),(B,S),(U,R),(T,S)) { line(p,q,stroke:even) }
  line(P,R,stroke:copy); line(Q,S,stroke:copy)
  if cut { line(A,(0,.17),stroke:copy); line((0,-.17),B,stroke:copy) } else { line(A,B,stroke:copy) }
  for (p,l) in ((P,"x"),(R,"x"),(A,"w"),(B,"w"),(Q,"y"),(S,"y"),(U,"u"),(T,"t")) { site(p,l) }
}
#let F1 = (-.8,.5); #let F2 = (.8,.5); #let F0 = (0,2.05)

#let panel-b = cetz.canvas({
  import cetz.draw: *
  rect((-3.2,-1.6),(3.2,2.4),stroke:none)
  network()
  for p in ((-1,1),(1,1),(-1,-1),(1,-1)) { content(p,text(fill:red,size:10pt,weight:"bold",sym.times)) }
  bezier(F0,F1,(-3.3,2.4),(-3.1,.3),stroke:dual)          // across x's copy gadget
  bezier(F0,F2,(3.3,2.4),(3.1,.3),stroke:dual)            // across y's copy gadget
  line(F1,F2,stroke:(paint:red,thickness:1.4pt),mark:(end:(symbol:">",fill:red)))
  face(F1,[$F_1$: 0],paint:black,side:"north"); face(F2,[$F_2$: 1],paint:red,side:"north"); face(F0,[$F_0$: 1],side:"west")
})

#let panel-c = cetz.canvas({
  import cetz.draw: *
  rect((-3.2,-1.6),(3.2,2.4),stroke:none)
  network(cut:true)
  let route = (paint:red,thickness:1.1pt)
  line(U,(0,0),stroke:route)
  line((0,0),(.65,0),stroke:route)
  line((.65,0),T,stroke:(..route,dash:"densely-dotted"))
  site(U,"u"); site(T,"t"); site((.65,0),"u")
  rect((-.17,-.17),(.17,.17),fill:white,stroke:.9pt)
  content((0,1.7),text(size:8pt)[$u w in.not E$: CROSS #h(6pt) $u w in E$: CROSS+EDGE])
})


#let cap(body) = align(center,text(size:8pt,body))
#grid(columns:(5.2cm,6cm,6cm),column-gutter:6pt,row-gutter:6pt,align:center+bottom,
  panel-a,panel-b,panel-c,
  cap[(a) Face dual: one node per face,\ one edge across each network edge],
  cap[(b) Direct edges are not crossable;\ fewest crossings from $F_1$ to $F_2$],
  cap[(c) The route becomes a branch of $u$\ and a direct edge; each crossing a gadget],
)
#v(4pt)
#align(center,grid(columns:8,column-gutter:5pt,align:horizon,
  cetz.canvas({import cetz.draw: *; line((0,0),(.45,0),stroke:.7pt)}),[copy gadget],
  cetz.canvas({import cetz.draw: *; line((0,0),(.45,0),stroke:(thickness:.7pt,dash:"densely-dotted"))}),[direct edge],
  cetz.canvas({import cetz.draw: *; line((0,0),(.45,0),stroke:(paint:blue,thickness:.8pt))}),[face-dual edge],
  cetz.canvas({import cetz.draw: *; line((0,0),(.45,0),stroke:(paint:red,thickness:1.1pt))}),[new route],
))
