import { useEffect, useRef, useState } from "react";
import { api, label } from "./types";
import type { EdgeRecord, GraphData, NodeRecord, SourceRecord } from "./types";

export type Mode = "explore" | "connect" | "bridge" | "serendipity";
type Recommendation = {
  target: string;
  score: number;
  signals: Record<string, number>;
  explanation: string;
  path: string[];
  nodes: NodeRecord[];
  relationships: (EdgeRecord & { traversed_reverse?: boolean })[];
  sources: SourceRecord[];
};
type Result = { recommendations: Recommendation[]; notice: string };
const pretty = (s: string) => s.replaceAll("_", " ");

function NodePicker({ name, value, onChange }: { name: string; value: NodeRecord | null; onChange: (n: NodeRecord | null) => void }) {
  const [query, setQuery] = useState(value ? label(value) : "");
  const [results, setResults] = useState<NodeRecord[]>([]);
  const [error, setError] = useState("");
  const [searching, setSearching] = useState(false);
  useEffect(() => { if (value) setQuery(label(value)); }, [value?.id]);
  useEffect(() => {
    if (value || !query.trim()) { setResults([]); return; }
    let valid = true; setSearching(true); setError("");
    const timer = setTimeout(() => api<{ results: NodeRecord[] }>("/search?q=" + encodeURIComponent(query))
      .then(r => { if (valid) setResults(r.results.filter(n => n.kind !== "claim")); })
      .catch(e => { if (valid) setError(e.message); })
      .finally(() => { if (valid) setSearching(false); }), 200);
    return () => { valid = false; clearTimeout(timer); };
  }, [query, value]);
  return <div className="node-picker"><label>{name}<input value={query} placeholder="Search a concept or question" onChange={e => { setQuery(e.target.value); onChange(null); }} /></label>
    {value && <small>Selected · {value.id}</small>}
    {!value && query && <div className="picker-results">{searching ? <p>Searching local collection…</p> : results.map(n => <button key={n.id} onClick={() => { onChange(n); setResults([]); }}>{label(n)}<small>{n.kind} · {n.disciplines.join(" / ")}</small></button>)}{!searching && !results.length && <p>No local matches. Use the main search to acquire a reading.</p>}</div>}
    {error && <p role="alert">{error}</p>}
  </div>;
}

export function DiscoveryPanel({ mode, current, exclude, onShowPath }: { mode: Exclude<Mode, "explore">; current: NodeRecord; exclude: string[]; onShowPath: (graph: GraphData) => void }) {
  const [start, setStart] = useState<NodeRecord | null>(current), [end, setEnd] = useState<NodeRecord | null>(null);
  const [result, setResult] = useState<Result | null>(null), [busy, setBusy] = useState(false), [error, setError] = useState("");
  const [selected, setSelected] = useState<number | null>(null);
  const generation = useRef(0);
  useEffect(() => { generation.current++; setStart(current); setResult(null); setSelected(null); setBusy(false); setError(""); }, [current.id, mode]);
  useEffect(() => () => { generation.current++; }, []);
  function changeStart(n: NodeRecord | null) { generation.current++; setStart(n); setResult(null); setBusy(false); }
  function changeEnd(n: NodeRecord | null) { generation.current++; setEnd(n); setResult(null); setBusy(false); }
  async function discover() {
    if (!start || (mode === "connect" && !end)) return;
    const token = ++generation.current; setBusy(true); setResult(null); setError(""); setSelected(null);
    const params = mode === "connect" ? new URLSearchParams({start:start.id, end:end!.id, k:"3"}) : new URLSearchParams({origin:start.id});
    if (mode === "serendipity") params.set("exclude", exclude.join(","));
    try { const response = await api<Result>(`/discovery/${mode}?${params}`); if (token === generation.current) setResult(response); }
    catch(e) { if (token === generation.current) setError((e as Error).message); }
    finally { if (token === generation.current) setBusy(false); }
  }
  const descriptions = { connect: "Compare supported routes between two ideas. Each route retains the meaning and direction of its original relationships.", bridge: "Find concepts that join knowledge clusters, with a path from your starting point.", serendipity: "Look beyond the immediate neighborhood for unexpected concepts with a supporting route." };
  return <section className="discovery-panel" aria-label={`${mode} discovery`}>
    <div className="panel-index"><span>{mode.toUpperCase()}</span><span>↗</span></div>
    <h1>{mode === "connect" ? "Between two ideas." : mode === "bridge" ? "Across the boundaries." : "Beyond the familiar."}</h1>
    <p className="summary">{descriptions[mode]}</p>
    <NodePicker name={mode === "connect" ? "Starting concept" : "Starting point"} value={start} onChange={changeStart}/>
    {mode === "connect" && <NodePicker name="Destination concept" value={end} onChange={changeEnd}/>}
    <button className="primary" disabled={busy || !start || (mode === "connect" && !end)} onClick={() => void discover()}>{busy ? "Tracing supported paths…" : mode === "connect" ? "Find connecting paths" : mode === "bridge" ? "Find bridge concepts" : "Find unexpected connections"}<span>↗</span></button>
    <p className="status-note">Algorithmic candidates. Scores rank exploratory usefulness, never factual correctness. Evidence quality is a metadata proxy, not a source verdict.</p>
    {error && <p role="alert" className="discovery-error">{error}</p>}
    {result && <div aria-live="polite"><p className="muted">{result.notice}</p>{!result.recommendations.length && <p className="empty-discovery">No supported route meets this mode’s constraints. Try another starting concept or expand the local collection.</p>}
      {result.recommendations.map((recommendation,index) => {
        const names = new Map(recommendation.nodes.map(n => [n.id,label(n)]));
        return <article className="recommendation" key={`${recommendation.target}-${index}`}>
          <div className="eyebrow">CANDIDATE {String(index+1).padStart(2,"0")} · SCORE {recommendation.score.toFixed(3)}</div>
          <h2>{names.get(recommendation.target) || recommendation.target}</h2>
          <p>{recommendation.explanation}</p>
          <button className="path-button" aria-pressed={selected===index} onClick={() => { setSelected(index); onShowPath({nodes:recommendation.nodes,relationships:recommendation.relationships}); }}>Show this path on the graph ↗</button>
          <ol className="supporting-path" aria-label="Supporting graph path">{recommendation.path.map((id,i) => <li key={`${id}-${i}`}>{names.get(id)||id}</li>)}</ol>
          <details><summary>Relationship explanations</summary>{recommendation.relationships.map((edge,i) => <div className="path-edge" key={`${edge.id}-${i}`}><strong>{names.get(edge.source)||edge.source} → {names.get(edge.target)||edge.target}</strong><small>{edge.type} · {pretty(edge.provenance)} · {edge.review_status}</small>{edge.traversed_reverse && <p className="reverse-note">Traversed in reverse for navigation; the semantic relationship still points as shown above.</p>}<p>{edge.justification}</p><p className="muted">{edge.evidence.length ? `Evidence: ${edge.evidence.map(id => recommendation.sources.find(s=>s.id===id)?.title||id).join("; ")}` : "No supporting evidence attached."}</p></div>)}</details>
          <details><summary>Ranking signal breakdown</summary><dl className="signal-breakdown">{Object.entries(recommendation.signals).map(([name,value])=><ReactSignal key={name} name={pretty(name)} value={value}/>)}</dl></details>
          <details><summary>Relevant sources ({recommendation.sources.length})</summary>{recommendation.sources.length ? recommendation.sources.map(source=><div className="path-source" key={source.id}><a href={source.revision_url||source.url} target="_blank" rel="noreferrer">{source.title} ↗</a><p>{source.attribution}</p><p>{source.license}{source.revision_id ? ` · Revision ${source.revision_id}`:""}</p><p>Retrieved {source.retrieved_at}</p></div>) : <p className="muted">This route has no attached source records; inspect its unsupported-relationship penalty.</p>}</details>
        </article>;
      })}</div>}
  </section>;
}

function ReactSignal({name,value}:{name:string;value:number}) { return <><dt>{name}</dt><dd>{value.toFixed(3)}</dd></>; }
