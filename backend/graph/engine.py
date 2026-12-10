import networkx as nx
from backend.models import Bundle


class GraphEngine:
    def __init__(self, bundle: Bundle):
        self.graph = nx.MultiDiGraph()
        records = [r.model_dump(mode="json") for r in bundle.records]
        for record in records:
            if record["kind"] in {"concept", "question", "claim"}:
                self.graph.add_node(record["id"], **record)
        for record in records:
            if record["kind"] == "relationship":
                if (
                    record["source"] not in self.graph
                    or record["target"] not in self.graph
                ):
                    raise ValueError(f"Dangling relationship {record['id']}")
                self.graph.add_edge(
                    record["source"], record["target"], key=record["id"], **record
                )
        self.all_graph = self.graph.copy()
        self.graph.remove_edges_from(
            [
                (a, b, k)
                for a, b, k, d in self.graph.edges(keys=True, data=True)
                if d["review_status"] == "rejected"
            ]
        )

    def require(self, node: str):
        if node not in self.graph:
            raise KeyError(node)

    def filtered(
        self,
        provenance=None,
        review_status=None,
        discipline=None,
        relationship_type=None,
    ):
        graph = (self.all_graph if review_status == "rejected" else self.graph).copy()
        graph.remove_edges_from(
            [
                (a, b, k)
                for a, b, k, d in graph.edges(keys=True, data=True)
                if (provenance and d["provenance"] != provenance)
                or (review_status and d["review_status"] != review_status)
                or (relationship_type and d["type"] != relationship_type)
            ]
        )
        if discipline:
            graph.remove_nodes_from(
                [
                    n
                    for n, d in graph.nodes(data=True)
                    if discipline not in d["disciplines"]
                ]
            )
        return graph

    def neighbors(self, node: str):
        self.require(node)
        return sorted(
            set(self.graph.successors(node)) | set(self.graph.predecessors(node))
        )

    def traverse(self, node: str, method="bfs", depth=10):
        self.require(node)
        if method not in {"bfs", "dfs"}:
            raise ValueError("method must be bfs or dfs")
        if depth == 0:
            return [node]
        walk = nx.bfs_tree if method == "bfs" else nx.dfs_tree
        return list(walk(self.graph, node, depth_limit=depth))

    def path(self, start: str, end: str, directed=True):
        self.require(start)
        self.require(end)
        try:
            return nx.shortest_path(
                self.graph if directed else self.graph.to_undirected(), start, end
            )
        except nx.NetworkXNoPath:
            return []

    def neighborhood(self, node: str, depth=1, limit=40, **filters):
        self.require(node)
        graph = self.filtered(**filters)
        if node not in graph:
            return {"nodes": [], "relationships": [], "truncated": False}
        distances = nx.single_source_shortest_path_length(
            graph.to_undirected(), node, cutoff=depth
        )
        ordered = sorted(distances, key=lambda n: (distances[n], n))
        ids = ordered[:limit]
        sub = graph.subgraph(ids)
        return {
            "nodes": [sub.nodes[n] for n in ids],
            "relationships": [d for _, _, d in sub.edges(data=True)],
            "truncated": len(ordered) > limit,
        }

    def components(self):
        return [sorted(c) for c in nx.weakly_connected_components(self.graph)]

    def centrality(self):
        return nx.degree_centrality(nx.DiGraph(self.graph))

    def cross_paths(self, start: str, limit=10):
        self.require(start)
        origin = set(self.graph.nodes[start]["disciplines"])
        paths = nx.single_source_shortest_path(
            self.graph.to_undirected(), start, cutoff=4
        )
        results = []
        for end, path in paths.items():
            new = set(self.graph.nodes[end]["disciplines"]) - origin
            if end != start and new:
                results.append(
                    {"target": end, "path": path, "new_disciplines": sorted(new)}
                )
        return sorted(results, key=lambda p: (len(p["path"]), p["target"]))[:limit]
