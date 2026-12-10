from fastapi.testclient import TestClient
from backend.api.app import create_app


def test_seed_and_exploration_contract(tmp_path):
    with TestClient(create_app(tmp_path / "g.db")) as c:
        assert c.get("/api/health").json()["status"] == "ok"
        assert c.get("/api/stats").json()["question"] >= 25
        node = c.get("/api/nodes/q:existence").json()
        assert node["text"] == "Why does anything exist at all?"
        assert c.get("/api/search", params={"q": "consciousness"}).json()["results"]
        graph = c.get("/api/graph", params={"node": "q:existence"}).json()
        assert len(graph["nodes"]) > 1
        assert all(
            e["justification"] and e["provenance"] for e in graph["relationships"]
        )
        assert c.get("/api/nodes/missing").status_code == 404
        assert c.get("/api/graph", params={"node": "missing"}).status_code == 404
        assert (
            c.get("/api/graph", params={"node": "q:existence", "depth": 99}).status_code
            == 422
        )
        assert (
            c.post(
                "/api/import/wikimedia", json={"title": "Time", "max_articles": 101}
            ).status_code
            == 422
        )
        assert c.get(
            "/api/paths",
            params={"start": "q:existence", "end": "q:time", "directed": False},
        ).json()["path"]
        bundle = c.get("/api/export").json()
        assert c.post("/api/import/protocol", json=bundle).status_code == 200
        assert c.get("/api/sources/" + node["sources"][0]).status_code == 200


def test_invalid_protocol_is_atomic_and_sources_not_nodes(tmp_path):
    with TestClient(create_app(tmp_path / "g.db")) as c:
        result = c.post(
            "/api/import/protocol",
            json={
                "records": [
                    {
                        "kind": "question",
                        "id": "bad",
                        "text": "What?",
                        "sources": ["missing"],
                    }
                ]
            },
        )
        assert result.status_code == 422
        assert c.get("/api/nodes/bad").status_code == 404
        assert c.get("/api/nodes/src:sep:nothingness").status_code == 404


def test_protocol_source_replacement_removes_obsolete_raw_projection(tmp_path):
    from backend.models import Bundle, Concept, Source, Relationship

    bundle = Bundle(
        records=[
            Concept(id="a", title="A"),
            Concept(id="b", title="B"),
            Source(
                id="s",
                title="A",
                url="https://en.wikipedia.org/wiki/A",
                license="CC-BY-SA-4.0",
                attribution="Wikipedia contributors",
                metadata={"provider": "wikipedia", "links": [{"title": "B"}]},
            ),
            Relationship(
                id="r",
                source="a",
                target="b",
                type="REFERENCES",
                provenance="wikipedia_link",
                evidence=["s"],
                justification="Raw link",
            ),
        ]
    )
    with TestClient(create_app(tmp_path / "g.db")) as c:
        assert (
            c.post(
                "/api/import/protocol", json=bundle.model_dump(mode="json")
            ).status_code
            == 200
        )
        source = bundle.records[2].model_dump(mode="json")
        source["metadata"]["links"] = []
        assert (
            c.post("/api/import/protocol", json={"records": [source]}).status_code
            == 200
        )
        assert c.get("/api/relationships/r").status_code == 404
