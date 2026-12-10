import pytest
from backend.models import Bundle, Concept, Relationship
from backend.graph.engine import GraphEngine
from backend.discovery.ranking import rank_connections


def graph():
    nodes = [
        Concept(id=n, title=n, disciplines=[d])
        for n, d in [
            ("a", "Physics"),
            ("b", "Math"),
            ("c", "Philosophy"),
            ("d", "Biology"),
        ]
    ]
    edges = [
        Relationship(
            id=f"r{i}",
            source=a,
            target=b,
            type="RELATED_TO",
            justification="Editorial route",
            provenance="editorial",
        )
        for i, (a, b) in enumerate([("a", "b"), ("b", "c"), ("c", "a")])
    ]
    return GraphEngine(Bundle(records=nodes + edges))


def test_traversal_cycles_and_disconnected_nodes():
    g = graph()
    assert g.traverse("a", "bfs") == ["a", "b", "c"]
    assert set(g.traverse("a", "dfs")) == {"a", "b", "c"}
    assert g.path("a", "c") == ["a", "b", "c"]
    assert g.path("a", "d") == []
    assert sorted(map(len, g.components())) == [1, 3]
    assert len(g.centrality()) == 4
    with pytest.raises(KeyError):
        g.path("missing", "a")


def test_neighborhood_filter_and_crossdisciplinary_paths():
    g = graph()
    assert len(g.neighborhood("a", 1)["nodes"]) == 3
    assert g.filtered(provenance="curated").number_of_edges() == 0
    assert g.cross_paths("a")[0]["path"][0] == "a"


def test_ranking_is_deterministic_explained_not_confidence():
    g = graph()
    scores = rank_connections(g, "a")
    assert scores == rank_connections(g, "a")
    assert all("signals" in r and r["review_status"] == "candidate" for r in scores)
    assert all(0 <= r["score"] <= 1 for r in scores)


def test_rejected_edges_do_not_support_paths_or_discovery():
    g = GraphEngine(
        Bundle(
            records=[
                Concept(id="a", title="A"),
                Concept(id="b", title="B"),
                Relationship(
                    id="r",
                    source="a",
                    target="b",
                    type="RELATED_TO",
                    justification="Rejected route",
                    provenance="editorial",
                    review_status="rejected",
                ),
            ]
        )
    )
    assert g.path("a", "b") == []
    assert rank_connections(g, "a") == []
    assert len(g.neighborhood("a")["relationships"]) == 0
    assert g.filtered(review_status="rejected").number_of_edges() == 1


def test_zero_depth_is_only_origin_for_both_traversals():
    assert graph().traverse("a", "dfs", depth=0) == ["a"]
    assert graph().traverse("a", "bfs", depth=0) == ["a"]
