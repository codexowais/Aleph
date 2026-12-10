"""A deterministic navigation heuristic. A score is NEVER factual confidence."""

import networkx as nx
from backend.graph.engine import GraphEngine


def jaccard(a, b):
    a, b = set(a), set(b)
    return len(a & b) / len(a | b) if a | b else 0.0


def rank_connections(engine: GraphEngine, origin: str, limit=10):
    engine.require(origin)
    graph = engine.graph
    start = graph.nodes[origin]
    distances = nx.single_source_shortest_path_length(graph.to_undirected(), origin)
    links = lambda n: {
        b
        for _, b, d in graph.out_edges(n, data=True)
        if d["provenance"] == "wikipedia_link"
    }
    scores = []
    for target, node in graph.nodes(data=True):
        if target == origin:
            continue
        edges = list(graph.get_edge_data(origin, target, default={}).values()) + list(
            graph.get_edge_data(target, origin, default={}).values()
        )
        signals = {
            "shared_concepts": jaccard(
                start.get("concepts", []), node.get("concepts", [])
            ),
            "wikidata": float(
                any(e["provenance"] == "wikidata_statement" for e in edges)
            ),
            "proximity": 1 / distances[target] if target in distances else 0,
            "shared_links": jaccard(links(origin), links(target)),
            "semantic_type": float(
                any(e["type"] not in {"RELATED_TO", "REFERENCES"} for e in edges)
            ),
            "evidence": float(any(e["evidence"] for e in edges)),
            "diversity": float(
                bool(set(node["disciplines"]) - set(start["disciplines"]))
            ),
        }
        weights = dict(
            shared_concepts=0.25,
            wikidata=0.15,
            proximity=0.2,
            shared_links=0.1,
            semantic_type=0.1,
            evidence=0.1,
            diversity=0.1,
        )
        score = round(sum(weights[k] * value for k, value in signals.items()), 6)
        if score > 0:
            scores.append(
                {
                    "target": target,
                    "score": score,
                    "signals": signals,
                    "review_status": "candidate",
                }
            )
    return sorted(scores, key=lambda r: (-r["score"], r["target"]))[:limit]
