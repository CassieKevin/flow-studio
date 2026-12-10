import type { NodeType } from "../types";

const PALETTE: Array<{ type: NodeType; icon: string; name: string; desc: string }> = [
  { type: "input", icon: "▣", name: "输入", desc: "本地 JSON 记录数组" },
  { type: "transform", icon: "ƒ", name: "字段变换", desc: "赋值、重命名、丢弃字段" },
  { type: "filter", icon: "◇", name: "条件过滤", desc: "按表达式筛选记录" },
  { type: "aggregate", icon: "Σ", name: "汇总", desc: "分组与 count/sum/avg 等" },
];

export function NodePalette() {
  return (
    <div className="palette">
      <h3>节点工具箱</h3>
      {PALETTE.map((item) => (
        <div
          key={item.type}
          className={`palette-item palette-${item.type}`}
          draggable
          onDragStart={(event) => {
            event.dataTransfer.setData("application/x-flow-node", item.type);
            event.dataTransfer.effectAllowed = "copy";
          }}
        >
          <span className="palette-icon">{item.icon}</span>
          <div>
            <strong>{item.name}</strong>
            <small>{item.desc}</small>
          </div>
        </div>
      ))}
      <p className="palette-tip">拖到画布创建；拖动节点右侧圆点到另一节点左侧圆点完成连线。</p>
    </div>
  );
}
