// TCAD compaction figure (Stage 3). (a) The three axes of the triangular
// lattice. (b, c) One pass with free axes A0 and A1 on a small drawing: a
// rigid gadget, a chain of u with two segments, and a chain of w.
#import "@preview/cetz:0.4.2"
#set page(width:auto,height:auto,margin:4pt)
#set text(font:"Times New Roman",size:8pt)
#show math.equation: set text(font:"STIX Two Math")

#let ring = ((1,0),(0,1),(-1,1),(-1,0),(0,-1),(1,-1))
#let ink = rgb("0072b2")
#let warm = rgb("d55e00")

// (a) A site, its six neighbors, and one line of constant value per axis.
#let axes-panel = cetz.canvas({
  import cetz.draw: *
  let s = .62
  let xy(p) = (s*(p.at(0)+p.at(1)/2), s*calc.sqrt(3)*p.at(1)/2)
  rect((-1.95,-1.35),(1.6,1.35),stroke:none)
  // A_0 = q is constant along (0,1), A_1 = r along (1,0), A_2 = q+r along (1,-1).
  let axis-line(d, body, t) = {
    line(xy((-2*d.at(0),-2*d.at(1))),xy((2*d.at(0),2*d.at(1))),
      stroke:(paint:luma(55%),thickness:.5pt,dash:"dashed"))
    content(xy((t*d.at(0),t*d.at(1))), body)
  }
  axis-line((0,1),$A_0$,2.35)
  axis-line((1,0),$A_1$,-2.3)
  axis-line((1,-1),$A_2$,2.4)
  for d in ring { line(xy((0,0)),xy(d),stroke:.6pt) }
  for d in ring { circle(xy(d),radius:.07,fill:black,stroke:none) }
  circle(xy((0,0)),radius:.09,fill:white,stroke:.7pt)
})

// (b, c) Axial coordinates. The gadget is rigid; u's chain has a segment
// along (1,0), which stretches along A0, and one along (0,1), which stretches
// along A1. The chain of w is kept apart from u's second segment along A0,
// the axis on which the pair is widest in (b).
#let gadget = ((0,0),(1,0),(0,1),(-1,1))
#let drawing(corner, top) = cetz.canvas({
  import cetz.draw: *
  let s = .33
  let xy(p) = (s*(p.at(0)+p.at(1)/2), s*calc.sqrt(3)*p.at(1)/2)
  rect(xy((-1,-1)),(xy((11,0)).at(0),xy((0,7)).at(1)),stroke:none)
  for q in range(-4,12) { for r in range(-1,8) {
    let p = xy((q,r))
    if p.at(0) >= xy((-1,0)).at(0) and p.at(0) <= xy((11,0)).at(0) {
      circle(p,radius:.018,fill:luma(78%),stroke:none)
    }
  } }
  // Gadget: rigid block.
  let g = gadget.map(xy)
  line(..(xy((-1.6,-.5)),xy((1.6,-.5)),xy((1.1,1.6)),xy((-2.1,1.6))),close:true,
    fill:luma(92%),stroke:none)
  for (i,a) in gadget.enumerate() { for b in gadget.slice(i+1) {
    if (b.at(0)-a.at(0),b.at(1)-a.at(1)) in ring { line(xy(a),xy(b),stroke:.5pt) }
  } }
  // u: from the gadget pin (1,0) east to the corner, then along (0,1).
  let u = range(1,corner+1).map(q=>(q,0)) + range(1,top+1).map(r=>(corner,r))
  line(..u.map(xy),stroke:.6pt)
  // w: a chain along (0,1) at q = 4.
  let w = range(2,7).map(r=>(4,r))
  line(..w.map(xy),stroke:.6pt)
  for p in gadget { circle(xy(p),radius:.06,fill:black,stroke:none) }
  for p in u.slice(1) + w { circle(xy(p),radius:.05,fill:black,stroke:none) }
  content((xy((corner,top)).at(0)+.22,xy((corner,top)).at(1)),text(size:7.5pt)[$u$])
  content((xy((4,6)).at(0)+.22,xy((4,6)).at(1)),text(size:7.5pt)[$w$])
  // The separation of w from u's second segment, along A0.
  let (a,b) = (xy((4,2)),xy((corner,2)))
  let y = a.at(1) - .16
  line((a.at(0)+.04,y),(b.at(0) - .04,y),stroke:(paint:warm,thickness:.6pt),
    mark:(start:(symbol:">",fill:warm,scale:.45),end:(symbol:">",fill:warm,scale:.45)))
  content((a.at(0) - .06,y),anchor:"east",text(size:7pt,fill:warm)[$Delta A_0=#(corner - 4)$])
})
#let before = drawing(8,4)
#let after = drawing(6,2)

#let cap(body) = align(center,text(size:8pt,body))
#grid(columns:(3.1cm,5.7cm),column-gutter:4pt,row-gutter:5pt,align:center+horizon,
  axes-panel,
  align(left,text(size:8pt)[
    Sites $x,y$ are adjacent $<=>$ $|A_k (x)-A_k (y)|<=1$ for $k=0,1,2$.\
    A segment keeps one axis constant.\
    A pass frees two axes, here $A_0,A_1$:\
    #h(6pt)$u$'s segment along $(1,0)$ shrinks in $A_0$,\
    #h(6pt)$u$'s segment along $(0,1)$ shrinks in $A_1$,\
    #h(6pt)$w$ stays $>=2$ apart in $A_0$.
  ]),
  cap[(a) Lines of constant $A_k$],
  [],
)
#v(2pt)
#grid(columns:2,column-gutter:10pt,row-gutter:5pt,align:center+bottom,
  before, after,
  cap[(b) Before: $u$ has 11 edges],
  cap[(c) After one pass: 7 edges],
)
