"""Opt-in bounded real Wikimedia test; keeps cache in a local database."""

import argparse
import asyncio
import json
from pathlib import Path
from backend.models import Bundle, now
from backend.storage.store import Store
from backend.ingestion.client import WikimediaClient
from backend.ingestion.service import Importer


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--title", default="Computation")
    args = parser.parse_args()
    store = Store("data/aleph.db")
    if not store.get("q:existence"):
        store.import_bundle(
            Bundle.model_validate_json(
                Path("knowledge/curated/genesis.json").read_text(encoding="utf-8")
            )
        )
    async with WikimediaClient(store, offline=args.offline, budget=8) as client:
        result = await Importer(store, client).run(args.title, max_articles=1, depth=0)
    result.update(
        tested_at=now(),
        offline=args.offline,
        title=args.title,
        limits={"articles": 1, "depth": 0, "requests": 8},
    )
    Path("docs/evidence").mkdir(parents=True, exist_ok=True)
    Path(
        "docs/evidence/" + ("offline" if args.offline else "live") + "-smoke.json"
    ).write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    if result["imported"] != 1:
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
