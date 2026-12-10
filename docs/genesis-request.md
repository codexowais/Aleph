# ALEPH — Genesis v0.1

## Role

Act as a senior software architect, knowledge graph engineer, research engineer and frontend developer.

Build the initial implementation of ALEPH, an open-source research initiative investigating question-centric, curiosity-driven exploration of interconnected human knowledge.

## Project philosophy

**Every question contains a universe.**

ALEPH is not an AI chatbot, Wikipedia clone, conventional educational platform or generic knowledge graph visualization.

Its purpose is to investigate how humans can discover meaningful intellectual connections across disciplines through curiosity.

The underlying knowledge architecture is the primary contribution. The interface is a means of exploring it.

## Non-negotiable constraints

- Zero paid APIs or infrastructure.
- No LLM dependencies.
- No authentication or subscription systems.
- Local-first development.
- Open, portable knowledge representation.
- Preserve source provenance and attribution.
- Never fabricate scientific facts, citations or semantic relationships.
- Distinguish verified relationships from algorithmically inferred candidates.
- Do not claim academic novelty without supporting research.

## Phase 1: Repository foundation

Inspect the existing workspace before making changes. If an earlier CURIOSITY implementation exists, evaluate and reuse its useful components.

Establish a modular monorepo:

```text
aleph/
├── README.md
├── MANIFESTO.md
├── AGENTS.md
├── LICENSE
├── research/
│   ├── hypothesis.md
│   ├── literature-review.md
│   ├── methodology.md
│   └── experiment-001.md
├── protocol/
│   ├── schemas/
│   └── specification.md
├── backend/
│   ├── ingestion/
│   ├── graph/
│   ├── discovery/
│   ├── storage/
│   └── api/
├── knowledge/
│   ├── seeds/
│   └── curated/
├── frontend/
├── tests/
└── scripts/
```

Use MIT licensing for original software, while documenting separate licensing requirements for Wikimedia-derived content.

## Phase 2: Technology stack

Use:

- Python 3.11 or 3.12
- FastAPI
- SQLite with FTS5
- NetworkX
- Pydantic
- HTTPX
- React and TypeScript
- Vite
- D3.js or a suitable open-source graph visualization library
- Pytest
- uv for Python dependency management

Avoid unnecessary dependencies and premature distributed infrastructure.

Target a Windows laptop with 16 GB RAM. GPU acceleration must not be required.

## Phase 3: Wikimedia ingestion engine

Integrate the official MediaWiki Action API and Wikidata API.

Implement:

- Article search.
- Article metadata and introductory extracts.
- Outgoing article hyperlinks.
- Wikidata entity identifiers.
- Structured Wikidata relationships.
- Article revision identifiers.
- Canonical URLs.
- Redirect resolution.
- Pagination.
- Local caching.
- Request deduplication.
- Configurable rate limiting.
- Exponential backoff.
- Retry handling.
- Respect for Retry-After headers.
- Descriptive application User-Agent with configurable contact information.

Verify current Wikimedia API documentation and usage policies before implementation.

Do not perform unrestricted crawling.

For the first experiment, cap ingestion at 100 unique articles, with configurable traversal depth and request budgets.

Store attribution, retrieval timestamps, source URLs, revision identifiers and licensing metadata.

The application must remain functional using cached data when offline.

## Phase 4: ALEPH Protocol

Develop a versioned, machine-readable knowledge representation specification.

Support five fundamental record types:

1. Question
2. Concept
3. Claim
4. Relationship
5. Source

Questions must contain:

- Unique identifier
- Question text
- Relevant disciplines
- Associated concepts
- Epistemic status
- Source references
- Creation and revision metadata

Relationships must contain:

- Source node
- Target node
- Relationship type
- Human-readable justification
- Supporting evidence references
- Provenance
- Review status

Initial relationship vocabulary:

- REQUIRES
- LEADS_TO
- CHALLENGES
- EXPLAINS
- ANALOGOUS_TO
- GENERALIZES
- SPECIALIZES
- REFERENCES
- RELATED_TO

Formally define the direction and meaning of each relationship.

Distinguish raw Wikipedia hyperlinks, structured Wikidata statements, algorithmic relationship candidates and manually reviewed intellectual relationships.

A hyperlink must never automatically be treated as a verified semantic relationship.

Use JSON Schema and Pydantic validation.

## Phase 5: Knowledge graph engine

Implement a directed, labeled multigraph.

Support:

- Graph construction.
- Neighbor discovery.
- Breadth-first traversal.
- Depth-first traversal.
- Shortest paths.
- Connected components.
- Cross-disciplinary path discovery.
- Graph filtering.
- Node centrality.
- Graph export and import.
- Relationship validation.

Develop an experimental, deterministic connection-ranking algorithm using interpretable signals such as:

- Shared concepts.
- Wikidata relationships.
- Graph distance.
- Shared article links.
- Relationship type.
- Evidence availability.
- Disciplinary diversity.

Document the ranking formula and its limitations.

Do not confuse a ranking score with factual certainty.

## Phase 6: Seed intellectual universe

Create a manually curated dataset around the following questions:

- Why does anything exist at all?
- What is consciousness?
- Can consciousness exist outside biology?
- What is reality?
- What is matter?
- What is time?
- What is infinity?
- What constitutes the self?
- What is the soul?
- What is computation?
- Can machines experience?
- Why do humans experience desire?
- Do humans possess free will?
- What can we truly know?
- Is mathematics invented or discovered?

Expand these into approximately 25 curated questions.

Include concepts from:

- Physics
- Mathematics
- Philosophy
- Computer science
- Neuroscience
- Biology
- Theology
- Psychology

Represent religious beliefs, philosophical arguments, empirical findings and open hypotheses distinctly.

Do not invent source citations. Mark unsupported editorial connections as unreviewed.

## Phase 7: Backend API

Implement documented REST endpoints for:

- Searching concepts and questions.
- Retrieving nodes.
- Retrieving relationships.
- Exploring neighboring nodes.
- Finding paths between questions.
- Retrieving local graph neighborhoods.
- Importing Wikimedia articles.
- Inspecting source provenance.
- Viewing ingestion and graph statistics.
- Checking application health.

Validate inputs and provide useful error messages.

## Phase 8: ALEPH Explorer

Build a functional, visually distinctive interactive graph explorer.

The experience should feel like exploring an intellectual universe, not operating an analytics dashboard.

### Visual identity

Name: ALEPH

Symbol: ℵ

Tagline: Every question contains a universe.

Colors:

- Void: #101010
- Paper: #F2EFE8
- Graphite: #808080
- Infinity: #2845D6

Use a restrained editorial and mathematical design language inspired by scientific journals, astronomical atlases and libraries.

Avoid generic AI gradients, excessive glassmorphism, decorative dashboards, stock imagery and unnecessary animations.

### Core experience

The initial screen should contain a single question:

"Why does anything exist at all?"

Allow users to:

- Search for a question or concept.
- Explore connected nodes.
- Expand a node to reveal its intellectual neighborhood.
- Pan and zoom.
- Select a relationship and understand why it exists.
- Read relevant source material.
- Distinguish curated relationships from raw article links.
- Follow a non-linear exploration trail.
- Return to previous questions.
- Discover connections across disciplines.

Use progressive graph expansion rather than displaying hundreds of nodes simultaneously.

The graph is the primary interface.

Do not introduce quizzes, gamification, social features, AI chat or conventional learning dashboards.

## Phase 9: Research foundation

Create research documentation covering:

Research question:

Can question-centric knowledge representation with explicitly justified relationships facilitate meaningful interdisciplinary exploration more effectively than conventional article-centric navigation?

Hypothesis:

Explicit intellectual relationships may improve interdisciplinary discovery and perceived connection meaningfulness.

Document:

- Related research areas.
- Potential confounding variables.
- Proposed comparative experiment.
- Evaluation metrics.
- Limitations.
- Open research questions.

Relevant metrics include:

- Number of distinct disciplines explored.
- Meaningful cross-disciplinary discoveries.
- User-rated relationship usefulness.
- Understanding and recall.
- Exploration depth.

Do not fabricate experimental results or claim that the hypothesis has been validated.

## Phase 10: Testing and acceptance criteria

Genesis v0.1 is complete only when:

- The backend and frontend run locally.
- Wikimedia ingestion works with a bounded live test.
- Cached data can be explored offline.
- At least 25 curated questions are available.
- Up to 100 Wikipedia articles can be ingested.
- Every relationship has a defined type and provenance.
- Users can navigate an interactive graph.
- Relationship justifications and sources are visible.
- Graph traversal works correctly.
- Automated tests cover core functionality.
- The README contains Windows setup instructions.
- Research documentation clearly identifies unvalidated hypotheses.
- No paid service is required.

## Execution instructions

First inspect the workspace and write an implementation plan.

Then execute the implementation in manageable phases. Run tests after each phase and maintain a development progress document.

Use mocked Wikimedia responses for automated tests and a small bounded live integration test.

Do not stop at scaffolding. Deliver a functional vertical slice from Wikimedia ingestion through graph storage to interactive exploration.

Do not deploy publicly, create paid resources or push to a remote repository without approval.

At completion, provide:

- Implemented functionality.
- Repository structure.
- Architecture explanation.
- Setup commands.
- Test results.
- Screenshots if possible.
- Known limitations.
- Recommended next research and engineering tasks.

Build ALEPH Genesis.
