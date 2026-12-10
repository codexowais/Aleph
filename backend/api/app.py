import asyncio
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from backend.models import Bundle, Provenance, RelationType
from backend.storage.store import Store
from backend.graph.engine import GraphEngine
from backend.discovery.ranking import rank_connections
from backend.discovery.engine import DiscoveryEngine, RankingConfig
import json
from backend.ingestion.client import (
    WikimediaClient,
    BudgetExceeded,
    OfflineMiss,
    UpstreamError,
)
from backend.ingestion.service import Importer

ROOT = Path(__file__).resolve().parents[2]


class ImportRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    max_articles: int = Field(default=1, ge=1, le=100)
    depth: int = Field(default=0, ge=0, le=3)
    request_budget: int = Field(default=20, ge=1, le=300)
    offline: bool = False


def create_app(db_path=None):
    @asynccontextmanager
    async def lifespan(app):
        store = Store(db_path or os.getenv("ALEPH_DB", str(ROOT / "data/aleph.db")))
        if not store.get("q:existence"):
            store.import_bundle(
                Bundle.model_validate_json(
                    (ROOT / "knowledge/curated/genesis.json").read_text(
                        encoding="utf-8"
                    )
                )
            )
        app.state.store = store
        app.state.import_lock = asyncio.Lock()
        app.state.pacing = {}
        yield

    app = FastAPI(
        title="ALEPH Genesis",
        version="0.1.0",
        description="Local question-centric knowledge explorer. Ranking scores are navigation heuristics, not confidence.",
        lifespan=lifespan,
    )

    def store():
        return app.state.store

    def graph():
        return GraphEngine(store().export_bundle())

    def discovery():
        try:
            path=os.getenv('ALEPH_DISCOVERY_CONFIG')
            config=RankingConfig.model_validate(json.loads(Path(path).read_text(encoding='utf-8'))) if path else RankingConfig()
            return DiscoveryEngine(store().export_bundle(),config)
        except (ValueError,OSError) as error:
            raise HTTPException(422,f'Discovery configuration or graph limit: {error}') from error

    def discoveries(recommendations):
        return {'recommendations':recommendations,'notice':'Algorithmic navigation candidates, not probabilities of factual correctness. Search is bounded; alternative paths may be truncated.'}

    @app.get('/api/discovery/connect')
    def discovery_connect(start:str,end:str,k:int=Query(3,ge=1,le=10)):
        require(start,{'question','concept','claim'});require(end,{'question','concept','claim'})
        return discoveries(discovery().connect(start,end,k))

    @app.get('/api/discovery/bridge')
    def discovery_bridge(origin:str,limit:int=Query(5,ge=1,le=20)):
        require(origin,{'question','concept','claim'})
        return discoveries(discovery().bridges(origin,limit))

    @app.get('/api/discovery/serendipity')
    def discovery_serendipity(origin:str,limit:int=Query(5,ge=1,le=20),radius:int=Query(1,ge=1,le=3),exclude:str=Query('',max_length=20000)):
        require(origin,{'question','concept','claim'})
        excluded=set(filter(None,exclude.split(',')))
        if len(excluded)>100:raise HTTPException(422,'At most 100 excluded nodes are supported')
        return discoveries(discovery().serendipity(origin,limit,radius,excluded))

    @app.get('/api/discovery/analysis')
    def discovery_analysis(origin:str):
        require(origin,{'question','concept','claim'})
        return discovery().analysis(origin)

    def require(record_id, kinds):
        record = store().get(record_id)
        if not record or record["kind"] not in kinds:
            raise HTTPException(404, f"Record not found: {record_id}")
        return record

    @app.get("/api/health")
    def health():
        return {"status": "ok", "protocol": "aleph/0.1", "local_first": True}

    @app.get("/api/stats")
    def stats():
        return {
            **store().stats(),
            "components": len(graph().components()),
            "article_limit": 100,
            "import_busy": app.state.import_lock.locked(),
        }

    @app.get("/api/search")
    def search(
        q: str = Query(min_length=1, max_length=200),
        limit: int = Query(30, ge=1, le=100),
    ):
        return {"results": store().search(q, limit)}

    @app.get("/api/nodes/{node_id}")
    def node(node_id: str):
        return require(node_id, {"question", "concept", "claim"})

    @app.get("/api/relationships/{relationship_id}")
    def relationship(relationship_id: str):
        return require(relationship_id, {"relationship"})

    @app.get("/api/sources/{source_id}")
    def source(source_id: str):
        return require(source_id, {"source"})

    @app.get("/api/neighbors/{node_id}")
    def neighbors(node_id: str):
        require(node_id, {"question", "concept", "claim"})
        return {"nodes": [store().get(n) for n in graph().neighbors(node_id)]}

    @app.get("/api/graph")
    def neighborhood(
        node: str,
        depth: int = Query(1, ge=0, le=3),
        limit: int = Query(40, ge=1, le=100),
        provenance: Provenance | None = None,
        review_status: Literal["unreviewed", "candidate", "reviewed", "rejected"]
        | None = None,
        discipline: str | None = None,
        relationship_type: RelationType | None = None,
    ):
        require(node, {"question", "concept", "claim"})
        return graph().neighborhood(
            node,
            depth,
            limit,
            provenance=provenance,
            review_status=review_status,
            discipline=discipline,
            relationship_type=relationship_type,
        )

    @app.get("/api/paths")
    def paths(start: str, end: str, directed: bool = True):
        require(start, {"question", "concept", "claim"})
        require(end, {"question", "concept", "claim"})
        return {
            "path": graph().path(start, end, directed),
            "directed": directed,
            "note": "Undirected paths permit navigation against edge direction; they do not reverse semantic meaning.",
        }

    @app.get("/api/traverse/{node_id}")
    def traverse(
        node_id: str,
        method: Literal["bfs", "dfs"] = "bfs",
        depth: int = Query(4, ge=0, le=10),
    ):
        require(node_id, {"question", "concept", "claim"})
        return {"nodes": graph().traverse(node_id, method, depth)}

    @app.get("/api/discover/{node_id}")
    def discover(node_id: str):
        require(node_id, {"question", "concept", "claim"})
        return {
            "candidates": rank_connections(graph(), node_id),
            "cross_disciplinary_paths": graph().cross_paths(node_id),
            "notice": "Experimental navigation scores, not factual certainty.",
        }

    @app.get("/api/centrality")
    def centrality():
        return graph().centrality()

    @app.get("/api/export")
    def export():
        return store().export_bundle()

    @app.post("/api/import/protocol")
    async def import_protocol(bundle: Bundle):
        async with app.state.import_lock:
            # Cap Wikipedia articles even when bypassing the network importer.
            existing = {
                r["id"]
                for r in store().records("source")
                if r["metadata"].get("provider") == "wikipedia"
            }
            incoming = {
                r.id
                for r in bundle.records
                if r.kind == "source" and r.metadata.get("provider") == "wikipedia"
            }
            if len(existing | incoming) > 100:
                raise HTTPException(422, "Dataset article ceiling (100) exceeded")
            try:
                store().import_bundle(
                    bundle,
                    replace_evidence_sources={
                        r.id for r in bundle.records if r.kind == "source"
                    },
                )
            except ValueError as error:
                raise HTTPException(422, str(error)) from error
        return {"imported_records": len(bundle.records)}

    @app.post("/api/import/wikimedia")
    async def import_wikimedia(request: ImportRequest):
        if app.state.import_lock.locked():
            raise HTTPException(
                409, "An import is already running; wait for it to finish"
            )
        async with app.state.import_lock:
            async with WikimediaClient(
                store(),
                offline=request.offline or os.getenv("ALEPH_OFFLINE") == "1",
                pacing_state=app.state.pacing,
                budget=request.request_budget,
            ) as client:
                return await Importer(store(), client).run(
                    request.title, request.max_articles, request.depth
                )

    @app.get("/api/wikimedia/search")
    async def wikimedia_search(
        q: str = Query(min_length=1, max_length=200),
        offset: int = Query(0, ge=0),
        offline: bool = False,
    ):
        async with app.state.import_lock:
            async with WikimediaClient(
                store(),
                offline=offline or os.getenv("ALEPH_OFFLINE") == "1",
                budget=5,
                pacing_state=app.state.pacing,
            ) as client:
                try:
                    return await client.search(q, offset)
                except (
                    UpstreamError,
                    OfflineMiss,
                    BudgetExceeded,
                    ValueError,
                ) as error:
                    raise HTTPException(503, str(error)) from error

    dist = ROOT / "frontend/dist"
    if dist.exists():
        app.mount("/", StaticFiles(directory=dist, html=True), name="explorer")
    return app


app = create_app()
