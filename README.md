# ℵ ALEPH

### Every question contains a universe.

ALEPH Genesis v0.1 is a local research prototype for following questions across disciplines. It stores explicit relationship justifications and source provenance, then exposes them through a progressively expanding graph. It uses no LLM, account, paid API, GPU or hosted infrastructure.

**Research status:** the software pipeline is implemented and tested. The hypothesis that this representation improves interdisciplinary exploration is **unvalidated**. No academic novelty or learning benefit is claimed.

![ALEPH question graph and connection note](docs/evidence/02-connection.png)

## Run on Windows

Requirements: Python **3.11 or 3.12**, [uv](https://docs.astral.sh/uv/), Node.js **22 or newer**, and npm. Python 3.12 is selected in `.python-version`; uv can obtain it if necessary. Initial dependency installation requires internet. All subsequent exploration can remain local.

In PowerShell at the repository root:

```powershell
$env:UV_CACHE_DIR = "$PWD\.uv-cache"
uv sync --locked
npm --prefix frontend ci --cache "$PWD\.npm-cache"
npm --prefix frontend run build
.\.venv\Scripts\python -m uvicorn backend.api.app:app --host 127.0.0.1 --port 8000
```

Open **http://127.0.0.1:8000**. REST documentation: **http://127.0.0.1:8000/docs**. The first launch loads 25 editorial questions, 19 concepts, four epistemically categorized claims and seven bibliographic sources into `data/aleph.db`. Alternatively, after setup, run `powershell -ExecutionPolicy Bypass -File scripts/start.ps1`.

Keep the service on loopback and use one worker. Genesis deliberately has no authentication and is not intended for public or LAN deployment. Stop it with Ctrl+C. The SQLite file is the persistent local collection; copy it while the server is stopped to back it up.

For frontend development, run the backend command above in one terminal and `npm --prefix frontend run dev` in another. Open the Vite URL (normally http://127.0.0.1:5173); its `/api` proxy targets port 8000. A production build is served directly by FastAPI.

## Explore

1. Begin with **“Why does anything exist at all?”**
2. Choose **Begin exploring**, then select a question or concept. Expand its neighborhood to continue. Drag empty space to pan; scroll or use the controls to zoom.
3. Select an edge or a **Connected thread** to read its justification, provenance and review status. Solid editorial edges and dashed raw-source links have distinct layers.
4. Open **Source notes** for attribution, revision, cached extract and original source link. External source pages require internet; already imported extracts do not.
5. Search local questions/concepts, return through **Your thread**, or inspect experimental distant-connection suggestions and their component scores. `/` focuses search.

Tab/Enter operates graph nodes; the reading panel offers ordinary buttons for relationship inspection. The displayed view is bounded and recenters once it would exceed 55 nodes. The trail lasts for the current page session; it is not persisted across reloads.

## Import a reading

Set a real contact email or project contact URL before regular Wikimedia use:

```powershell
$env:ALEPH_CONTACT = 'mailto:YOUR_REAL_EMAIL'
$env:ALEPH_REQUEST_INTERVAL = '1'
```

Restart the server after changing its environment. **Add a reading** imports a named English Wikipedia article with a one-article, depth-zero, 12-attempt bound. It stores the introduction, metadata, outgoing link titles, canonical URL, redirect aliases, current revision ID and Wikidata entity statements when available. Raw links always remain REFERENCES, never automatically reviewed semantic edges.

A larger explicit job can use the API:

```powershell
$body = @{ title = 'Computation'; max_articles = 10; depth = 1; request_budget = 40 } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/import/wikimedia -ContentType 'application/json' -Body $body
```

There is a **dataset-wide ceiling of 100 imported articles**, depth 0–3, a bounded queue and at most 300 HTTP attempts per API job. Retries consume budget. Jobs return a partial-completion/error report when limits or upstream problems intervene. No unrestricted crawl is available. The [ingestion contract](backend/ingestion/README.md) explains caching, deduplication, continuation, pacing and retry rules.

## Offline use

Seeded questions, graph algorithms, local search, source metadata and imported extracts work without internet. To prohibit upstream calls, launch with `$env:ALEPH_OFFLINE = '1'`. The import dialog also has a cache-only option. Missing cached responses produce an explicit error rather than fabricated content. Dependency installation and opening external source pages still require internet.

## Architecture

```text
Official Wikimedia APIs → bounded HTTPX client → SQLite response cache
                                  ↓
                     attributed protocol records
                                  ↓
JSON Schema + Pydantic → SQLite records + FTS5 ↔ portable JSON bundles
                                  ↓
                     NetworkX MultiDiGraph
                                  ↓
                FastAPI → React / TypeScript / D3
```

SQLite is the source of truth; NetworkX constructs a bounded local graph view for queries. Questions, Concepts, Claims, Relationships and Sources remain separate. Import validates references and commits atomically. Raw-source edges are regenerated from stored evidence, including known redirect aliases. Rejected edges are retained for inspection/export but excluded from ordinary graph algorithms.

Discovery uses a [documented deterministic formula](backend/discovery/README.md) combining shared concepts, structured statements, graph distance, shared links, type, evidence presence and disciplinary diversity. Scores are **navigation heuristics, not factual confidence**. The seed universe is manually authored, but its connections have not undergone independent review.

## Repository

```text
backend/
  api/           FastAPI REST endpoints and production static serving
  ingestion/     Wikimedia client, budgets, cache and graph projection
  graph/         Directed labeled multigraph algorithms
  discovery/     Deterministic ranking and limitations
  storage/       SQLite/FTS5, atomic imports, cache
  models.py      Pydantic protocol records
frontend/        React + TypeScript + Vite + D3; Playwright tests
protocol/       Specification and six generated JSON schemas
knowledge/
  seeds/         Seed inventory notes
  curated/       Portable 25-question editorial universe
research/       Hypothesis, related work, methodology, experiment 001
tests/          Mocked backend regression tests
scripts/        Seed/schema generation, live smoke test, local launch, E2E server
docs/           Original brief, implementation plan, evidence/screenshots
DEVELOPMENT.md  Progress, verification results and rulings
MANIFESTO.md    Project philosophy
AGENTS.md       Contributor constraints
LICENSE        MIT for original software
CONTENT-LICENSES.md  Separate source-content licensing
```

## API highlights

| Endpoint | Purpose |
| --- | --- |
| `GET /api/search?q=...` | FTS5 search over questions, concepts and claims |
| `GET /api/nodes/{id}` | One node |
| `GET /api/relationships/{id}` | Relationship justification and evidence |
| `GET /api/neighbors/{id}` | Incoming and outgoing neighbors |
| `GET /api/graph?node=...` | Bounded neighborhood with type/provenance/review/discipline filters |
| `GET /api/paths?start=...&end=...` | Directed shortest path; optional undirected navigation |
| `GET /api/traverse/{id}?method=bfs` | BFS or DFS with depth bound |
| `GET /api/discover/{id}` | Explained ranking and cross-disciplinary paths |
| `GET /api/centrality` | Degree centrality on active graph |
| `GET /api/sources/{id}` | Attribution, licensing, revision and raw source data |
| `GET /api/wikimedia/search?q=...` | Bounded upstream search, continuation via offset |
| `POST /api/import/wikimedia` | Explicit bounded import |
| `GET /api/export`, `POST /api/import/protocol` | Validated portable graph exchange |
| `GET /api/stats`, `GET /api/health` | Graph/cache/import counts and health |

IDs contain colons; URL-encode them when constructing URLs. Error responses use FastAPI's `detail` field. Request shapes and parameter limits are in `/docs` and `/openapi.json`.

## Verification

```powershell
.\.venv\Scripts\python -m pytest
npm --prefix frontend run build
npm --prefix frontend test
```

Browser tests require installed Microsoft Edge. They launch their own isolated server on **8001**, populate a temporary SQLite database with **mocked Wikimedia responses**, and make no live upstream calls. Port 8001 must be free; the production build must exist. Browser screenshots are written under `frontend/test-results/`. The tracked screenshots in `docs/evidence/` were captured against the real local collection, including a live-imported, subsequently cached article.

Optional bounded integration check (real Wikimedia requests):

```powershell
.\.venv\Scripts\python -m scripts.live_smoke
.\.venv\Scripts\python -m scripts.live_smoke --offline
```

The first fresh successful live check imported **Computation** using **2 HTTP requests**; offline replay used **0 HTTP requests / 2 cache hits**. A mocked test exercises the full **100-article ceiling**. See [development evidence](DEVELOPMENT.md) for final suite counts and [experiment 001](research/experiment-001.md) for the limits of these observations.

## Limitations and next work

- Research hypothesis untested; no human study, baseline comparator, opt-in study logging or independent seed review yet.
- English Wikipedia only. Targets outside the local universe remain in source metadata rather than expanding the graph automatically. Wikidata property IDs and raw metadata are preserved; not every datatype has a graph projection.
- Cache is persistent and has no automatic refresh policy. Introductions/current revision metadata and paginated links are not guaranteed to be one immutable revision snapshot. Source records retain the current import, not a full historical archive.
- One local process/worker is supported. Imports are foreground requests; there is no durable job queue, cancellation UI or multi-process crawler coordination.
- Sparse editorial data and hand-selected weights bias ranking. No source-quality inference or semantic entailment is attempted.
- Small graph performance is tested; large-corpus scalability and comprehensive assistive-technology testing remain future work. Edge interactions also have reading-panel alternatives.

Prioritize independent relationship review and a fair article-centric comparator, then improve revision-pinned snapshots/cache refresh, schema evolution and accessible graph navigation. Design and preregister a study before collecting learning-outcome claims.

Original software: [MIT](LICENSE). Imported material: [separate content licenses and attribution requirements](CONTENT-LICENSES.md).
#   A l e p h  
 