# Discovery Engine plan — 2026-12-10

Audit: Genesis implementation exists; no separate Semantics or Knowledge Atlas modules, migrations, benchmarks or completion evidence were found. Existing semantics consist of typed relationships, provenance and review rules; atlas consists of the progressive explorer. Preserve all data and tests.

1. Capture existing Genesis in a local baseline commit.
2. Add deterministic bounded graph discovery and configurable normalized path ranking, with supporting edge/source records and explicit reverse-navigation flags.
3. Add Explore, Connect, Bridge and Serendipity UI using the existing graph. Missing local searches offer bounded explicit acquisition; offline misses remain explicit.
4. Create a separate annotated evaluation fixture, baseline comparisons, timing measurements and a reproducible faculty demonstration. Report limitations without superiority claims.
5. Run full backend/browser tests and frontend build, review integration, update docs, and make local commits only.

API contract: GET /api/discovery/connect?start=ID&end=ID&k=3; GET /api/discovery/bridge?origin=ID; GET /api/discovery/serendipity?origin=ID. Each returns {recommendations:[{target,score,signals,explanation,path:[node IDs],nodes:[node records],relationships:[edge records with optional traversed_reverse],sources:[source records]}],notice}. GET /api/discovery/analysis?origin=ID exposes algorithm metrics. Existing Explore stays intact. Recommendations are candidates, not facts; rejected edges excluded.

Implementation partitions: engine/API/tests; frontend/browser tests; benchmark/docs. No changes to existing knowledge data or source licenses. API weights configurable through validated input or a documented configuration file.
