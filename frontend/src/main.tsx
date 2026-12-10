import React, { useEffect, useMemo, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { Graph } from "./Graph";
import { DiscoveryPanel, type Mode } from "./DiscoveryPanel";
import { api, label } from "./types";
import type { NodeRecord, EdgeRecord, SourceRecord, GraphData } from "./types";
import "./style.css";

const origin = "q:existence";
const pretty = (s: string) => s.replaceAll("_", " ");

function Sources({ ids }: { ids: string[] }) {
  const [sources, setSources] = useState<SourceRecord[]>([]),
    [error, setError] = useState("");
  useEffect(() => {
    let valid = true;
    setSources([]);
    setError("");
    Promise.all(
      ids.map((id) => api<SourceRecord>("/sources/" + encodeURIComponent(id))),
    )
      .then((result) => {
        if (valid) setSources(result);
      })
      .catch((e) => {
        if (valid) setError(e.message);
      });
    return () => {
      valid = false;
    };
  }, [ids.join("|")]);
  return (
    <section className="sources">
      <h3>
        Source notes <span>{ids.length.toString().padStart(2, "0")}</span>
      </h3>
      {error && <p role="alert">{error}</p>}
      {!ids.length && (
        <p className="muted">
          No supporting source attached. Treat this as an unreviewed editorial
          connection.
        </p>
      )}
      {sources.map((source) => (
        <details key={source.id}>
          <summary>
            {source.title}
            <span>↗</span>
          </summary>
          <p>{source.attribution}</p>
          <p className="mono">{source.license}</p>
          <p>
            Retrieved {new Date(source.retrieved_at).toLocaleDateString()}
            {source.revision_id ? ` · Revision ${source.revision_id}` : ""}
          </p>
          {source.extract && <p className="extract">{source.extract}</p>}
          <a
            href={source.revision_url || source.url}
            target="_blank"
            rel="noreferrer"
          >
            Read source ↗
          </a>
          {source.history_url && (
            <>
              {" "}
              ·{" "}
              <a href={source.history_url} target="_blank" rel="noreferrer">
                Contributors
              </a>
            </>
          )}
          <details>
            <summary>Provenance record</summary>
            <pre>{JSON.stringify(source.metadata, null, 2)}</pre>
          </details>
        </details>
      ))}
    </section>
  );
}

function App() {
  const [data, setData] = useState<GraphData>({ nodes: [], relationships: [] }),
    [current, setCurrent] = useState<NodeRecord | null>(null),
    [edge, setEdge] = useState<EdgeRecord | null>(null);
  const [expanded, setExpanded] = useState(false),
    [query, setQuery] = useState(""),
    [results, setResults] = useState<NodeRecord[]>([]),
    [trail, setTrail] = useState<NodeRecord[]>([]);
  const [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [notice, setNotice] = useState(""),
    [resetKey, setResetKey] = useState(0),
    [filter, setFilter] = useState("all");
  const [importOpen, setImportOpen] = useState(false),
    [article, setArticle] = useState(""),
    [offline, setOffline] = useState(false),
    [discoveries, setDiscoveries] = useState<
      { node: NodeRecord; score: number; signals: Record<string, number> }[]
    >([]);
  const [mode, setMode] = useState<Mode>("explore");
  const generation = useRef(0);
  useEffect(() => {
    const shortcut = (event: KeyboardEvent) => {
      if (
        event.key === "/" &&
        !(event.target instanceof HTMLInputElement) &&
        !(event.target instanceof HTMLTextAreaElement)
      ) {
        event.preventDefault();
        document.querySelector<HTMLInputElement>(".search input")?.focus();
      }
      if (event.key === "Escape") setImportOpen(false);
    };
    window.addEventListener("keydown", shortcut);
    return () => window.removeEventListener("keydown", shortcut);
  }, []);
  useEffect(() => {
    if (!importOpen) return;
    const previous = document.activeElement as HTMLElement | null;
    const dialog = document.querySelector<HTMLElement>(".import-panel");
    const trap = (event: KeyboardEvent) => {
      if (event.key !== "Tab" || !dialog) return;
      const items = Array.from(
        dialog.querySelectorAll<HTMLElement>(
          "button:not(:disabled),input:not(:disabled),a[href]",
        ),
      );
      const first = items[0],
        last = items.at(-1);
      if (event.shiftKey && document.activeElement === first) {
        event.preventDefault();
        last?.focus();
      } else if (!event.shiftKey && document.activeElement === last) {
        event.preventDefault();
        first?.focus();
      }
    };
    document.addEventListener("keydown", trap);
    return () => {
      document.removeEventListener("keydown", trap);
      previous?.focus();
    };
  }, [importOpen]);
  useEffect(() => {
    api<NodeRecord>("/nodes/" + origin)
      .then((n) => {
        setData({ nodes: [n], relationships: [] });
        setCurrent(n);
        setTrail([n]);
      })
      .catch((e) => setError(e.message));
  }, []);
  useEffect(() => {
    let live = true;
    if (!query.trim()) {
      setResults([]);
      return;
    }
    const timer = setTimeout(
      () =>
        api<{ results: NodeRecord[] }>("/search?q=" + encodeURIComponent(query))
          .then((r) => {
            if (live) setResults(r.results);
          })
          .catch((e) => {
            if (live) setError(e.message);
          }),
      200,
    );
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [query]);
  async function explore(n: NodeRecord, append = true) {
    setMode("explore");
    const version = ++generation.current;
    setBusy(true);
    setError("");
    setDiscoveries([]);
    try {
      const next = await api<GraphData>(
        "/graph?node=" + encodeURIComponent(n.id) + "&depth=1&limit=24",
      );
      if (version !== generation.current) return;
      setData((prev) => {
        const nodes = new Map(prev.nodes.map((n) => [n.id, n]));
        next.nodes.forEach((n) => nodes.set(n.id, n));
        const edges = new Map(prev.relationships.map((e) => [e.id, e]));
        next.relationships.forEach((e) => edges.set(e.id, e));
        if (nodes.size > 55) {
          setNotice(
            "View recentered to keep this neighborhood readable. Your trail is preserved.",
          );
          return next;
        }
        return {
          nodes: [...nodes.values()],
          relationships: [...edges.values()],
        };
      });
      setCurrent(n);
      setEdge(null);
      setExpanded(true);
      setQuery("");
      setResults([]);
      setResetKey((k) => k + 1);
      if (append) setTrail((t) => (t.at(-1)?.id === n.id ? t : [...t, n]));
      if (next.truncated)
        setNotice(
          "Showing a bounded neighborhood. Expand another node to continue.",
        );
    } catch (e) {
      setError((e as Error).message);
    } finally {
      if (version === generation.current) setBusy(false);
    }
  }
  function select(n: NodeRecord) {
    if (!expanded) {
      void explore(n);
      return;
    }
    generation.current++;
    setBusy(false);
    setCurrent(n);
    setEdge(null);
    setDiscoveries([]);
    setTrail((t) => (t.at(-1)?.id === n.id ? t : [...t, n]));
  }
  async function discover() {
    if (!current) return;
    const version = ++generation.current;
    setBusy(true);
    setError("");
    try {
      const r = await api<{
        candidates: {
          target: string;
          score: number;
          signals: Record<string, number>;
        }[];
      }>("/discover/" + encodeURIComponent(current.id));
      const suggestions = await Promise.all(
        r.candidates
          .slice(0, 4)
          .map(async (c) => ({
            node: await api<NodeRecord>(
              "/nodes/" + encodeURIComponent(c.target),
            ),
            score: c.score,
            signals: c.signals,
          })),
      );
      if (version === generation.current) setDiscoveries(suggestions);
    } catch (e) {
      if (version === generation.current) setError((e as Error).message);
    } finally {
      if (version === generation.current) setBusy(false);
    }
  }
  async function importArticle(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const r = await api<{
        imported: number;
        nodes: string[];
        errors: string[];
        requests: number;
      }>("/import/wikimedia", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title: article,
          max_articles: 1,
          depth: 0,
          request_budget: 12,
          offline,
        }),
      });
      setNotice(
        `${r.imported} article imported · ${r.requests} HTTP requests${r.errors.length ? " · " + r.errors.join("; ") : ""}`,
      );
      if (r.nodes[0]) {
        const node = await api<NodeRecord>(
          "/nodes/" + encodeURIComponent(r.nodes[0]),
        );
        await explore(node);
        setImportOpen(false);
      }
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  const visible = useMemo(
    () => ({
      ...data,
      relationships: data.relationships.filter(
        (e) =>
          filter === "all" ||
          (filter === "editorial" &&
            ["editorial", "curated"].includes(e.provenance)) ||
          (filter === "raw" &&
            ["wikipedia_link", "wikidata_statement"].includes(e.provenance)),
      ),
    }),
    [data, filter],
  );
  const adjacent = current
    ? data.relationships.filter(
        (e) => e.source === current.id || e.target === current.id,
      )
    : [];
  return (
    <div className="app">
      <header>
        <a className="brand" href="/" aria-label="ALEPH home">
          <span className="aleph">ℵ</span>
          <span>
            ALEPH<small>AN ATLAS OF QUESTIONS</small>
          </span>
        </a>
        <div className="edition">
          GENESIS / 0.1
          <br />
          <span>LOCAL RESEARCH EDITION</span>
        </div>
        <div className="search">
          <span aria-hidden="true">⌕</span>
          <input
            aria-label="Search questions and concepts"
            placeholder="Follow a question…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
          />
          <kbd>/</kbd>
          {query && (
            <div className="search-results">
              {results.length ? (
                results.map((n) => (
                  <button key={n.id} onClick={() => void explore(n)}>
                    <small>
                      {n.kind} / {n.disciplines[0]}
                    </small>
                    {label(n)}
                    <span>↗</span>
                  </button>
                ))
              ) : (
                <div className="search-miss"><p>No local matches for “{query}”.</p><button onClick={() => { setArticle(query.trim()); setImportOpen(true); setQuery(""); }}>Acquire this concept from Wikipedia ↗</button><small>One article · bounded requests · cache-only option available</small></div>
              )}
            </div>
          )}
        </div>
        <button
          className="import-toggle"
          onClick={() => setImportOpen(!importOpen)}
        >
          Add a reading <span>＋</span>
        </button>
      </header>
      <nav className="mode-nav" aria-label="Exploration modes">
        {(["explore","connect","bridge","serendipity"] as Mode[]).map(item => <button key={item} aria-pressed={mode===item} onClick={() => { generation.current++; setBusy(false); setMode(item); if(item!=="explore")setExpanded(true); }}>{item[0].toUpperCase()+item.slice(1)}</button>)}
        <span>FOLLOW A QUESTION. FIND A CONNECTION.</span>
      </nav>
      <div className="workspace">
        <main className={expanded ? "explorer expanded" : "explorer"}>
          <div className="canvas-top">
            <span className="mono">
              FIELD {String(trail.length).padStart(2, "0")} /{" "}
              {expanded ? "FOLLOW THE CONNECTIONS" : "THE FIRST QUESTION"}
            </span>
            <span className="local">
              <i /> Local collection
            </span>
          </div>
          {current && (
            <Graph
              data={visible}
              selected={current.id}
              resetKey={resetKey}
              onNode={select}
              onEdge={(e) => {
                setEdge(e);
                setExpanded(true);
              }}
            />
          )}
          {!current && !error && (
            <div className="loading">Opening the atlas…</div>
          )}
          <div className="canvas-bottom">
            {expanded ? (
              <>
                <div className="legend">
                  <span>
                    <i /> Editorial
                  </span>
                  <span>
                    <i className="raw" /> Raw source link
                  </span>
                  <select
                    aria-label="Relationship layer"
                    value={filter}
                    onChange={(e) => setFilter(e.target.value)}
                  >
                    <option value="all">All connections</option>
                    <option value="editorial">Editorial connections</option>
                    <option value="raw">Raw source links</option>
                  </select>
                </div>
                <span className="mono">{data.nodes.length} NODES IN VIEW</span>
              </>
            ) : (
              <>
                <p>Every question contains a universe.</p>
                <button
                  className="primary"
                  disabled={busy || !current}
                  onClick={() => current && void explore(current)}
                >
                  Begin exploring <span>↗</span>
                </button>
                <span className="hint">No destination required.</span>
              </>
            )}
          </div>
        </main>
        {expanded && current && (
          <aside className="inspector">
            {mode !== "explore" ? <DiscoveryPanel mode={mode} current={current} exclude={data.nodes.map(n=>n.id)} onShowPath={graph=>{setData(graph);setEdge(null);setFilter("all");setResetKey(k=>k+1);}}/> : <>

            <div className="panel-index">
              <span>{edge ? "CONNECTION NOTE" : "READING ROOM"}</span>
              <span>{edge ? "↔" : "¶"}</span>
            </div>
            {edge ? (
              <>
                <div className="eyebrow">
                  {pretty(edge.provenance)} · {edge.review_status}
                </div>
                <h1 className="edge-title">{pretty(edge.type)}</h1>
                <p className="edge-route">
                  {label(
                    data.nodes.find((n) => n.id === edge.source) ??
                      ({ id: edge.source } as NodeRecord),
                  )}
                  <br />
                  <span>↓</span>
                  <br />
                  {label(
                    data.nodes.find((n) => n.id === edge.target) ??
                      ({ id: edge.target } as NodeRecord),
                  )}
                </p>
                <p className="explanation">{edge.justification}</p>
                <div className="status-note">
                  {edge.review_status === "reviewed"
                    ? "A recorded human review supports this connection; review does not establish certainty."
                    : "This relationship has not been independently reviewed."}
                </div>
                <Sources ids={edge.evidence} />
                <button className="text-button" onClick={() => setEdge(null)}>
                  ← Return to question
                </button>
              </>
            ) : (
              <>
                <div className="eyebrow">
                  {current.kind} · {pretty(current.epistemic_status)}
                </div>
                <h1>{label(current)}</h1>
                <div className="disciplines">
                  {current.disciplines.map((d) => (
                    <span key={d}>{d}</span>
                  ))}
                </div>
                {current.summary && (
                  <p className="summary">{current.summary}</p>
                )}
                <button
                  className="primary"
                  disabled={busy}
                  onClick={() => void explore(current)}
                >
                  Expand this neighborhood <span>＋</span>
                </button>
                <p className="status-note">
                  Connections are routes for inquiry. Read their justifications
                  before drawing conclusions.
                </p>
                <section className="connections">
                  <h3>
                    Connected threads{" "}
                    <span>{adjacent.length.toString().padStart(2, "0")}</span>
                  </h3>
                  {adjacent.map((e) => {
                    const other = data.nodes.find(
                      (n) =>
                        n.id ===
                        (e.source === current.id ? e.target : e.source),
                    );
                    return (
                      <button key={e.id} onClick={() => setEdge(e)}>
                        <small>
                          {pretty(e.provenance)} · {e.review_status}
                        </small>
                        <span>{other ? label(other) : e.target}</span>
                        <b>↗</b>
                      </button>
                    );
                  })}
                </section>
                <Sources ids={current.sources} />
                <button
                  className="text-button"
                  disabled={busy}
                  onClick={() => setMode("serendipity")}
                >
                  Find a distant connection ↗
                </button>
                {discoveries.length > 0 && (
                  <section className="discoveries">
                    <p className="muted">
                      Experimental suggestions. Scores rank navigation, not
                      truth.
                    </p>
                    {discoveries.map((d) => (
                      <details key={d.node.id}>
                        <summary>
                          {label(d.node)} <span>{d.score.toFixed(2)}</span>
                        </summary>
                        <pre>{JSON.stringify(d.signals, null, 2)}</pre>
                        <button onClick={() => void explore(d.node)}>
                          Explore this question ↗
                        </button>
                      </details>
                    ))}
                  </section>
                )}
              </>
            )}
          </>}
          </aside>
        )}
      </div>
      <footer>
        <span className="trail-label">YOUR THREAD</span>
        <nav aria-label="Exploration trail">
          {trail.map((n, i) => (
            <React.Fragment key={`${n.id}-${i}`}>
              {i > 0 && <span className="trail-arrow">→</span>}
              <button
                title={label(n)}
                onClick={() => {
                  setTrail((t) => t.slice(0, i + 1));
                  void explore(n, false);
                }}
              >
                {i === 0 ? "The beginning" : label(n)}
              </button>
            </React.Fragment>
          ))}
        </nav>
        <span className="footer-note">CURIOSITY, WITHOUT AN ENDPOINT.</span>
      </footer>
      <div className="announcements" aria-live="polite">
        {busy && <p>Following the thread…</p>}
        {notice && (
          <p>
            {notice}
            <button aria-label="Dismiss notice" onClick={() => setNotice("")}>
              ×
            </button>
          </p>
        )}
        {error && (
          <p role="alert" className="error">
            {error}
            <button aria-label="Dismiss error" onClick={() => setError("")}>
              ×
            </button>
          </p>
        )}
      </div>
      {importOpen && (
        <div className="modal-backdrop" onClick={() => setImportOpen(false)}>
          <section
            className="import-panel"
            role="dialog"
            aria-modal="true"
            aria-labelledby="import-heading"
            onClick={(e) => e.stopPropagation()}
          >
            <button
              className="close"
              aria-label="Close import"
              onClick={() => setImportOpen(false)}
            >
              ×
            </button>
            <div className="eyebrow">BRING A SOURCE INTO THE ATLAS</div>
            <h2 id="import-heading">Add a reading.</h2>
            <p>
              Import one English Wikipedia article with its attribution,
              revision and outgoing links. Its Wikidata record is preserved when
              available.
            </p>
            <form onSubmit={importArticle}>
              <label>
                Article title
                <input
                  autoFocus
                  required
                  maxLength={255}
                  value={article}
                  onChange={(e) => setArticle(e.target.value)}
                  placeholder="e.g. Computation"
                />
              </label>
              <label className="checkbox">
                <input
                  type="checkbox"
                  checked={offline}
                  onChange={(e) => setOffline(e.target.checked)}
                />{" "}
                Use cached responses only
              </label>
              <p className="muted">
                Bounded to 1 article, depth 0 and 12 HTTP attempts. The
                collection never exceeds 100 imported articles.
              </p>
              <button className="primary" disabled={busy || !article.trim()}>
                {busy ? "Importing…" : "Import reading"} <span>↗</span>
              </button>
            </form>
          </section>
        </div>
      )}
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
