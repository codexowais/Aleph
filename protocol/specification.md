# ALEPH Protocol 0.1

Status: experimental. Namespace/version identifier: `aleph/0.1`. The portable interchange is UTF-8 JSON, independent of SQLite, NetworkX and the UI. Generated Draft 2020-12 schemas live in `schemas/`; authoritative application models live in `backend/models.py`.

## Envelope and identity

An export is `{ "protocol": "aleph/0.1", "records": [...] }`. Records are discriminated by `kind` and use globally unique, opaque string IDs. Genesis conventions are `q:`, `c:`, `claim:`, `r:`, `src:`, and `wp:<pageid>`. Consumers must not infer record type from these prefixes. Each record carries `version`, `created_at`, `updated_at`, and a positive integer `revision`.

`question` has `text`, `disciplines`, `concepts`, `epistemic_status`, and `sources`. `concept` has `title`, optional `summary`, `wikidata_id` and `article_title` plus the shared node fields. `claim` has `text` and an explicit epistemic category. The categories are `open_question`, `empirical`, `philosophical_argument`, `religious_belief`, `hypothesis`, and `definition`. These classify the assertion's role; they do not certify it as true.

`source` has title, HTTP(S) URL, license, attribution, retrieval time, optional revision ID/URL and contributor-history URL, optional extract, and provider-specific metadata. Raw Wikidata JSON is kept in metadata, including qualifiers, reference objects, snak types and rank. A Source points to material; its existence alone does not establish that it supports an assertion.

`relationship` has source/target node IDs, type, a nonempty human-readable justification, evidence Source IDs, provenance, review status and optional reviewer/date metadata. Endpoints must be Questions, Concepts or Claims, never Sources or Relationships. Multiple distinct relationships between the same pair are permitted.

## Direction and vocabulary

Every relationship is stored as **A → B**. Inverse navigation never changes its meaning.

| Type | Meaning of A → B |
| --- | --- |
| REQUIRES | Understanding or investigating A requires the prerequisite B, in the stated context. It does not assert logical necessity unless the justification explicitly argues it. |
| LEADS_TO | Investigating A motivates the next question or concept B. This is an exploratory progression, not physical causation. |
| CHALLENGES | A supplies an objection, counterexample or tension for B. |
| EXPLAINS | A offers an explanation of B, within the justification's scope and epistemic category. |
| ANALOGOUS_TO | A is compared with B along explicitly named dimensions. No identity or causal equivalence is implied. Conceptually symmetric; one directed record does not create an inverse record. |
| GENERALIZES | A is the broader formulation or class of which B is a case. |
| SPECIALIZES | A is a narrower case or formulation of B. |
| REFERENCES | A points to B in the recorded source or reading context. No stronger semantic claim follows. |
| RELATED_TO | A has an explicitly described contextual connection to B, with no stronger relation asserted. Conceptually symmetric, stored directionally. |

## Provenance and review

| Provenance | Intended use |
| --- | --- |
| editorial | A manually proposed reading route; initially unreviewed. |
| curated | A relationship submitted to a deliberate human review process. Only `reviewed` with supporting evidence, reviewer and review date represents completed review. |
| wikipedia_link | Raw hyperlink; type must be REFERENCES. |
| wikidata_statement | Raw structured statement projection; type must be REFERENCES. The property and entire statement remain in metadata. |
| algorithmic | A deterministic proposal; review status must be candidate. |

Review statuses: `unreviewed`, `candidate`, `reviewed`, `rejected`. A reviewed record requires curated provenance, at least one resolvable Source, a reviewer and review date. Review is not certainty. Rejected edges remain inspectable/exportable, but do not participate in ordinary traversal, paths, centrality or ranking. Explicit `review_status=rejected` neighborhood filtering allows inspection.

Genesis seed relationships are manually authored but **all remain unreviewed**. Bibliography attached to a question is background reading, not implicit evidence for all of its edges. Algorithmic ranking is returned separately; scoring does not automatically create stored relationships.

## Validation and exchange

1. Validate the envelope and record shapes with JSON Schema or Pydantic. Conditional relationship rules appear in both.
2. Resolve IDs across the proposed final dataset. Source/evidence references must resolve to Sources; concept references to Concepts; edge endpoints to nodes.
3. Reject duplicate IDs within an incoming bundle and dangling/wrong-kind references. Upserts merge with the existing dataset atomically; no partial import is retained on failure.
4. Raw-source projections are regenerated from persisted source metadata. Old raw edges are removed in the source-replacement transaction; the full projected set is reconciled transactionally after the bounded job.

Schemas cannot enforce dataset referential integrity or the factual sufficiency of evidence; the store handles the former and human review handles the latter. Arbitrary external IDs need not conform to Genesis naming. The API accepts no unknown record fields.

## Snapshot limitations

The cache keeps first successful responses without automatic expiry. Replaying a cached response preserves its original retrieval timestamp. Wikipedia extracts and current revision metadata are obtained in the same API query, but pagination is not a revision-locked article snapshot: an edit during ingestion can change outgoing links between pages. Do not claim forensic snapshot fidelity. Full revision-pinned extraction and version history are future work. The source store retains the current imported record for each article/entity; archive exported bundles before an intentional refresh.
