# Experimental connection ranking v0.1

For origin A and candidate B:

`score = .25 C + .15 W + .20 D + .10 L + .10 T + .10 E + .10 V`

- C: Jaccard similarity of associated concept-ID sets.
- W: 1 if a direct raw Wikidata-statement edge connects A/B in either direction, otherwise 0.
- D: reciprocal shortest undirected graph distance, or 0 if disconnected.
- L: Jaccard similarity of outgoing raw Wikipedia-link target sets.
- T: 1 if a direct relation has a more specific type than RELATED_TO/REFERENCES.
- E: 1 if any direct relation includes evidence references; this does not assess evidence quality.
- V: 1 if B has at least one discipline absent from A.

Each signal is in [0,1]; weights sum to 1. Scores round to six decimal places and ties sort by target ID. Rejected edges are excluded. Empty Jaccard unions yield 0. The maximum returned list is bounded. Candidate results include each signal for inspection and never become reviewed relationships automatically.

These are hand-selected heuristic weights, **not learned, validated or probabilities**. A disconnected item may score .1 solely for disciplinary diversity; inspect its zero proximity rather than interpreting it as a discovered fact. More populated nodes benefit from richer metadata. Uneven discipline tagging, sparse evidence and Wikipedia editorial patterns can dominate rankings. No causal inference, semantic entailment, embedding or LLM is used. Evaluate rankings against independently coded usefulness before tuning them on participant outcomes.
