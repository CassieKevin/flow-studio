import { useCallback, useRef, useState } from "react";
import type { FlowEdge, FlowNode, Position, RunNodeState, Workflow } from "../types";
import { checkEdge, clampScale, NODE_HEIGHT, NODE_WIDTH, screenToWorld } from "../lib/graph";
import { EdgeLayer } from "./EdgeLayer";
import { NodeCard } from "./NodeCard";

interface CanvasProps {
  workflow: Workflow;
  selectedNodeId: string | null;
  selectedEdgeId: string | null;
  nodeStates: Record<string, RunNodeState>;
  onMoveNode: (nodeId: string, position: Position) => void;
  onSelectNode: (node: FlowNode | null) => void;
  onSelectEdge: (edge: FlowEdge | null) => void;
  onConnect: (source: string, target: string) => void;
  onReject: (reason: string) => void;
  onDropNode: (type: FlowNode["type"], position: Position) => void;
}

interface DragState {
  kind: "node" | "pan" | "connect";
  nodeId?: string;
  sourceId?: string;
  pointerStart: Position;
  origin: Position;
  moved: boolean;
}

const REJECTION_TEXT: Record<string, string> = {
  self: "不能连接节点自身",
  duplicate: "两个节点之间已存在连线",
  cycle: "该连线会导致流程图成环",
  input_target: "输入节点不能作为连线目标",
  aggregate_source: "汇总节点不能作为连线起点",
  missing: "无效连线",
};

export function Canvas({
  workflow,
  selectedNodeId,
  selectedEdgeId,
  nodeStates,
  onMoveNode,
  onSelectNode,
  onSelectEdge,
  onConnect,
  onReject,
  onDropNode,
}: CanvasProps) {
  const surfaceRef = useRef<HTMLDivElement>(null);
  const [transform, setTransform] = useState({ x: 40, y: 40, scale: 1 });
  const dragRef = useRef<DragState | null>(null);
  const [draftLine, setDraftLine] = useState<{ from: Position; to: Position } | null>(null);

  const toWorld = useCallback(
    (event: React.PointerEvent | React.DragEvent): Position => {
      const rect = surfaceRef.current?.getBoundingClientRect();
      const point = { x: event.clientX - (rect?.left ?? 0), y: event.clientY - (rect?.top ?? 0) };
      return screenToWorld(point, transform);
    },
    [transform],
  );

  const handleNodePointerDown = (event: React.PointerEvent, node: FlowNode) => {
    if (event.button !== 0) {
      return;
    }
    event.currentTarget.setPointerCapture?.(event.pointerId);
    dragRef.current = {
      kind: "node",
      nodeId: node.id,
      pointerStart: { x: event.clientX, y: event.clientY },
      origin: { ...node.position },
      moved: false,
    };
  };

  const handleStartConnect = (event: React.PointerEvent, node: FlowNode) => {
    const world = toWorld(event);
    dragRef.current = {
      kind: "connect",
      sourceId: node.id,
      pointerStart: world,
      origin: { x: node.position.x + NODE_WIDTH, y: node.position.y + NODE_HEIGHT / 2 },
      moved: false,
    };
    setDraftLine({ from: dragRef.current.origin, to: world });
  };

  const handleFinishConnect = (target: FlowNode) => {
    const sourceId = dragRef.current?.sourceId;
    if (sourceId) {
      const reason = checkEdge(workflow, sourceId, target.id);
      if (reason) {
        onReject(REJECTION_TEXT[reason] ?? "无效连线");
      } else {
        onConnect(sourceId, target.id);
      }
    }
    dragRef.current = null;
    setDraftLine(null);
  };

  const handleSurfacePointerDown = (event: React.PointerEvent) => {
    if (event.target !== event.currentTarget && !(event.target as HTMLElement).classList.contains("world")) {
      return;
    }
    dragRef.current = {
      kind: "pan",
      pointerStart: { x: event.clientX, y: event.clientY },
      origin: { x: transform.x, y: transform.y },
      moved: false,
    };
  };

  const handlePointerMove = (event: React.PointerEvent) => {
    const drag = dragRef.current;
    if (!drag) {
      return;
    }
    const deltaX = event.clientX - drag.pointerStart.x;
    const deltaY = event.clientY - drag.pointerStart.y;
    if (Math.abs(deltaX) + Math.abs(deltaY) > 3) {
      drag.moved = true;
    }
    if (drag.kind === "pan") {
      setTransform((current) => ({ ...current, x: drag.origin.x + deltaX, y: drag.origin.y + deltaY }));
    } else if (drag.kind === "node" && drag.nodeId) {
      onMoveNode(drag.nodeId, {
        x: Math.max(0, drag.origin.x + deltaX / transform.scale),
        y: Math.max(0, drag.origin.y + deltaY / transform.scale),
      });
    } else if (drag.kind === "connect") {
      setDraftLine({ from: drag.origin, to: toWorld(event) });
    }
  };

  const handlePointerUp = () => {
    dragRef.current = null;
    setDraftLine(null);
  };

  const handleWheel = (event: React.WheelEvent) => {
    event.preventDefault();
    const rect = surfaceRef.current?.getBoundingClientRect();
    if (!rect) {
      return;
    }
    const cursor = { x: event.clientX - rect.left, y: event.clientY - rect.top };
    setTransform((current) => {
      const nextScale = clampScale(current.scale * (event.deltaY > 0 ? 0.92 : 1.08));
      const worldX = (cursor.x - current.x) / current.scale;
      const worldY = (cursor.y - current.y) / current.scale;
      return {
        scale: nextScale,
        x: cursor.x - worldX * nextScale,
        y: cursor.y - worldY * nextScale,
      };
    });
  };

  const handleDrop = (event: React.DragEvent) => {
    event.preventDefault();
    const type = event.dataTransfer.getData("application/x-flow-node") as FlowNode["type"];
    if (!type) {
      return;
    }
    const world = toWorld(event);
    onDropNode(type, { x: world.x - NODE_WIDTH / 2, y: world.y - NODE_HEIGHT / 2 });
  };

  const zoom = (factor: number) =>
    setTransform((current) => ({ ...current, scale: clampScale(current.scale * factor) }));

  return (
    <div
      ref={surfaceRef}
      className="canvas-surface"
      onPointerDown={handleSurfacePointerDown}
      onPointerMove={handlePointerMove}
      onPointerUp={handlePointerUp}
      onPointerLeave={handlePointerUp}
      onWheel={handleWheel}
      onDragOver={(event) => event.preventDefault()}
      onDrop={handleDrop}
      onClick={() => {
        if (!dragRef.current?.moved) {
          onSelectNode(null);
          onSelectEdge(null);
        }
      }}
    >
      <div
        className="world"
        style={{ transform: `translate(${transform.x}px, ${transform.y}px) scale(${transform.scale})` }}
      >
        <EdgeLayer
          nodes={workflow.nodes}
          edges={workflow.edges}
          nodeStates={nodeStates}
          selectedEdgeId={selectedEdgeId}
          onSelect={onSelectEdge}
        />
        {draftLine && (
          <svg className="draft-layer" width="100%" height="100%">
            <path
              d={`M ${draftLine.from.x} ${draftLine.from.y} L ${draftLine.to.x} ${draftLine.to.y}`}
              className="draft-edge"
            />
            <circle cx={draftLine.to.x} cy={draftLine.to.y} r={5} className="draft-dot" />
          </svg>
        )}
        {workflow.nodes.map((node) => (
          <NodeCard
            key={node.id}
            node={node}
            selected={selectedNodeId === node.id}
            runState={nodeStates[node.id]}
            connecting={draftLine !== null}
            onPointerDown={handleNodePointerDown}
            onSelect={onSelectNode}
            onStartConnect={handleStartConnect}
            onFinishConnect={handleFinishConnect}
          />
        ))}
      </div>
      <div className="zoom-toolbar">
        <button type="button" onClick={() => zoom(1.15)} aria-label="放大">＋</button>
        <span className="zoom-value">{Math.round(transform.scale * 100)}%</span>
        <button type="button" onClick={() => zoom(1 / 1.15)} aria-label="缩小">－</button>
        <button type="button" onClick={() => setTransform({ x: 40, y: 40, scale: 1 })}>重置</button>
      </div>
    </div>
  );
}
