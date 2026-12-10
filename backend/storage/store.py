"""SQLite record store with atomic graph imports and safe FTS5 search."""

import json
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from backend.models import Bundle, now


class Store:
    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS records(id TEXT PRIMARY KEY, kind TEXT NOT NULL, body TEXT NOT NULL);
                CREATE INDEX IF NOT EXISTS records_kind ON records(kind);
                CREATE VIRTUAL TABLE IF NOT EXISTS search USING fts5(id UNINDEXED, text);
                CREATE TABLE IF NOT EXISTS cache(key TEXT PRIMARY KEY, body TEXT NOT NULL, retrieved_at TEXT NOT NULL);
            """)

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.path, timeout=30)
        db.row_factory = sqlite3.Row
        try:
            with db:
                yield db
        finally:
            db.close()

    def get(self, record_id: str):
        with self.connection() as db:
            row = db.execute(
                "SELECT body FROM records WHERE id=?", (record_id,)
            ).fetchone()
            return json.loads(row["body"]) if row else None

    def records(self, kind: str | None = None) -> list[dict]:
        with self.connection() as db:
            rows = db.execute(
                "SELECT body FROM records"
                + (" WHERE kind=?" if kind else "")
                + " ORDER BY id",
                (kind,) if kind else (),
            )
            return [json.loads(row["body"]) for row in rows]

    def import_bundle(
        self,
        bundle: Bundle,
        replace_provenances: set[str] | None = None,
        replace_evidence_sources: set[str] | None = None,
    ):
        # Validate against the proposed final state inside the same write transaction.
        incoming = [r.model_dump(mode="json") for r in bundle.records]
        if len({r["id"] for r in incoming}) != len(incoming):
            raise ValueError("Duplicate record identifiers in bundle")
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            merged = {
                r["id"]: r
                for r in (
                    json.loads(row["body"])
                    for row in db.execute("SELECT body FROM records")
                )
            }
            obsolete = [
                r["id"]
                for r in merged.values()
                if r["kind"] == "relationship"
                and (
                    r["provenance"] in (replace_provenances or set())
                    or (
                        r["provenance"] in {"wikipedia_link", "wikidata_statement"}
                        and set(r["evidence"]) & (replace_evidence_sources or set())
                    )
                )
            ]
            for record_id in obsolete:
                del merged[record_id]
            merged.update({r["id"]: r for r in incoming})
            for record in merged.values():
                refs = [
                    (s, {"source"})
                    for s in record.get("sources", []) + record.get("evidence", [])
                ]
                refs += [(c, {"concept"}) for c in record.get("concepts", [])]
                if record["kind"] == "relationship":
                    refs += [
                        (record[k], {"question", "concept", "claim"})
                        for k in ("source", "target")
                    ]
                for ref, kinds in refs:
                    if ref not in merged or merged[ref]["kind"] not in kinds:
                        raise ValueError(
                            f"{record['id']}: missing or invalid reference {ref}"
                        )
            db.executemany(
                "DELETE FROM records WHERE id=?",
                [(record_id,) for record_id in obsolete],
            )
            for record in incoming:
                db.execute(
                    "INSERT OR REPLACE INTO records VALUES(?,?,?)",
                    (record["id"], record["kind"], json.dumps(record)),
                )
                db.execute("DELETE FROM search WHERE id=?", (record["id"],))
                if record["kind"] in {"question", "concept", "claim"}:
                    text = " ".join(
                        [
                            record.get("title", record.get("text", "")),
                            record.get("summary", ""),
                            *record.get("disciplines", []),
                        ]
                    )
                    db.execute("INSERT INTO search VALUES(?,?)", (record["id"], text))

    def search(self, query: str, limit: int = 30):
        tokens = re.findall(r"\w+", query, flags=re.UNICODE)
        if not tokens:
            return []
        expression = " AND ".join('"' + t + '"*' for t in tokens[:20])
        with self.connection() as db:
            rows = db.execute(
                "SELECT r.body FROM search s JOIN records r ON r.id=s.id WHERE search MATCH ? ORDER BY rank LIMIT ?",
                (expression, limit),
            )
            return [json.loads(row["body"]) for row in rows]

    def export_bundle(self) -> Bundle:
        return Bundle.model_validate({"records": self.records()})

    def cache_get(self, key: str):
        entry = self.cache_entry(key)
        return entry["body"] if entry else None

    def cache_entry(self, key: str):
        with self.connection() as db:
            row = db.execute(
                "SELECT body,retrieved_at FROM cache WHERE key=?", (key,)
            ).fetchone()
            return (
                {"body": json.loads(row["body"]), "retrieved_at": row["retrieved_at"]}
                if row
                else None
            )

    def cache_put(self, key: str, body: dict):
        with self.connection() as db:
            db.execute(
                "INSERT OR REPLACE INTO cache VALUES(?,?,?)",
                (key, json.dumps(body), now()),
            )

    def stats(self):
        with self.connection() as db:
            counts = {
                r["kind"]: r["n"]
                for r in db.execute("SELECT kind,count(*) n FROM records GROUP BY kind")
            }
            counts["cached_requests"] = db.execute(
                "SELECT count(*) FROM cache"
            ).fetchone()[0]
        counts["articles"] = sum(
            1
            for r in self.records("source")
            if r["metadata"].get("provider") == "wikipedia"
        )
        return counts
