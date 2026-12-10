# Genesis development progress

2026-12-09: Inspected workspace: only `.git` exists; no CURIOSITY implementation to reuse. Read user specification and checked official Wikimedia Action API etiquette, maxlag, query, TextExtracts, rate-limit and Wikidata access documentation.

Implementation follows `docs/superpowers/plans/2026-12-09-genesis.md`.

Phase 1: protocol/storage tests first failed because the modules did not exist; after implementation, 5 passed. Validation prohibits reviewed relationships without review metadata/evidence and prohibits semantic types on raw source edges. SQLite imports validate the entire proposed graph and roll back on dangling references. Tests require the unrestricted local runner because the Windows sandbox blocks Python temporary-directory writes.

Ruling: Execute directly in this empty user-designated workspace. User explicitly requested planning followed by execution; no additional design approval checkpoint. Use workspace-local tool caches because the default uv cache is not writable.

## Completed phases

| Phase | Delivered | Verification during phase |
| --- | --- | --- |
| 1. Protocol/storage | Five strict record types, schema generation, SQLite/FTS5, transactional imports, source/reference integrity | 5 tests passed |
| 2. Graph/discovery | Directed labeled multigraph; neighbors, BFS/DFS, shortest paths, components, filtering, centrality, cross-discipline routes and explained ranking | 8 tests passed |
| 3. Wikimedia | Bounded Action API client, search, link continuation, metadata, redirects, structured statements, pacing, deduplication, retry/backoff and persistent cache | 12 tests passed initially; further live-discovered and review regressions added |
| 4. Seed/API | 25 questions, 19 concepts, 4 claims, 7 bibliographic sources; documented REST API and graph exchange | 14 tests passed initially |
| 5. Explorer | Progressive graph, pan/zoom, search, selectable relationship notes, source provenance, trail, suggestions and bounded cache-aware import | TypeScript/Vite production build passed; 4 browser checks passed |
| 6. Research/handoff | Manifesto, preliminary cited literature map, unvalidated hypothesis, comparative methodology, experiment notes, Windows setup and separate content licenses | Final checks recorded below |

## Findings and corrections

- First live test exhausted its eight-request budget because explicit revision pagination crawled historical revisions. Restricted continuation to outgoing links and retained the initial revision snapshot; regression test failed before the fix and passed after.
- Corrected fresh live test imported Computation in 2 HTTP requests with no errors; offline replay used 0 HTTP requests and 2 cache hits. Evidence is in `docs/evidence/`.
- Independent code review found rejected edges in traversal/ranking, zero-depth DFS behavior, import-order-dependent Wikidata edges, stale raw-source projections, unresolved redirect aliases and stale asynchronous UI results. Added regression tests and corrected each.
- Follow-up review found duplicate aliases, resurrection of rejected raw edges and protocol-import source replacement inconsistency. Raw aliases now coalesce with original linked titles retained, reconciliation preserves recorded rejections, and source replacement removes old projections transactionally while retaining explicitly supplied replacements.
- Cached replay now retains source retrieval/creation timestamps and record revisions when content is unchanged. Record timestamps require UTC offsets. Schema conditions enforce the same relationship review rules as the Pydantic models.
- Shared API pacing prevents independent import/search jobs from resetting the request interval. Automated tests use mocked HTTP responses, including a complete 100-article job and subsequent ceiling enforcement.
- Browser tests use an isolated temporary database and mocked Wikimedia responses on port 8001. They do not depend on the live smoke-test data or alter the user's collection. The tracked screenshots were taken against the actual local collection before switching browser automation to isolated fixtures.

## Final verification

- Backend: **24 passed**, 1 third-party deprecation warning, in 8.53 seconds on Python 3.12.13.
- Browser: **4 passed** in 10.3 seconds using Microsoft Edge. Checks cover navigation/justification/source/trail, offline cached import, narrow-screen keyboard access, and stale discovery response prevention.
- Production: **TypeScript/Vite build passed**; main JS 308.87 kB (98.60 kB gzip), CSS 10.48 kB. No CDN fonts, remote assets or runtime service dependencies.
- Known tool warning: the resolved Starlette TestClient emits an HTTPX deprecation advisory. Tests pass; the application itself uses the requested HTTPX library. Playwright also emits an environment color-setting warning.

## Remaining limitations

See README and protocol specification. No independent semantic review or human research results. No revision-pinned historical snapshot guarantee, cache refresh policy, durable background jobs, multi-worker crawler coordination or saved session trails. English Wikimedia only; raw statement projection covers known entity targets. The local software has not been deployed or pushed remotely.
