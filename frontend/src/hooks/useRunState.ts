import { useCallback, useEffect, useRef, useState } from "react";
import { createRun, openRunEvents } from "../lib/api";
import type { LogEntry, RunEvent, RunNodeState, Workflow } from "../types";

interface RunState {
  runId: string | null;
  status: "idle" | "running" | "success" | "partial" | "failed";
  nodeStates: Record<string, RunNodeState>;
  outputs: Record<string, unknown>;
  errors: Record<string, string>;
  logs: LogEntry[];
}

const INITIAL_STATE: RunState = {
  runId: null,
  status: "idle",
  nodeStates: {},
  outputs: {},
  errors: {},
  logs: [],
};

export function useRunState(workflow: Workflow) {
  const [state, setState] = useState<RunState>(INITIAL_STATE);
  const sourceRef = useRef<EventSource | null>(null);
  const activeRunRef = useRef<string | null>(null);

  const closeSource = useCallback(() => {
    sourceRef.current?.close();
    sourceRef.current = null;
  }, []);

  const reset = useCallback(() => {
    closeSource();
    activeRunRef.current = null;
    setState(INITIAL_STATE);
  }, [closeSource]);

  const start = useCallback(
    async (currentWorkflow: Workflow) => {
      closeSource()
      const created = await createRun(currentWorkflow);
      // 仅最新一次运行有权写入界面状态
      activeRunRef.current = created.run_id;
      setState({
        runId: created.run_id,
        status: "running",
        nodeStates: Object.fromEntries(currentWorkflow.nodes.map((node) => [node.id, "pending"])),
        outputs: {},
        errors: {},
        logs: [],
      });

      const source = openRunEvents(created.run_id, (event: RunEvent) => {
        // 旧运行迟到事件直接丢弃，不能覆盖当前运行
        if (event.run_id !== activeRunRef.current) {
          return;
        }
        setState((previous) => {
          if (event.type === "node_state" && event.node_id && event.state) {
            return {
              ...previous,
              nodeStates: { ...previous.nodeStates, [event.node_id]: event.state },
            };
          }
          if (event.type === "node_output" && event.node_id) {
            return {
              ...previous,
              outputs: { ...previous.outputs, [event.node_id]: event.output },
            };
          }
          if (event.type === "log" && event.node_id !== undefined && event.message) {
            const entry: LogEntry = {
              nodeId: event.node_id,
              level: event.level ?? "info",
              message: event.message,
              ts: event.ts ?? Date.now() / 1000,
            };
            return { ...previous, logs: [...previous.logs.slice(-199), entry] };
          }
          if (event.type === "snapshot") {
            return {
              ...previous,
              status: event.status === "running" ? "running" : previous.status,
              nodeStates: { ...event.node_states } as Record<string, RunNodeState>,
              outputs: { ...(event.outputs ?? {}) },
              errors: { ...(event.errors ?? {}) },
            };
          }
          if (event.type === "run_finished") {
            return {
              ...previous,
              status: (event.status as RunState["status"]) ?? "failed",
              nodeStates: { ...(event.node_states ?? previous.nodeStates) },
              outputs: { ...(event.outputs ?? previous.outputs) },
              errors: { ...(event.errors ?? previous.errors) },
            };
          }
          if (event.type === "end") {
            source.close();
            if (sourceRef.current === source) {
              sourceRef.current = null;
            }
          }
          return previous;
        });
      });
      sourceRef.current = source;
    },
    [closeSource],
  );

  const structureSignature = workflow.nodes.map((node) => node.id).join(",") + "|" + workflow.edges.length;
  const signatureRef = useRef(structureSignature);
  useEffect(() => {
    if (signatureRef.current !== structureSignature) {
      signatureRef.current = structureSignature;
      reset();
    }
  }, [structureSignature, reset]);
  useEffect(() => closeSource, [closeSource]);

  return { state, start, reset };
}
