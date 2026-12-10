import { useCallback, useEffect, useMemo, useState } from "react";
import { Canvas } from "./components/Canvas";
import { Inspector } from "./components/Inspector";
import { LogPanel, OutputPanel } from "./components/RunPanels";
import { NodePalette } from "./components/NodePalette";
import { useHistory } from "./hooks/useHistory";
import { useRunState } from "./hooks/useRunState";
import { loadSample, validateWorkflow } from "./lib/api";
import { checkEdge, createNode, uid } from "./lib/graph";
import type { FlowEdge, FlowNode, Position, ValidationIssue, Workflow } from "./types";

const STATUS_TEXT: Record<string, string> = {
  idle: "未运行",
  running: "运行中",
  success: "全部成功",
  partial: "部分成功（失败已隔离）",
  failed: "运行失败",
};

export default function App() {
  const { workflow, commit, reset, undo, redo, canUndo, canRedo } = useHistory();
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [selectedEdgeId, setSelectedEdgeId] = useState<string | null>(null);
  const [issues, setIssues] = useState<ValidationIssue[]>([]);
  const [toast, setToast] = useState<{ kind: "error" | "info"; text: string } | null>(null);
  const { state: runState, start, reset: resetRun } = useRunState(workflow);

  useEffect(() => {
    if (!toast) {
      return;
    }
    const timer = window.setTimeout(() => setToast(null), 2600);
    return () => window.clearTimeout(timer);
  }, [toast]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      const target = event.target as HTMLElement | null;
      if (target && ["INPUT", "TEXTAREA", "SELECT"].includes(target.tagName)) {
        return;
      }
      if (event.key === "Delete" || event.key === "Backspace") {
        if (selectedNodeId) {
          deleteNode(selectedNodeId);
        } else if (selectedEdgeId) {
          deleteEdge(selectedEdgeId);
        }
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  });

  const selectedNode = useMemo(
    () => workflow.nodes.find((node) => node.id === selectedNodeId) ?? null,
    [workflow.nodes, selectedNodeId],
  );
  const selectedEdge = useMemo(
    () => workflow.edges.find((edge) => edge.id === selectedEdgeId) ?? null,
    [workflow.edges, selectedEdgeId],
  );

  const showToast = useCallback((kind: "error" | "info", text: string) => setToast({ kind, text }), []);

  const handleDropNode = useCallback(
    (type: FlowNode["type"], position: Position) => {
      const node = createNode(type, position);
      commit((current) => ({ ...current, nodes: [...current.nodes, node] }));
      setSelectedNodeId(node.id);
      setSelectedEdgeId(null);
    },
    [commit],
  );

  const handleMoveNode = useCallback(
    (nodeId: string, position: Position) => {
      commit((current) => ({
        ...current,
        nodes: current.nodes.map((node) => (node.id === nodeId ? { ...node, position } : node)),
      }));
    },
    [commit],
  );

  const handleConnect = useCallback(
    (source: string, target: string) => {
      const reason = checkEdge(workflow, source, target);
      if (reason) {
        showToast("error", "连线被拒绝");
        return;
      }
      const edge: FlowEdge = { id: uid("edge"), source, target };
      commit((current) => ({ ...current, edges: [...current.edges, edge] }));
      showToast("info", "连线已创建");
    },
    [commit, workflow, showToast],
  );

  const updateNode = useCallback(
    (updated: FlowNode) => {
      commit((current) => ({
        ...current,
        nodes: current.nodes.map((node) => (node.id === updated.id ? updated : node)),
      }));
    },
    [commit],
  );

  const deleteNode = useCallback(
    (nodeId: string) => {
      commit((current) => ({
        nodes: current.nodes.filter((node) => node.id !== nodeId),
        edges: current.edges.filter((edge) => edge.source !== nodeId && edge.target !== nodeId),
      }));
      setSelectedNodeId(null);
    },
    [commit],
  );

  const deleteEdge = useCallback(
    (edgeId: string) => {
      commit((current) => ({ ...current, edges: current.edges.filter((edge) => edge.id !== edgeId) }));
      setSelectedEdgeId(null);
    },
    [commit],
  );

  const loadExample = useCallback(
    async (name: "normal" | "error") => {
      const sample = await loadSample(name);
      reset(sample);
      resetRun();
      setIssues([]);
      setSelectedNodeId(null);
      setSelectedEdgeId(null);
      showToast("info", name === "normal" ? "正常示例已加载" : "错误示例已加载");
    },
    [reset, resetRun, showToast],
  );

  const handleValidate = useCallback(async () => {
    const result = await validateWorkflow(workflow);
    setIssues(result.issues);
    showToast(result.valid ? "info" : "error", result.valid ? "DAG 校验通过" : `发现 ${result.issues.length} 个问题`);
  }, [workflow, showToast]);

  const handleRun = useCallback(async () => {
    if (!workflow.nodes.length) {
      showToast("error", "画布为空，请先拖入节点或加载示例");
      return;
    }
    const result = await validateWorkflow(workflow);
    setIssues(result.issues);
    if (!result.valid) {
      showToast("error", "流程图校验未通过，无法运行");
      return;
    }
    try {
      await start(workflow);
    } catch (error) {
      showToast("error", error instanceof Error ? error.message : "启动运行失败");
    }
  }, [workflow, start, showToast]);

  const clearCanvas = useCallback(() => {
    reset({ nodes: [], edges: [] });
    resetRun();
    setIssues([]);
    setSelectedNodeId(null);
    setSelectedEdgeId(null);
  }, [reset, resetRun]);

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <span className="brand-mark">◆</span>
          <div>
            <h1>Flow Studio</h1>
            <small>本地 JSON 工作流工作台</small>
          </div>
        </div>
        <div className="topbar-actions">
          <button type="button" onClick={() => loadExample("normal")}>加载正常示例</button>
          <button type="button" onClick={() => loadExample("error")}>加载错误示例</button>
          <button type="button" onClick={handleValidate}>校验 DAG</button>
          <button
            type="button"
            className="primary"
            onClick={handleRun}
            disabled={runState.status === "running" || workflow.nodes.length === 0}
          >
            {runState.status === "running" ? "运行中…" : "运行流程"}
          </button>
          <button type="button" onClick={clearCanvas}>清空</button>
        </div>
      </header>

      <div className="workbench">
        <aside className="left-rail">
          <NodePalette />
          <div className="history-controls">
            <button type="button" onClick={undo} disabled={!canUndo}>↶ 撤销</button>
            <button type="button" onClick={redo} disabled={!canRedo}>↷ 重做</button>
          </div>
          <div className={`run-badge run-${runState.status}`}>
            <span className="run-dot" />
            <div>
              <strong>{STATUS_TEXT[runState.status]}</strong>
              {runState.runId && <small>Run ID：{runState.runId}</small>}
            </div>
          </div>
        </aside>

        <main className="canvas-column">
          {issues.length > 0 && (
            <div className="issue-banner">
              {issues.slice(0, 4).map((issue, index) => (
                <span key={index} className="issue-chip">{issue.message}</span>
              ))}
            </div>
          )}
          <Canvas
            workflow={workflow}
            selectedNodeId={selectedNodeId}
            selectedEdgeId={selectedEdgeId}
            nodeStates={runState.nodeStates}
            onMoveNode={handleMoveNode}
            onSelectNode={(node) => {
              setSelectedNodeId(node?.id ?? null);
              setSelectedEdgeId(null);
            }}
            onSelectEdge={(edge) => {
              setSelectedEdgeId(edge?.id ?? null);
              setSelectedNodeId(null);
            }}
            onConnect={handleConnect}
            onReject={(text) => showToast("error", text)}
            onDropNode={handleDropNode}
          />
          <div className="bottom-panel">
            <LogPanel logs={runState.logs} nodes={workflow.nodes} />
            <OutputPanel
              nodes={workflow.nodes}
              selectedNodeId={selectedNodeId}
              outputs={runState.outputs}
              nodeStates={runState.nodeStates}
              errors={runState.errors}
            />
          </div>
        </main>

        <Inspector
          node={selectedNode}
          edge={selectedEdge}
          onChange={updateNode}
          onDelete={deleteNode}
          onDeleteEdge={deleteEdge}
        />
      </div>

      {toast && <div className={`toast toast-${toast.kind}`}>{toast.text}</div>}
    </div>
  );
}
