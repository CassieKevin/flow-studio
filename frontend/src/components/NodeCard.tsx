import type { FlowNode, RunNodeState } from "../types";
import { NODE_HEIGHT, NODE_WIDTH } from "../lib/graph";

const TYPE_META: Record<FlowNode["type"], { title: string; icon: string; accent: string }> = {
  input: { title: "输入", icon: "▣", accent: "#2f9e6e" },
  transform: { title: "变换", icon: "ƒ", accent: "#3563d1" },
  filter: { title: "过滤", icon: "◇", accent: "#b7791f" },
  aggregate: { title: "汇总", icon: "Σ", accent: "#7a4fd0" },
};

interface NodeCardProps {
  node: FlowNode;
  selected: boolean;
  runState?: RunNodeState;
  onPointerDown: (event: React.PointerEvent, node: FlowNode) => void;
  onSelect: (node: FlowNode) => void;
  onStartConnect: (event: React.PointerEvent, node: FlowNode) => void;
  onFinishConnect: (node: FlowNode) => void;
  connecting: boolean;
}

export function NodeCard({
  node,
  selected,
  runState,
  onPointerDown,
  onSelect,
  onStartConnect,
  onFinishConnect,
  connecting,
}: NodeCardProps) {
  const meta = TYPE_META[node.type];
  return (
    <div
      className={`node-card node-${node.type} state-${runState ?? "idle"} ${selected ? "selected" : ""}`}
      style={{ left: node.position.x, top: node.position.y, width: NODE_WIDTH, minHeight: NODE_HEIGHT }}
      onPointerDown={(event) => onPointerDown(event, node)}
      onClick={(event) => {
        event.stopPropagation();
        onSelect(node);
      }}
    >
      <div className="node-header" style={{ borderLeftColor: meta.accent }}>
        <span className="node-icon" style={{ color: meta.accent }}>
          {meta.icon}
        </span>
        <div className="node-titles">
          <span className="node-type-label">{meta.title}</span>
          <strong className="node-label">{node.label}</strong>
        </div>
        <span className={`state-badge ${runState ? "visible" : ""}`}>{runState ?? "未运行"}</span>
      </div>
      <div className="node-summary">{summarize(node)}</div>
      {node.type !== "input" && (
        <span
          className="port port-in"
          onPointerUp={(event) => {
            event.stopPropagation();
            onFinishConnect(node);
          }}
        />
      )}
      {node.type !== "aggregate" && (
        <span
          className={`port port-out ${connecting ? "connecting" : ""}`}
          onPointerDown={(event) => {
            event.stopPropagation();
            onStartConnect(event, node);
          }}
        />
      )}
    </div>
  );
}

function summarize(node: FlowNode): string {
  const params = node.params;
  if (node.type === "input") {
    return `${params.data?.length ?? 0} 条记录`;
  }
  if (node.type === "transform") {
    return `${params.assignments?.length ?? 0} 个赋值 · ${params.renames?.length ?? 0} 个重命名`;
  }
  if (node.type === "filter") {
    return params.expression || "未设置条件";
  }
  const ops = (params.operations ?? []).map((operation) => operation.op).join(" / ");
  return `${ops || "无操作"}${params.group_by ? ` · 按 ${params.group_by} 分组` : ""}`;
}
