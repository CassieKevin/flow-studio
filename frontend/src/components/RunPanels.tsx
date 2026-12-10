import type { FlowNode, LogEntry, RunNodeState } from "../types";

interface LogPanelProps {
  logs: LogEntry[];
  nodes: FlowNode[];
}

export function LogPanel({ logs, nodes }: LogPanelProps) {
  const nameOf = (id: string) => nodes.find((node) => node.id === id)?.label ?? id ?? "系统";
  return (
    <div className="panel-block logs">
      <div className="panel-title">实时日志</div>
      {logs.length === 0 ? (
        <p className="muted">点击“运行流程”后，这里会实时显示节点日志。</p>
      ) : (
        <ul className="log-list">
          {logs.map((log, index) => (
            <li key={`${log.ts}-${index}`} className={`log-line log-${log.level}`}>
              <span className="log-node">{nameOf(log.nodeId)}</span>
              <span className="log-message">{log.message}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

interface OutputPanelProps {
  nodes: FlowNode[];
  selectedNodeId: string | null;
  outputs: Record<string, unknown>;
  nodeStates: Record<string, RunNodeState>;
  errors: Record<string, string>;
}

export function OutputPanel({ nodes, selectedNodeId, outputs, nodeStates, errors }: OutputPanelProps) {
  const target =
    nodes.find((node) => node.id === selectedNodeId) ??
    [...nodes].reverse().find((node) => outputs[node.id] !== undefined);
  if (!target) {
    return (
      <div className="panel-block">
        <div className="panel-title">节点输出</div>
        <p className="muted">运行后选择节点查看输出数据。</p>
      </div>
    );
  }
  const state = nodeStates[target.id];
  const error = errors[target.id];
  return (
    <div className="panel-block">
      <div className="panel-title">
        节点输出 · {target.label}
        <span className={`mini-state state-${state}`}>{state ?? "未运行"}</span>
      </div>
      {error ? (
        <pre className="output-error">{error}</pre>
      ) : outputs[target.id] !== undefined ? (
        <pre className="output-json">{JSON.stringify(outputs[target.id], null, 2)}</pre>
      ) : (
        <p className="muted">该节点尚未产生输出。</p>
      )}
    </div>
  );
}
