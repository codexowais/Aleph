import pytest
from pydantic import ValidationError
from backend.models import Concept, Question, Relationship, Source, Bundle
from backend.storage.store import Store


def sample():
    return Bundle(
        records=[
            Source(
                id="s:1",
                title="Editorial",
                url="https://example.org",
                license="CC0",
                attribution="Test",
            ),
            Concept(id="c:1", title="Time", disciplines=["Physics"], sources=["s:1"]),
            Question(
                id="q:1",
                text="What is time?",
                concepts=["c:1"],
                disciplines=["Physics"],
            ),
            Relationship(
                id="r:1",
                source="q:1",
                target="c:1",
                type="RELATED_TO",
                justification="The question concerns time.",
                provenance="editorial",
            ),
        ]
    )


def test_review_requires_evidence_and_reviewer():
    with pytest.raises(ValidationError):
        Relationship(
            id="r",
            source="a",
            target="b",
            type="EXPLAINS",
            justification="A reason",
            provenance="curated",
            review_status="reviewed",
        )


def test_raw_link_cannot_be_verified_semantics():
    with pytest.raises(ValidationError):
        Relationship(
            id="r",
            source="a",
            target="b",
            type="EXPLAINS",
            justification="link",
            provenance="wikipedia_link",
        )


def test_roundtrip_search_and_dangling_rollback(tmp_path):
    store = Store(tmp_path / "graph.db")
    store.import_bundle(sample())
    assert store.search("time?")[0]["id"] in {"q:1", "c:1"}
    assert store.search('" OR *') == []
    exported = store.export_bundle()
    assert len(exported.records) == 4
    other = Store(tmp_path / "other.db")
    other.import_bundle(exported)
    assert other.get("q:1")["text"] == "What is time?"
    bad = Bundle(
        records=[
            Concept(id="c:new", title="New"),
            Relationship(
                id="r:bad",
                source="c:new",
                target="missing",
                type="RELATED_TO",
                justification="Invalid target",
                provenance="editorial",
            ),
        ]
    )
    with pytest.raises(ValueError, match="missing"):
        store.import_bundle(bad)
    assert store.get("c:new") is None


def test_sources_and_concepts_must_resolve_to_correct_types(tmp_path):
    store = Store(tmp_path / "g.db")
    with pytest.raises(ValueError):
        store.import_bundle(
            Bundle(records=[Question(id="q", text="Why?", sources=["missing"])])
        )


def test_cache_persists(tmp_path):
    path = tmp_path / "g.db"
    Store(path).cache_put("key", {"query": {"pages": []}})
    assert Store(path).cache_get("key") == {"query": {"pages": []}}


def test_json_schema_rejects_review_without_evidence():
    import jsonschema

    raw = {
        "id": "r",
        "source": "a",
        "target": "b",
        "type": "RELATED_TO",
        "justification": "Route",
        "provenance": "curated",
        "review_status": "reviewed",
    }
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(raw, Relationship.model_json_schema())


def test_invalid_or_naive_record_dates_are_rejected():
    with pytest.raises(ValidationError):
        Question(id="q", text="Why?", created_at="yesterday")
    with pytest.raises(ValidationError):
        Question(id="q", text="Why?", updated_at="2026-12-09T12:00:00")
