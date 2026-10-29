#include <ogdf/basic/CombinatorialEmbedding.h>
#include <ogdf/basic/GraphAttributes.h>
#include <ogdf/basic/Layout.h>
#include <ogdf/orthogonal/OrthoShaper.h>
#include <ogdf/orthogonal/OrthoRep.h>
#include <ogdf/planarity/PlanRep.h>
#include <iostream>
#include <iomanip>
#include <map>
#include <vector>
#include <stdexcept>
#include <queue>
using namespace ogdf;
int main() {
    setSeed(0);
    int n,m;
    if (!(std::cin>>n>>m)) return 1;
    Graph g;
    GraphAttributes ga(g,GraphAttributes::nodeGraphics|GraphAttributes::edgeGraphics|
                          GraphAttributes::nodeType|GraphAttributes::edgeType);
    std::vector<node> nodes;
    std::vector<edge> edges;
    std::map<std::pair<int,int>,adjEntry> darts;
    for(int i=0;i<n;++i) {
        node v=g.newNode(); nodes.push_back(v);
    }
    for(int i=0;i<m;++i) {
        int a,b;std::cin>>a>>b;
        edge e=g.newEdge(nodes[a],nodes[b]);edges.push_back(e);
        darts[{a,b}]=e->adjSource(); darts[{b,a}]=e->adjTarget();
    }
    for(int i=0;i<n;++i) {
        int degree;std::cin>>degree;
        std::vector<adjEntry> order;
        for(int j=0;j<degree;++j) {int b;std::cin>>b;order.push_back(darts.at({i,b}));}
        g.sort(nodes[i],order);
    }
    if(!g.representsCombEmbedding()) throw std::runtime_error("invalid input embedding");
    PlanRep pg(ga);
    if(pg.numberOfCCs()!=1 || m==0) throw std::runtime_error("probe requires connected nontrivial graph");
    pg.initCC(0);
    if(!pg.representsCombEmbedding()) throw std::runtime_error("copy lost embedding");
    CombinatorialEmbedding embedding(pg);
    face outer=embedding.firstFace();
    for(face f:embedding.faces) if(f->size()>outer->size()) outer=f;
    embedding.setExternalFace(outer);
    // A point-vertex orthogonal representation, not a box-and-port layout.
    // Positive angles and degree <= 4 give a distinct direction to each dart.
    for(node v:pg.nodes) if(v->degree()>4)
        throw std::runtime_error("point orthogonal drawing requires degree <= 4");
    OrthoRep shape;
    std::string error;
    for(bool traditional:{false,true}) {
        OrthoShaper shaper;
        shaper.traditional(traditional);
        shaper.call(pg,embedding,shape);
        // On large inputs the progressive network's 32-bit flow costs can
        // overflow; OGDF then returns an invalid shape without an error.
        // The traditional network (unit bend costs) is the fallback.
        if(shape.check(error)) break;
        if(traditional) throw std::runtime_error(error);
    }
    for(node v:pg.nodes) for(adjEntry adj:v->adjEntries)
        if(shape.angle(adj)<1) throw std::runtime_error("point vertex has a zero angle");
    shape.normalize();
    shape.dissect();
    shape.orientate();
    Layout drawing(pg);
    // Rectangular faces turn coordinate assignment into two acyclic
    // difference-constraint graphs. Every segment has integer length >= 1.
    for(auto direction:{OrthoDir::East,OrthoDir::North}) {
        NodeArray<int> group(pg,-1);
        int count=0;
        for(node root:pg.nodes) {
            if(group[root]>=0) continue;
            std::queue<node> pending;
            pending.push(root);group[root]=count;
            while(!pending.empty()) {
                node v=pending.front();pending.pop();
                for(adjEntry adj:v->adjEntries) {
                    if(int(shape.direction(adj))%2==int(direction)%2) continue;
                    node w=adj->twinNode();
                    if(group[w]<0) {group[w]=count;pending.push(w);}
                }
            }
            ++count;
        }
        std::vector<std::vector<int>> next(count);
        std::vector<int> level(count,0),indegree(count,0);
        for(edge e:pg.edges) {
            auto d=shape.direction(e->adjSource());
            if(int(d)%2!=int(direction)%2) continue;
            int a=group[e->source()],b=group[e->target()];
            if(d!=direction) std::swap(a,b);
            next[a].push_back(b);++indegree[b];
        }
        std::queue<int> ready;
        for(int v=0;v<count;++v) if(!indegree[v]) ready.push(v);
        int visited=0;
        while(!ready.empty()) {
            int v=ready.front();ready.pop();++visited;
            for(int w:next[v]) {
                level[w]=std::max(level[w],level[v]+1);
                if(--indegree[w]==0) ready.push(w);
            }
        }
        if(visited!=count) throw std::runtime_error("cyclic orthogonal metric");
        for(node v:pg.nodes) {
            int value=level[group[v]];
            if(direction==OrthoDir::East) drawing.x(v)=value;
            else drawing.y(v)=value;
        }
    }
    shape.undissect();
    std::cout<<std::fixed<<std::setprecision(0);
    for(int i=0;i<n;++i) {
        node v=pg.copy(nodes[i]);
        std::cout<<"v "<<i<<" "<<drawing.x(v)<<" "<<drawing.y(v)<<"\n";
    }
    for(int i=0;i<m;++i) {
        DPolyline line;drawing.computePolyline(pg,edges[i],line);
        node a=pg.copy(edges[i]->source()),b=pg.copy(edges[i]->target());
        // computePolyline returns bends only. Export endpoints explicitly.
        std::cout<<"e "<<i<<" "<<line.size()+2;
        std::cout<<" "<<drawing.x(a)<<" "<<drawing.y(a);
        for(auto p:line) std::cout<<" "<<p.m_x<<" "<<p.m_y;
        std::cout<<" "<<drawing.x(b)<<" "<<drawing.y(b);
        std::cout<<"\n";
    }
}
