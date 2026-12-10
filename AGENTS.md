# Working on ALEPH

Read `MANIFESTO.md`, `protocol/specification.md` and `DEVELOPMENT.md` before changing the architecture.

- Keep the app local-first and free of paid dependencies, LLMs, authentication and subscriptions.
- Never promote hyperlinks or raw Wikidata statements into reviewed semantic claims automatically.
- Preserve attribution, retrieval times, revisions, original statement metadata and content licenses. Cache replay must retain original retrieval time.
- Unsupported editorial relationships stay unreviewed; algorithmic candidates stay candidates. Reviewed relationships require evidence and recorded human review.
- Do not claim academic novelty, experimental results or validated learning benefits without evidence.
- All ingestion must respect the dataset ceiling of 100 unique articles, depth bounds, request budgets, pacing and Retry-After. Use mock HTTP responses in automated tests. Live tests must be explicitly bounded.
- Preserve the five-record protocol and JSON Schema/Pydantic agreement. Validate imports before changing the store.
- Run `.venv\Scripts\python -m pytest` and `npm --prefix frontend run build` after relevant changes. Browser tests start an isolated local server with mocked Wikimedia responses; see README.
- Update development progress and known limitations. Do not deploy, push or create paid resources without explicit authorization.
