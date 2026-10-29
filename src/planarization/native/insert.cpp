#include <ogdf/basic/Graph.h>
#include <ogdf/basic/simple_graph_alg.h>
#include <ogdf/planarity/PlanRepLight.h>
#include <ogdf/planarity/VariableEmbeddingInserter.h>
#include <iostream>
#include <stdexcept>
#include <vector>
using namespace ogdf;

int main() {
    setSeed(0);
    int n, m, s, t;
    if (!(std::cin >> n >> m >> s >> t)) return 1;
    Graph graph;
    std::vector<node> nodes;
    for (int i=0; i<n; ++i) nodes.push_back(graph.newNode());
    EdgeArray<bool> forbidden(graph, false);
    for (int i=0; i<m; ++i) {
        int a, b, blocked;
        std::cin >> a >> b >> blocked;
        forbidden[graph.newEdge(nodes.at(a), nodes.at(b))] = blocked;
    }
    edge inserted = graph.newEdge(nodes.at(s), nodes.at(t));
    PlanRep original(graph);
    PlanRepLight planar(original);
    if (planar.numberOfCCs()!=1) throw std::runtime_error("connected input required");
    planar.initCC(0);
    planar.delEdge(planar.copy(inserted));
    VariableEmbeddingInserter inserter;
    Array<edge> edges(1);
    edges[0] = inserted;
    auto result = inserter.call(planar, forbidden, edges);
    if (!Module::isSolution(result)) throw std::runtime_error("insertion has no solution");
    if (!planar.representsCombEmbedding()) throw std::runtime_error("nonplanar insertion result");
    for (edge e: graph.edges)
        if (forbidden[e] && planar.chain(e).size()!=1)
            throw std::runtime_error("forbidden edge crossed");
    int crossings = planar.chain(inserted).size()-1;
    planar.removeEdgePath(inserted);
    if (!planar.representsCombEmbedding()) throw std::runtime_error("nonplanar restored embedding");
    std::cout << crossings << '\n';
    for (int i=0; i<n; ++i) {
        std::cout << i;
        for (adjEntry adj: planar.copy(nodes[i])->adjEntries)
            std::cout << ' ' << planar.original(adj->twinNode())->index();
        std::cout << '\n';
    }
}
