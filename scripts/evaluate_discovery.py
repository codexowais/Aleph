"""Offline reproducible editorial benchmark; never reports human-study outcomes."""
import hashlib
import json
import math
import platform
import random
import statistics
import time
from pathlib import Path

import networkx as nx
from backend.models import Bundle
from backend.discovery.engine import DiscoveryEngine

ROOT = Path(__file__).resolve().parents[1]


def ndcg(ordered, k=3):
    gain = lambda rows: sum((2 ** row['grade'] - 1) / math.log2(i + 2) for i, row in enumerate(rows[:k]))
    ideal = gain(sorted(ordered, key=lambda row: -row['grade']))
    return gain(ordered) / ideal if ideal else 0


def main():
    annotations = json.loads((ROOT / 'research/discovery-benchmark.json').read_text(encoding='utf-8'))
    raw = (ROOT / annotations['corpus']).read_bytes()
    bundle = Bundle.model_validate_json(raw)
    start = time.perf_counter()
    engine = DiscoveryEngine(bundle)
    construction_ms = (time.perf_counter() - start) * 1000
    graph = engine.graph
    methods = ['experimental', 'unweighted_shortest', 'common_neighbors', 'random_seed_17', 'hyperlink_traversal']
    rows = []
    for index, pair in enumerate(annotations['pairs']):
        candidates = pair['candidates']
        for candidate in candidates:
            path = candidate['path']
            assert path[0] == pair['start'] and path[-1] == pair['end']
            assert all(graph.has_edge(a, b) for a, b in zip(path, path[1:])), path
        for method in methods:
            started = time.perf_counter()
            if method == 'experimental':
                scored = [(engine.explain_path(c['path'])['score'], c) for c in candidates]
                ordered = [c for _, c in sorted(scored, key=lambda item: (-item[0], item[1]['path']))]
            elif method == 'unweighted_shortest':
                ordered = sorted(candidates, key=lambda c: (len(c['path']), c['path']))
            elif method == 'common_neighbors':
                # Endpoint common-neighbor score is identical for every route for one pair.
                # Ties are intentionally lexicographic; no hidden shortest-path tie breaker.
                shared = len(set(graph.neighbors(pair['start'])) & set(graph.neighbors(pair['end'])))
                ordered = sorted(candidates, key=lambda c: (-shared, c['path']))
            elif method == 'random_seed_17':
                ordered = list(candidates)
                random.Random(17 + index).shuffle(ordered)
            else:
                raw_graph = nx.DiGraph()
                for record in bundle.records:
                    if record.kind == 'relationship' and record.provenance == 'wikipedia_link' and record.review_status != 'rejected':
                        raw_graph.add_edge(record.source, record.target)
                ordered = sorted([c for c in candidates if all(raw_graph.has_edge(a,b) for a,b in zip(c['path'],c['path'][1:]))],key=lambda c:(len(c['path']),c['path']))
            elapsed = (time.perf_counter() - started) * 1000
            ideal = sorted(candidates,key=lambda c:-c['grade'])
            dcg = sum((2**c['grade']-1)/math.log2(i+2) for i,c in enumerate(ordered[:3]))
            idcg = sum((2**c['grade']-1)/math.log2(i+2) for i,c in enumerate(ideal[:3]))
            rows.append({'start':pair['start'],'end':pair['end'],'method':method,'ndcg_at_3':round(dcg/idcg,6),'top_grade':ordered[0]['grade'] if ordered else None,'covered':bool(ordered),'ranking_ms':round(elapsed,4),'paths':[c['path'] for c in ordered[:3]]})
    summary = {method:{'mean_ndcg_at_3':round(statistics.mean(r['ndcg_at_3'] for r in rows if r['method']==method),6),'pair_coverage':sum(r['covered'] for r in rows if r['method']==method),'mean_top_grade':round(statistics.mean(r['top_grade'] or 0 for r in rows if r['method']==method),6)} for method in methods}
    timings = {}
    for name, call in {'connect':lambda:engine.connect('c:time','c:self',k=3),'serendipity':lambda:engine.serendipity('c:computation',limit=5),'bridges':lambda:engine.bridges('c:computation',limit=5),'analysis':lambda:engine.analysis('c:computation')}.items():
        samples=[]
        for _ in range(10):
            started=time.perf_counter();call();samples.append((time.perf_counter()-started)*1000)
        timings[name]={'median_ms':round(statistics.median(samples),3),'max_ms':round(max(samples),3),'runs':10}
    output={'benchmark_version':annotations['version'],'corpus_sha256':hashlib.sha256(raw).hexdigest(),'python':platform.python_version(),'platform':platform.platform(),'nodes':graph.number_of_nodes(),'edges':graph.number_of_edges(),'engine_construction_ms':round(construction_ms,3),'summary':summary,'timings':timings,'pair_results':rows,'limitations':['Agent-authored editorial judgments; no independent human raters.','Small candidate-pool reranking experiment, not a retrieval or user-learning evaluation.','Common-neighbor endpoint score cannot discriminate paths for the same endpoints; ties are lexicographic.','Seed corpus has no Wikipedia hyperlink edges: hyperlink baseline has zero coverage and is not a fair effectiveness comparison.','Corpus reused from Genesis; labels separated from development examples but corpus is not held out.','Single-machine warmed-process timings on a small graph; no scalability claim.']}
    path=ROOT/'research/discovery-results.json';path.write_text(json.dumps(output,indent=2),encoding='utf-8')
    lines=['# Discovery evaluation — measured results','','Status: small offline editorial feasibility experiment, not human validation.','',f'Corpus: {output["nodes"]} nodes, {output["edges"]} undirected projected edges; SHA256 `{output["corpus_sha256"]}`.','', '| Method | Mean nDCG@3 | Pair coverage | Mean top grade (0–2) |','| --- | ---: | ---: | ---: |']
    for method,result in summary.items():lines.append(f'| {method} | {result["mean_ndcg_at_3"]:.4f} | {result["pair_coverage"]}/6 | {result["mean_top_grade"]:.3f} |')
    lines+=['','These numbers measure agreement with the supplied editorial labels only. They do not establish superiority, factual correctness, academic novelty, or better learning.','','## Performance','','| Operation | Median ms | Max ms | Runs |','| --- | ---: | ---: | ---: |']
    for name,t in timings.items():lines.append(f'| {name} | {t["median_ms"]} | {t["max_ms"]} | {t["runs"]} |')
    lines+=['',f'Engine construction: {construction_ms:.3f} ms. Python {platform.python_version()}, {platform.platform()}. Timings include operation execution only; construction is reported separately.','','## Failure cases and limitations','']+['- '+text for text in output['limitations']]
    failures=[r for r in rows if r['method']=='experimental' and r['top_grade']!=2]
    lines+=['', 'Experimental top-rank failures: '+('; '.join(f'{r["start"]} → {r["end"]}: grade {r["top_grade"]}' for r in failures) if failures else 'none on these six editorial pairs; this tiny result does not predict general performance.'),'','Full path orders and per-pair results: `discovery-results.json`. Reproduce with `.venv\Scripts\python -m scripts.evaluate_discovery`. No network or local database mutation is required.']
    (ROOT/'research/discovery-evaluation.md').write_text('\n'.join(lines)+'\n',encoding='utf-8')
    print(json.dumps({'summary':summary,'timings':timings},indent=2))


if __name__=='__main__':main()
