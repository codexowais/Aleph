"""Self-contained browser fixture: mocked Wikimedia, isolated local SQLite, no network."""

import asyncio
import os
from pathlib import Path
import httpx
import uvicorn
from backend.models import Bundle
from backend.storage.store import Store
from backend.ingestion.client import WikimediaClient
from backend.ingestion.service import Importer

ROOT = Path(__file__).resolve().parents[1]


async def prepare(path):
    store = Store(path)
    store.import_bundle(
        Bundle.model_validate_json(
            (ROOT / "knowledge/curated/genesis.json").read_text(encoding="utf-8")
        )
    )

    def handler(request):
        return httpx.Response(
            200,
            json={
                "query": {
                    "pages": [
                        {
                            "pageid": 5926,
                            "title": "Computation",
                            "fullurl": "https://en.wikipedia.org/wiki/Computation",
                            "extract": "Synthetic browser-test fixture. This is not an extract from Wikipedia.",
                            "pageprops": {},
                            "revisions": [
                                {"revid": 1, "timestamp": "2026-12-09T00:00:00Z"}
                            ],
                            "links": [{"ns": 0, "title": "Mathematics"}],
                        }
                    ]
                }
            },
        )

    async with WikimediaClient(
        store, transport=httpx.MockTransport(handler), interval=0
    ) as client:
        await Importer(store, client).run("Computation")


if __name__ == "__main__":
    # A unique fixture DB avoids reusing live source data or altering the user's collection.
    import tempfile

    with tempfile.TemporaryDirectory(prefix="aleph-e2e-") as directory:
        path = Path(directory) / "fixture.db"
        asyncio.run(prepare(path))
        os.environ["ALEPH_DB"] = str(path)
        os.environ["ALEPH_OFFLINE"] = "1"
        uvicorn.run("backend.api.app:app", host="127.0.0.1", port=8001)
