// TCAD copy gadget, set inline in Definition 1 (cf. Liu et al., Eq. 3.3):
// K1 -> COPY_k. Boundary vertices (odd indices) are white; dashed arcs give
// the one-to-many boundary correspondence.
#import "@preview/cetz:0.4.2"
#set page(width:auto,height:auto,margin:4pt)
#set text(font:"Times New Roman",size:8pt)
#show math.equation: set text(font:"STIX Two Math")

#cetz.canvas({
  import cetz.draw: *
  let r = .1
  let s = .62
  let x0 = 1.9
  // Path sites; none marks the ellipsis between p4 and p_{2k}.
  let labels = ($p_1$,$p_2$,$p_3$,$p_4$,none,$p_(2k)$,$p_(2k+1)$)
  let xs = range(labels.len()).map(i=>x0+s*i)
  let boundary = (0,2,6)
  line((xs.at(0),0),(xs.at(3),0),stroke:.6pt)
  line((xs.at(5),0),(xs.at(6),0),stroke:.6pt)
  line((xs.at(3),0),(xs.at(3)+.22,0),stroke:.6pt)
  line((xs.at(5)-.22,0),(xs.at(5),0),stroke:.6pt)
  content((xs.at(4),0),$dots.c$)
  // Rewrite arrow with the MIS offset.
  line((.35,0),(1.45,0),stroke:.7pt,mark:(end:(symbol:">",fill:black,scale:.6)))
  content((.9,-.22),$+k$)
  for i in boundary {
    let h = .3+.035*xs.at(i)
    bezier((.03,r),(xs.at(i)-.03,r+.01),(xs.at(i)*.3,h),(xs.at(i)*.8,h),
      stroke:(paint:luma(45%),thickness:.45pt,dash:"dashed"),
      mark:(end:(symbol:">",fill:luma(45%),scale:.45)))
  }
  circle((0,0),radius:r,fill:white,stroke:.6pt)
  for (i,l) in labels.enumerate() {
    if l == none {continue}
    circle((xs.at(i),0),radius:r,fill:if i in boundary {white} else {black},stroke:.6pt)
    content((xs.at(i),-.3),text(size:7pt,l))
  }
})
