import type { FlowEdge, FlowNode, RunNodeState } from "../types";
import { edgePath } from "../lib/graph";

interface EdgeLayerProps {
  nodes: FlowNode[];
  edges: FlowEdge[];
  nodeStates: Record<string, RunNodeState>;
  selectedEdgeId: string | null;
  onSelect: (edge: FlowEdge) => void;
}

export function EdgeLayer({ nodes, edges, nodeStates, selectedEdgeId, onSelect }: EdgeLayerProps) {
  return (
    <svg className="edge-layer" width="100%" height="100%">
      <defs>
        <marker id="arrow" markerWidth="10" markerHeight="10" refX="8" refY="3" orient="auto" markerUnits="strokeWidth">
          <path d="M0,0 L0,6 L9,3 z" className="arrow-head" />
        </marker>
        <marker id="arrow-active" markerWidth="10" markerHeight="10" refX="8" refY="3" orient="auto" markerUnits="strokeWidth">
          <path d="M0,0 L0,6 L9,3 z" className="arrow-head-active" />
        </marker>
      </defs>
      {edges.map((edge) => {
        const sourceState = nodeStates[edge.source];
        const targetState = nodeStates[edge.target];
        const active = sourceState === "success" && targetState === "running";
        const flowed = sourceState === "success" && (targetState === "success" || targetState === "running");
        return (
          <g key={edge.id} className="edge-group" onClick={(event) => { event.stopPropagation(); onSelect(edge); }}>
            <path d={edgePath(edge, nodes)} className="edge-hit" />
            <path
              d={edgePath(edge, nodes)}
              className={`edge ${selectedEdgeId === edge.id ? "selected" : ""} edge-${targetState ?? "idle"} ${
                flowed ? "flowed" : ""
              } ${active ? "active" : ""}`}
              markerEnd={`url(#${active ? "arrow-active" : "arrow"})`}
            />
          </g>
        );
      })}
    </svg>
  );
}
