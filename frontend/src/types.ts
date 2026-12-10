export type NodeRecord = {
  id: string;
  kind: "question" | "concept" | "claim";
  text?: string;
  title?: string;
  summary?: string;
  disciplines: string[];
  epistemic_status: string;
  sources: string[];
  article_title?: string;
};
export type EdgeRecord = {
  id: string;
  source: string;
  target: string;
  type: string;
  justification: string;
  evidence: string[];
  provenance: string;
  review_status: string;
  metadata: Record<string, unknown>;
};
export type SourceRecord = {
  id: string;
  title: string;
  url: string;
  license: string;
  attribution: string;
  revision_id?: string;
  revision_url?: string;
  history_url?: string;
  retrieved_at: string;
  extract: string;
  metadata: Record<string, unknown>;
};
export type GraphData = {
  nodes: NodeRecord[];
  relationships: EdgeRecord[];
  truncated?: boolean;
};
export const label = (n: NodeRecord) => n.text || n.title || n.id;
export async function api<T>(url: string, init?: RequestInit): Promise<T> {
  const response = await fetch("/api" + url, init);
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const data = await response.json();
      message =
        typeof data.detail === "string"
          ? data.detail
          : JSON.stringify(data.detail);
    } catch {
      /* retain status */
    }
    throw new Error(message);
  }
  return response.json();
}
