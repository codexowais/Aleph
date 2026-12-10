"""Explicit bounded import; hyperlinks become REFERENCES only between known nodes."""

from collections import deque
from urllib.parse import quote
from backend.models import Bundle, Concept, Source, Relationship, now
from backend.ingestion.client import (
    WikimediaClient,
    BudgetExceeded,
    OfflineMiss,
    UpstreamError,
)
from backend.storage.store import Store


class Importer:
    def __init__(self, store: Store, client: WikimediaClient):
        self.store, self.client = store, client
        self.previous_relationships = {}

    def preserve_metadata(self, records):
        for record in records:
            old = self.store.get(record.id) or self.previous_relationships.get(
                record.id
            )
            if not old:
                continue
            if (
                record.kind == "relationship"
                and old.get("review_status") == "rejected"
                and all(
                    old.get(k) == getattr(record, k)
                    for k in ("source", "target", "type", "provenance")
                )
            ):
                record.review_status = "rejected"
                record.reviewer = old.get("reviewer")
                record.reviewed_at = old.get("reviewed_at")
            record.created_at = old["created_at"]
            ignored = {"created_at", "updated_at", "revision"}
            changed = {
                k: v
                for k, v in record.model_dump(mode="json").items()
                if k not in ignored
            } != {k: v for k, v in old.items() if k not in ignored}
            record.revision = old["revision"] + int(changed)
            record.updated_at = now() if changed else old["updated_at"]

    async def run(self, title: str, max_articles=1, depth=0):
        if not 1 <= max_articles <= 100 or not 0 <= depth <= 3:
            raise ValueError("max_articles must be 1..100 and depth 0..3")
        pending, seen, canonical = deque([(title, 0)]), set(), set()
        report = {"imported": 0, "errors": [], "nodes": [], "stopped": None}
        while pending and report["imported"] < max_articles:
            name, level = pending.popleft()
            if name.casefold() in seen:
                continue
            seen.add(name.casefold())
            # Dataset-wide ceiling, in addition to this job's article/request/depth limits.
            if self.store.stats()["articles"] >= 100:
                report["stopped"] = "Dataset article ceiling (100) reached"
                break
            try:
                page = await self.client.article(name)
                if page["pageid"] in canonical:
                    continue
                canonical.add(page["pageid"])
                entity = None
                qid = page.get("pageprops", {}).get("wikibase_item")
                if qid:
                    try:
                        entity = await self.client.entity(qid)
                    except (
                        BudgetExceeded,
                        OfflineMiss,
                        UpstreamError,
                        ValueError,
                    ) as error:
                        report["errors"].append(f"Wikidata {qid}: {error}")
                node_id = self.persist(page, entity)
                report["nodes"].append(node_id)
                report["imported"] += 1
                if level < depth:
                    # Queue size bounded even for articles with thousands of outgoing links.
                    for link in page["links"]:
                        if len(pending) >= 100:
                            break
                        if link["title"].casefold() not in seen:
                            pending.append((link["title"], level + 1))
            except (BudgetExceeded, OfflineMiss, UpstreamError, ValueError) as error:
                report["errors"].append(f"{name}: {error}")
                if isinstance(error, (BudgetExceeded, OfflineMiss, UpstreamError)):
                    report["stopped"] = str(error)
                    break
        self.reconcile_links()
        report.update(requests=self.client.requests, cache_hits=self.client.cache_hits)
        return report

    def persist(self, page: dict, entity: dict | None):
        title = page["title"]
        node_id, source_id = f"wp:{page['pageid']}", f"src:wp:{page['pageid']}"
        rev = page.get("revisions", [{}])[0].get("revid")
        url = page.get(
            "fullurl", "https://en.wikipedia.org/wiki/" + quote(title.replace(" ", "_"))
        )
        source = Source(
            id=source_id,
            title=title,
            url=url,
            license="CC-BY-SA-4.0",
            attribution=f"Wikipedia contributors, {title}",
            retrieved_at=page.get("retrieved_at") or now(),
            revision_id=str(rev) if rev else None,
            revision_url=f"https://en.wikipedia.org/w/index.php?oldid={rev}"
            if rev
            else None,
            history_url=f"https://en.wikipedia.org/w/index.php?title={quote(title)}&action=history",
            extract=page.get("extract", ""),
            metadata={
                "provider": "wikipedia",
                "pageid": page["pageid"],
                "links": page["links"],
                "redirects": page["redirects"],
                "revision": page.get("revisions", []),
                "modified": False,
            },
        )
        existing = self.store.get(node_id)
        node = Concept(
            id=node_id,
            title=title,
            summary=page.get("extract", ""),
            sources=[source_id],
            wikidata_id=page.get("pageprops", {}).get("wikibase_item"),
            article_title=title,
            disciplines=existing.get("disciplines", []) if existing else [],
        )
        records = [source, node]
        if entity and "missing" not in entity:
            qid = entity["id"]
            wd_source = Source(
                id=f"src:wd:{qid}",
                title=f"Wikidata {qid}",
                url=f"https://www.wikidata.org/wiki/{qid}",
                license="CC0-1.0",
                attribution="Wikidata contributors",
                revision_id=str(entity.get("lastrevid", "")) or None,
                retrieved_at=entity.get("_aleph_retrieved_at") or now(),
                metadata={
                    "provider": "wikidata",
                    "entity": {
                        k: v for k, v in entity.items() if k != "_aleph_retrieved_at"
                    },
                },
            )
            records.append(wd_source)
            node.sources.append(wd_source.id)
        # Remove previous raw projections in the same transaction that replaces their source.
        self.previous_relationships.update(
            {r["id"]: r for r in self.store.records("relationship")}
        )
        self.preserve_metadata(records)
        self.store.import_bundle(
            Bundle(records=records),
            replace_evidence_sources={r.id for r in records if r.kind == "source"},
        )
        return node_id

    def reconcile_links(self):
        concepts = self.store.records("concept")
        titles = {
            c["article_title"].casefold(): c["id"]
            for c in concepts
            if c.get("article_title")
        }
        sources = self.store.records("source")
        for source in sources:
            if source["metadata"].get("provider") == "wikipedia":
                for redirect in source["metadata"].get("redirects", []):
                    titles[redirect["from"].casefold()] = (
                        f"wp:{source['metadata']['pageid']}"
                    )
        targets = {c["wikidata_id"]: c["id"] for c in concepts if c.get("wikidata_id")}
        records = []
        link_edges = {}
        for source in sources:
            if source["metadata"].get("provider") == "wikidata":
                entity = source["metadata"]["entity"]
                qid = entity["id"]
                origin = targets.get(qid)
                if origin:
                    for prop, statements in entity.get("claims", {}).items():
                        for index, statement in enumerate(statements):
                            value = (
                                statement.get("mainsnak", {})
                                .get("datavalue", {})
                                .get("value")
                            )
                            target = (
                                targets.get(value.get("id"))
                                if isinstance(value, dict)
                                else None
                            )
                            if target:
                                records.append(
                                    Relationship(
                                        id=f"r:wd:{qid}:{prop}:{index}",
                                        source=origin,
                                        target=target,
                                        type="REFERENCES",
                                        provenance="wikidata_statement",
                                        evidence=[source["id"]],
                                        justification=f"Wikidata records property {prop}; inspect the original statement, rank and references before interpretation.",
                                        metadata={
                                            "property": prop,
                                            "statement": statement,
                                        },
                                    )
                                )
            if source["metadata"].get("provider") != "wikipedia":
                continue
            origin = f"wp:{source['metadata']['pageid']}"
            for link in source["metadata"]["links"]:
                target = titles.get(link["title"].casefold())
                if target and target != origin:
                    edge_id = f"r:link:{origin}:{target}"
                    if edge_id not in link_edges:
                        link_edges[edge_id] = Relationship(
                            id=edge_id,
                            source=origin,
                            target=target,
                            type="REFERENCES",
                            justification="The Wikipedia article contains one or more links resolving to this target. A hyperlink is not a verified intellectual relationship.",
                            evidence=[source["id"]],
                            provenance="wikipedia_link",
                            metadata={"linked_titles": []},
                        )
                    link_edges[edge_id].metadata["linked_titles"].append(link["title"])
            # Connect an editorial concept to its imported reading using an explicit source pointer.
            for concept in concepts:
                if (
                    concept["id"] != origin
                    and concept.get("article_title", "") == source["title"]
                ):
                    records.append(
                        Relationship(
                            id=f"r:reading:{concept['id']}:{origin}",
                            source=concept["id"],
                            target=origin,
                            type="REFERENCES",
                            justification="This imported article is background reading for the editorial concept; it does not verify every connected claim.",
                            evidence=[source["id"]],
                            provenance="editorial",
                        )
                    )
        records.extend(link_edges.values())
        self.preserve_metadata(records)
        self.store.import_bundle(
            Bundle(records=records),
            replace_provenances={"wikipedia_link", "wikidata_statement"},
        )
