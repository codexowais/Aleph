# Experiment 001 — Genesis feasibility

**Status:** software feasibility demonstrated in bounded checks; human-study hypothesis untested.

## Technical experiment

Pipeline: official Wikimedia Action API → cached response → attributed Source and Concept → SQLite → NetworkX neighborhood → FastAPI → browser graph and source panel.

The executable `python -m scripts.live_smoke` requests one article, **Computation**, depth 0, at most 8 HTTP attempts, against the official English Wikipedia and Wikidata endpoints. An initial run exposed unintended revision-history pagination, exhausted its bound and imported no article. The fix restricts continuation to outgoing links; a regression test preserves this behavior.

The corrected fresh run on 2026-12-09 imported one article in **2 HTTP requests**, without errors. Offline replay imported from the same cached responses in **0 HTTP requests / 2 cache hits**. Machine-readable reports: `docs/evidence/live-smoke.json` and `docs/evidence/offline-smoke.json`. These reports demonstrate this bounded case, not every article, language or upstream failure mode.

Mocked tests exercise a full 100-article job and enforce the dataset ceiling across later jobs. The live check intentionally does not crawl 100 articles. Browser tests exercise navigation, relationship explanation, source attribution, cache-only import and narrow-screen layout. See `DEVELOPMENT.md` for final counts and limitations.

## Proposed participant pilot

Follow `methodology.md`. Before recruitment, finish the baseline comparator, consent process, opt-in event logging, scoring rubric and independent source/edge review. Pilot for feasibility and rubric agreement; do not present convenience-pilot results as validation of effectiveness.

## No fabricated results

No user-rated usefulness, recall gains, discovery improvements, effect sizes or statistical significance have been measured. No claim of academic novelty has been established.
