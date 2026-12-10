import { useEffect, useState } from "react";
import type { AggregateOperation, Assignment, FlowEdge, FlowNode, RenameRule } from "../types";

interface InspectorProps {
  node: FlowNode | null;
  edge: FlowEdge | null;
  onChange: (node: FlowNode) => void;
  onDelete: (nodeId: string) => void;
  onDeleteEdge: (edgeId: string) => void;
}

export function Inspector({ node, edge, onChange, onDelete, onDeleteEdge }: InspectorProps) {
  if (edge && !node) {
    return (
      <aside className="inspector">
        <div className="inspector-head">
          <h3>连线详情</h3>
          <button type="button" className="danger" onClick={() => onDeleteEdge(edge.id)}>
            删除连线
          </button>
        </div>
        <p className="muted">
          {edge.source} → {edge.target}
        </p>
        <p className="hint">按 Delete 键也可以删除选中的连线。</p>
      </aside>
    );
  }
  if (!node) {
    return (
      <aside className="inspector empty">
        <h3>参数编辑</h3>
        <p>选择画布中的节点后在此编辑参数，拖动左侧节点卡片到画布可创建节点。</p>
      </aside>
    );
  }

  const update = (patch: Partial<FlowNode>) => onChange({ ...node, ...patch });
  const updateParams = (patch: Partial<FlowNode["params"]>) =>
    onChange({ ...node, params: { ...node.params, ...patch } });

  return (
    <aside className="inspector">
      <div className="inspector-head">
        <h3>参数编辑</h3>
        <button type="button" className="danger" onClick={() => onDelete(node.id)}>
          删除节点
        </button>
      </div>
      <label className="field">
        <span>节点名称</span>
        <input value={node.label} onChange={(event) => update({ label: event.target.value })} />
      </label>
      <label className="field">
        <span>节点 ID</span>
        <input value={node.id} readOnly />
      </label>
      {node.type === "input" && <InputEditor node={node} updateParams={updateParams} />}
      {node.type === "transform" && <TransformEditor node={node} updateParams={updateParams} />}
      {node.type === "filter" && <FilterEditor node={node} updateParams={updateParams} />}
      {node.type === "aggregate" && <AggregateEditor node={node} updateParams={updateParams} />}
    </aside>
  );
}

type ParamsUpdater = (patch: Partial<FlowNode["params"]>) => void;

function InputEditor({ node, updateParams }: { node: FlowNode; updateParams: ParamsUpdater }) {
  const [text, setText] = useState(() => JSON.stringify(node.params.data ?? [], null, 2));
  const [invalid, setInvalid] = useState(false);
  useEffect(() => {
    setText(JSON.stringify(node.params.data ?? [], null, 2));
    setInvalid(false);
  }, [node.id, node.params.data]);
  return (
    <label className="field column">
      <span>输入数据（对象数组 JSON）</span>
      <textarea
        rows={12}
        className={invalid ? "invalid" : ""}
        value={text}
        onChange={(event) => {
          setText(event.target.value);
          try {
            const parsed = JSON.parse(event.target.value);
            if (Array.isArray(parsed)) {
              updateParams({ data: parsed });
              setInvalid(false);
            } else {
              setInvalid(true);
            }
          } catch {
            setInvalid(true);
          }
        }}
      />
      {invalid && <em className="hint error">JSON 语法有误，修正后才会保存为数组</em>}
    </label>
  );
}

function TransformEditor({ node, updateParams }: { node: FlowNode; updateParams: ParamsUpdater }) {
  const assignments = node.params.assignments ?? [];
  const renames = node.params.renames ?? [];
  const dropFields = node.params.drop_fields ?? [];

  const patchAssignments = (next: Assignment[]) => updateParams({ assignments: next });
  const patchRenames = (next: RenameRule[]) => updateParams({ renames: next });

  return (
    <div className="editor-section">
      <div className="editor-title-row">
        <span>赋值表达式</span>
        <button
          type="button"
          onClick={() => patchAssignments([...assignments, { target: "field", expression: "" }])}
        >
          新增
        </button>
      </div>
      {assignments.map((assignment, index) => (
        <div className="pair-row" key={index}>
          <input
            placeholder="目标字段"
            value={assignment.target}
            onChange={(event) =>
              patchAssignments(assignments.map((item, i) => (i === index ? { ...item, target: event.target.value } : item)))
            }
          />
          <span className="eq">=</span>
          <input
            placeholder="表达式，如 amount * qty"
            value={assignment.expression}
            onChange={(event) =>
              patchAssignments(assignments.map((item, i) => (i === index ? { ...item, expression: event.target.value } : item)))
            }
          />
          <button type="button" className="icon-btn danger" onClick={() => patchAssignments(assignments.filter((_, i) => i !== index))}>
            ×
          </button>
        </div>
      ))}

      <div className="editor-title-row">
        <span>字段重命名</span>
        <button type="button" onClick={() => patchRenames([...renames, { source: "", target: "" }])}>
          新增
        </button>
      </div>
      {renames.map((rule, index) => (
        <div className="pair-row" key={index}>
          <input
            placeholder="原字段"
            value={rule.source}
            onChange={(event) =>
              patchRenames(renames.map((item, i) => (i === index ? { ...item, source: event.target.value } : item)))
            }
          />
          <span className="eq">→</span>
          <input
            placeholder="新字段"
            value={rule.target}
            onChange={(event) =>
              patchRenames(renames.map((item, i) => (i === index ? { ...item, target: event.target.value } : item)))
            }
          />
          <button type="button" className="icon-btn danger" onClick={() => patchRenames(renames.filter((_, i) => i !== index))}>
            ×
          </button>
        </div>
      ))}

      <label className="field column">
        <span>丢弃字段（逗号分隔）</span>
        <input
          value={dropFields.join(", ")}
          onChange={(event) =>
            updateParams({
              drop_fields: event.target.value.split(",").map((item) => item.trim()).filter(Boolean),
            })
          }
        />
      </label>
    </div>
  );
}

function FilterEditor({ node, updateParams }: { node: FlowNode; updateParams: ParamsUpdater }) {
  return (
    <label className="field column">
      <span>过滤条件（对每条记录求值，为真则保留）</span>
      <textarea
        rows={4}
        value={node.params.expression ?? ""}
        placeholder="例如：total >= 1000 and category == 'tech'"
        onChange={(event) => updateParams({ expression: event.target.value })}
      />
      <em className="hint">支持算术、比较、and/or/not、if/else 与 abs、round、len 等白名单函数</em>
    </label>
  );
}

const OP_OPTIONS: Array<AggregateOperation["op"]> = ["count", "sum", "avg", "min", "max"];

function AggregateEditor({ node, updateParams }: { node: FlowNode; updateParams: ParamsUpdater }) {
  const operations = node.params.operations ?? [];
  const patchOperations = (next: AggregateOperation[]) => updateParams({ operations: next });
  return (
    <div className="editor-section">
      <label className="field column">
        <span>分组字段（留空表示全局汇总）</span>
        <input
          value={node.params.group_by ?? ""}
          placeholder="例如 category"
          onChange={(event) => updateParams({ group_by: event.target.value || undefined })}
        />
      </label>
      <div className="editor-title-row">
        <span>统计操作</span>
        <button
          type="button"
          onClick={() => patchOperations([...operations, { op: "sum", field: "", alias: "" }])}
        >
          新增
        </button>
      </div>
      {operations.map((operation, index) => (
        <div className="pair-row wrap" key={index}>
          <select
            value={operation.op}
            onChange={(event) =>
              patchOperations(
                operations.map((item, i) =>
                  i === index ? { ...item, op: event.target.value as AggregateOperation["op"] } : item,
                ),
              )
            }
          >
            {OP_OPTIONS.map((op) => (
              <option key={op} value={op}>
                {op}
              </option>
            ))}
          </select>
          <input
            placeholder="字段（count 可空）"
            value={operation.field ?? ""}
            onChange={(event) =>
              patchOperations(operations.map((item, i) => (i === index ? { ...item, field: event.target.value } : item)))
            }
          />
          <input
            placeholder="输出别名"
            value={operation.alias ?? ""}
            onChange={(event) =>
              patchOperations(operations.map((item, i) => (i === index ? { ...item, alias: event.target.value } : item)))
            }
          />
          <button type="button" className="icon-btn danger" onClick={() => patchOperations(operations.filter((_, i) => i !== index))}>
            ×
          </button>
        </div>
      ))}
    </div>
  );
}
