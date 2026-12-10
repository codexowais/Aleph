import { useEffect, useRef, useState } from "react";
import * as d3 from "d3";
import type { GraphData, NodeRecord, EdgeRecord } from "./types";
import { label } from "./types";

type Point = d3.SimulationNodeDatum & { record: NodeRecord; id: string };
type Line = d3.SimulationLinkDatum<Point> & { record: EdgeRecord };
function wrap(text: string, max: number) {
  const lines: string[] = [];
  let line = "";
  for (const word of text.split(" ")) {
    if ((line + " " + word).length > max && line) {
      lines.push(line);
      line = word;
    } else line += (line ? " " : "") + word;
  }
  if (line) lines.push(line);
  return lines;
}

export function Graph({
  data,
  selected,
  onNode,
  onEdge,
  resetKey,
}: {
  data: GraphData;
  selected: string;
  onNode: (n: NodeRecord) => void;
  onEdge: (e: EdgeRecord) => void;
  resetKey: number;
}) {
  const svg = useRef<SVGSVGElement>(null),
    layer = useRef<SVGGElement>(null);
  const [layout, setLayout] = useState<{ nodes: Point[]; links: Line[] }>({
    nodes: [],
    links: [],
  });
  const zoom = useRef<d3.ZoomBehavior<SVGSVGElement, unknown> | null>(null);
  useEffect(() => {
    const nodes: Point[] = data.nodes.map((record, i) => ({
      record,
      id: record.id,
      x: 500 + Math.cos(i * 2.399) * 200,
      y: 340 + Math.sin(i * 2.399) * 200,
      ...(record.id === selected ? { fx: 500, fy: 340 } : {}),
    }));
    const links: Line[] = data.relationships.map((record) => ({
      source: record.source,
      target: record.target,
      record,
    }));
    const simulation = d3
      .forceSimulation(nodes)
      .randomSource(d3.randomLcg(0.42))
      .force(
        "links",
        d3
          .forceLink<Point, Line>(links)
          .id((n) => n.id)
          .distance(210)
          .strength(0.25),
      )
      .force("charge", d3.forceManyBody().strength(-750))
      .force("collide", d3.forceCollide(100))
      .force("x", d3.forceX(500).strength(0.04))
      .force("y", d3.forceY(340).strength(0.05))
      .stop();
    for (let i = 0; i < 220; i++) simulation.tick();
    setLayout({ nodes, links });
    return () => {
      simulation.stop();
    };
  }, [data, selected]);
  useEffect(() => {
    if (!svg.current || !layer.current) return;
    const behavior = d3
      .zoom<SVGSVGElement, unknown>()
      .scaleExtent([0.25, 3])
      .on("zoom", (event) => {
        d3.select(layer.current).attr("transform", event.transform.toString());
      });
    zoom.current = behavior;
    d3.select(svg.current).call(behavior).on("dblclick.zoom", null);
    return () => {
      d3.select(svg.current).on(".zoom", null);
    };
  }, []);
  useEffect(() => {
    if (svg.current && zoom.current)
      d3.select(svg.current).call(zoom.current.transform, d3.zoomIdentity);
  }, [resetKey]);
  return (
    <div className="graph-stage">
      <svg
        ref={svg}
        viewBox="0 0 1000 720"
        aria-label="Interactive knowledge graph"
        className="graph-svg"
      >
        <defs>
          <pattern
            id="dots"
            width="32"
            height="32"
            patternUnits="userSpaceOnUse"
          >
            <circle cx="1" cy="1" r=".7" fill="#b8b4ac" />
          </pattern>
          <marker
            id="arrow"
            viewBox="0 -5 10 10"
            refX="20"
            markerWidth="5"
            markerHeight="5"
            orient="auto"
          >
            <path d="M0,-5L10,0L0,5" fill="#99958e" />
          </marker>
        </defs>
        <rect width="1000" height="720" fill="url(#dots)" opacity=".46" />
        <g ref={layer}>
          {data.nodes.length === 1 && (
            <g className="orbits" fill="none" stroke="#d8d3ca">
              <circle cx="500" cy="340" r="170" />
              <circle cx="500" cy="340" r="285" strokeDasharray="2 9" />
              <path d="M500 35V95M500 585V645M195 340H255M745 340H805" />
            </g>
          )}
          {layout.links.map((line) => {
            const a = line.source as Point,
              b = line.target as Point;
            return (
              <g
                key={line.record.id}
                className={"edge " + line.record.provenance}
                onClick={() => onEdge(line.record)}
              >
                <line
                  x1={a.x}
                  y1={a.y}
                  x2={b.x}
                  y2={b.y}
                  className="edge-hit"
                />
                <line
                  x1={a.x}
                  y1={a.y}
                  x2={b.x}
                  y2={b.y}
                  markerEnd="url(#arrow)"
                  className="edge-line"
                />
                <title>
                  {line.record.type}: {line.record.justification}
                </title>
              </g>
            );
          })}
          {layout.nodes.map(({ record, x, y }) => {
            const active = record.id === selected;
            const initial = data.nodes.length === 1;
            const lines = wrap(label(record), initial ? 28 : active ? 26 : 24);
            return (
              <g
                role="button"
                tabIndex={0}
                aria-label={label(record)}
                key={record.id}
                transform={`translate(${x},${y})`}
                className={`graph-node ${active ? "active" : ""} ${initial ? "initial" : ""}`}
                onClick={() => onNode(record)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" || e.key === " ") {
                    e.preventDefault();
                    onNode(record);
                  }
                }}
              >
                <rect
                  x={initial ? -230 : active ? -170 : -130}
                  y={initial ? -112 : -43}
                  width={initial ? 460 : active ? 340 : 260}
                  height={
                    (initial ? 155 : 85) +
                    lines.length * (initial ? 39 : active ? 27 : 21)
                  }
                  fill="transparent"
                />
                <circle
                  r={active ? 10 : 5}
                  fill={
                    active
                      ? "#2845D6"
                      : record.kind === "question"
                        ? "#101010"
                        : "#808080"
                  }
                />
                {active && (
                  <circle r="20" fill="none" stroke="#2845D6" opacity=".22" />
                )}
                <text
                  textAnchor="middle"
                  y={initial ? -95 : -28}
                  className="node-kind"
                >
                  {initial
                    ? "BEGIN WITH A QUESTION"
                    : record.kind.toUpperCase()}
                </text>
                <text textAnchor="middle" y="40" className="node-label">
                  {lines.map((line, i) => (
                    <tspan
                      key={i}
                      x="0"
                      dy={i ? (initial ? 39 : active ? 27 : 21) : 0}
                    >
                      {line}
                    </tspan>
                  ))}
                </text>
                <title>{record.disciplines.join(" · ")}</title>
              </g>
            );
          })}
        </g>
      </svg>
      <div className="zoom-tools">
        <button
          aria-label="Zoom in"
          onClick={() =>
            svg.current &&
            zoom.current &&
            d3.select(svg.current).call(zoom.current.scaleBy, 1.3)
          }
        >
          +
        </button>
        <button
          aria-label="Zoom out"
          onClick={() =>
            svg.current &&
            zoom.current &&
            d3.select(svg.current).call(zoom.current.scaleBy, 0.77)
          }
        >
          −
        </button>
        <button
          aria-label="Reset graph view"
          onClick={() =>
            svg.current &&
            zoom.current &&
            d3.select(svg.current).call(zoom.current.transform, d3.zoomIdentity)
          }
        >
          ↗
        </button>
      </div>
    </div>
  );
}
