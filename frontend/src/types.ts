export type NodeType = "input" | "transform" | "filter" | "aggregate";

export type RunNodeState =
  | "pending"
  | "ready"
  | "running"
  | "success"
  | "failed"
  | "skipped";

export interface Position {
  x: number;
  y: number;
}

export interface FlowEdge {
  id: string;
  source: string;
  target: string;
}

export interface Assignment {
  target: string;
  expression: string;
}

export interface RenameRule {
  source: string;
  target: string;
}

export interface AggregateOperation {
  op: "count" | "sum" | "avg" | "min" | "max";
  field?: string;
  alias?: string;
}

export interface NodeParams {
  data?: Array<Record<string, unknown>>;
  assignments?: Assignment[];
  renames?: RenameRule[];
  drop_fields?: string[];
  expression?: string;
  group_by?: string;
  operations?: AggregateOperation[];
}

export interface FlowNode {
  id: string;
  type: NodeType;
  label: string;
  position: Position;
  params: NodeParams;
}

export interface Workflow {
  nodes: FlowNode[]
  edges: FlowEdge[];
}

export interface ValidationIssue {
  code: string;
  message: string;
  node_id?: string | null;
  edge_id?: string | null;
}

export interface ValidationResult {
  valid: boolean;
  issues: ValidationIssue[];
}

export interface RunEvent {
  type:
    | "run_started"
    | "node_state"
    | "node_output"
    | "log"
    | "run_finished"
    | "snapshot"
    | "end";
  run_id: string;
  node_id?: string;
  state?: RunNodeState;
  output?: unknown;
  level?: "info" | "warning" | "error";
  message?: string;
  status?: "pending" | "running" | "success" | "partial" | "failed";
  node_states?: Record<string, RunNodeState>;
  outputs?: Record<string, unknown>;
  errors?: Record<string, string>;
  ts?: number;
}

export interface RunSummary {
  run_id: string;
  status: string;
  node_states: Record<string, RunNodeState>;
  created_at: number;
  finished_at?: number | null;
}

export interface LogEntry {
  nodeId: string;
  level: "info" | "warning" | "error";
  message: string;
  ts: number;
}
