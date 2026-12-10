import asyncio
import httpx
import pytest
from backend.storage.store import Store
from backend.ingestion.client import WikimediaClient, BudgetExceeded, OfflineMiss
from backend.ingestion.service import Importer


def page(title="Time"):
    return {
        "pageid": 12,
        "title": title,
        "fullurl": "https://en.wikipedia.org/wiki/Time",
        "extract": "An introductory extract.",
        "pageprops": {"wikibase_item": "Q11471"},
        "revisions": [{"revid": 42, "timestamp": "2026-01-01T00:00:00Z"}],
        "links": [{"ns": 0, "title": "Physics"}],
    }


@pytest.mark.asyncio
async def test_revision_history_is_not_crawled(tmp_path):
    def handler(request):
        return httpx.Response(
            200,
            json={
                "query": {"pages": [page()]},
                "continue": {"rvcontinue": "old-revision", "continue": "||links"},
            },
        )

    async with WikimediaClient(
        Store(tmp_path / "g.db"),
        transport=httpx.MockTransport(handler),
        interval=0,
        budget=1,
    ) as c:
        article = await c.article("Time")
        assert article["revisions"][0]["revid"] == 42
        assert c.requests == 1


@pytest.mark.asyncio
async def test_redirect_pagination_dedup_offline(tmp_path):
    calls = []

    def handler(request):
        calls.append(request)
        if request.url.params.get("plcontinue"):
            return httpx.Response(
                200,
                json={
                    "query": {
                        "pages": [{**page(), "links": [{"ns": 0, "title": "Space"}]}]
                    }
                },
            )
        return httpx.Response(
            200,
            json={
                "query": {
                    "redirects": [{"from": "Temporal", "to": "Time"}],
                    "pages": [page()],
                },
                "continue": {"continue": "||", "plcontinue": "12|0|Space"},
            },
        )

    store = Store(tmp_path / "a.db")
    async with WikimediaClient(
        store, transport=httpx.MockTransport(handler), interval=0, budget=3
    ) as client:
        a, b = await asyncio.gather(
            client.article("Temporal"), client.article("Temporal")
        )
        assert a == b and len(a["links"]) == 2
        assert a["redirects"][0]["to"] == "Time"
        assert len(calls) == 2
        assert "ALEPH" in calls[0].headers["User-Agent"]
    async with WikimediaClient(store, offline=True) as client:
        assert (await client.article("Temporal"))["title"] == "Time"
        with pytest.raises(OfflineMiss):
            await client.article("Uncached")


@pytest.mark.asyncio
async def test_retry_after_and_budget(tmp_path):
    calls, delays = [], []

    async def sleep(delay):
        delays.append(delay)

    def handler(request):
        calls.append(request)
        return (
            httpx.Response(429, headers={"Retry-After": "2"})
            if len(calls) == 1
            else httpx.Response(200, json={"query": {"search": []}})
        )

    async with WikimediaClient(
        Store(tmp_path / "g.db"),
        transport=httpx.MockTransport(handler),
        interval=0,
        budget=2,
        sleep=sleep,
    ) as c:
        await c.search("time")
        assert delays == [2.0]
        with pytest.raises(BudgetExceeded):
            await c.search("other")
    assert len(calls) == 2


@pytest.mark.asyncio
async def test_pacing_is_shared_between_api_jobs(tmp_path):
    delays = []

    async def sleep(delay):
        delays.append(delay)

    shared = {}
    store = Store(tmp_path / "g.db")
    transport = httpx.MockTransport(
        lambda r: httpx.Response(200, json={"query": {"search": []}})
    )
    for query in ("first", "second"):
        async with WikimediaClient(
            store, transport=transport, interval=1, sleep=sleep, pacing_state=shared
        ) as c:
            await c.search(query)
    assert len(delays) == 1 and 0 < delays[0] <= 1


@pytest.mark.asyncio
async def test_import_preserves_raw_statements_and_provenance(tmp_path):
    statement = {
        "id": "Q11471$x",
        "rank": "normal",
        "mainsnak": {
            "property": "P31",
            "snaktype": "value",
            "datavalue": {"value": {"id": "Q1"}},
        },
        "references": [{"hash": "abc"}],
        "qualifiers": {},
    }

    def handler(request):
        if request.url.host == "www.wikidata.org":
            return httpx.Response(
                200,
                json={
                    "entities": {
                        "Q11471": {
                            "id": "Q11471",
                            "lastrevid": 9,
                            "claims": {"P31": [statement]},
                        }
                    }
                },
            )
        return httpx.Response(200, json={"query": {"pages": [page()]}})

    store = Store(tmp_path / "g.db")
    async with WikimediaClient(
        store, transport=httpx.MockTransport(handler), interval=0, budget=3
    ) as client:
        report = await Importer(store, client).run("Time", max_articles=1, depth=0)
    assert report["imported"] == 1
    source = next(
        s
        for s in store.records("source")
        if s["metadata"].get("provider") == "wikipedia"
    )
    assert source["revision_id"] == "42" and source["license"] == "CC-BY-SA-4.0"
    wd = next(
        s
        for s in store.records("source")
        if s["metadata"].get("provider") == "wikidata"
    )
    assert wd["metadata"]["entity"]["claims"]["P31"][0] == statement
    assert all(
        r["type"] == "REFERENCES" and r["review_status"] == "unreviewed"
        for r in store.records("relationship")
    )
    assert store.stats()["articles"] == 1


@pytest.mark.asyncio
async def test_import_caps_and_missing_article(tmp_path):
    store = Store(tmp_path / "g.db")
    async with WikimediaClient(
        store,
        transport=httpx.MockTransport(
            lambda r: httpx.Response(
                200, json={"query": {"pages": [{"title": "X", "missing": True}]}}
            )
        ),
        interval=0,
    ) as c:
        with pytest.raises(ValueError):
            await Importer(store, c).run("X", max_articles=101)
        report = await Importer(store, c).run("X", max_articles=1)
        assert report["imported"] == 0 and report["errors"]


def test_reconciliation_is_order_independent_and_replaces_stale_edges(tmp_path):
    store = Store(tmp_path / "g.db")
    importer = Importer(store, None)
    a = {
        **page("A"),
        "pageid": 1,
        "pageprops": {"wikibase_item": "Q1"},
        "links": [{"title": "Alias B"}, {"title": "B"}],
        "redirects": [],
    }
    b = {
        **page("B"),
        "pageid": 2,
        "pageprops": {"wikibase_item": "Q2"},
        "links": [],
        "redirects": [{"from": "Alias B", "to": "B"}],
    }
    entity = {
        "id": "Q1",
        "claims": {"P31": [{"mainsnak": {"datavalue": {"value": {"id": "Q2"}}}}]},
    }
    importer.persist(a, entity)
    importer.reconcile_links()
    importer.persist(b, {"id": "Q2", "claims": {}})
    importer.reconcile_links()
    edges = store.records("relationship")
    assert {e["provenance"] for e in edges} == {"wikipedia_link", "wikidata_statement"}
    assert all(e["source"] == "wp:1" and e["target"] == "wp:2" for e in edges)
    assert next(e for e in edges if e["provenance"] == "wikipedia_link")["metadata"][
        "linked_titles"
    ] == ["Alias B", "B"]
    from backend.models import Bundle

    rejected = edges[0]
    rejected["review_status"] = "rejected"
    store.import_bundle(Bundle.model_validate({"records": [rejected]}))
    importer.reconcile_links()
    assert store.get(rejected["id"])["review_status"] == "rejected"
    importer.persist({**a, "links": []}, {"id": "Q1", "claims": {}})
    assert store.records("relationship") == []
    importer.reconcile_links()
    assert store.records("relationship") == []


@pytest.mark.asyncio
async def test_offline_replay_preserves_retrieval_timestamp(tmp_path):
    store = Store(tmp_path / "g.db")
    response = {**page(), "pageprops": {}}
    async with WikimediaClient(
        store,
        transport=httpx.MockTransport(
            lambda r: httpx.Response(200, json={"query": {"pages": [response]}})
        ),
        interval=0,
    ) as c:
        await Importer(store, c).run("Time")
    before = store.get("src:wp:12")["retrieved_at"]
    record_before = store.get("src:wp:12")
    async with WikimediaClient(store, offline=True) as c:
        await Importer(store, c).run("Time")
    assert store.get("src:wp:12")["retrieved_at"] == before
    assert store.get("src:wp:12")["created_at"] == record_before["created_at"]
    assert store.get("src:wp:12")["revision"] == record_before["revision"]


@pytest.mark.asyncio
async def test_hundred_article_ceiling_across_import_jobs(tmp_path):
    def handler(request):
        title = request.url.params["titles"]
        number = int(title[1:])
        links = [{"title": f"A{i}"} for i in range(1, 100)] if number == 0 else []
        return httpx.Response(
            200,
            json={
                "query": {
                    "pages": [
                        {
                            **page(title),
                            "pageid": number,
                            "pageprops": {},
                            "links": links,
                        }
                    ]
                }
            },
        )

    store = Store(tmp_path / "g.db")
    async with WikimediaClient(
        store, transport=httpx.MockTransport(handler), interval=0, budget=110
    ) as c:
        result = await Importer(store, c).run("A0", max_articles=100, depth=1)
        assert result["imported"] == 100
        assert result["requests"] == 100
        again = await Importer(store, c).run("A101")
        assert again["imported"] == 0 and "ceiling" in again["stopped"]
    assert store.stats()["articles"] == 100
