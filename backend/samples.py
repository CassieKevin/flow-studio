"""可直接加载的正常与错误示例，全部为本地 JSON，无外部依赖。"""
from __future__ import annotations

from .models import Workflow


NORMAL_WORKFLOW = {
    "nodes": [
        {
            "id": "src",
            "type": "input",
            "label": "订单数据",
            "position": {"x": 60, "y": 220},
            "params": {
                "data": [
                    {"order_id": "A001", "category": "book", "amount": 120, "qty": 2},
                    {"order_id": "A002", "category": "tech", "amount": 899, "qty": 1},
                    {"order_id": "A003", "category": "book", "amount": 45, "qty": 1},
                    {"order_id": "A004", "category": "tech", "amount": 1500, "qty": 3},
                    {"order_id": "A005", "category": "home", "amount": 260, "qty": 4}
                ]
            }
        },
        {
            "id": "enrich",
            "type": "transform",
            "label": "计算总价与分级",
            "position": {"x": 340, "y": 120},
            "params": {
                "assignments": [
                    {"target": "total", "expression": "amount * qty"},
                    {"target": "tier", "expression": "'VIP' if amount * qty >= 1000 else 'normal'"}
                ]
            }
        },
        {
            "id": "big_orders",
            "type": "filter",
            "label": "只保留大额订单",
            "position": {"x": 620, "y": 60},
            "params": {"expression": "total >= 1000"}
        },
        {
            "id": "by_category",
            "type": "aggregate",
            "label": "按类目汇总",
            "position": {"x": 900, "y": 60},
            "params": {
                "group_by": "category",
                "operations": [
                    {"op": "count", "alias": "order_count"},
                    {"op": "sum", "field": "total", "alias": "gmv"}
                ]
            }
        },
        {
            "id": "overall",
            "type": "aggregate",
            "label": "全局汇总(汇合)",
            "position": {"x": 900, "y": 300},
            "params": {
                "operations": [
                    {"op": "count", "alias": "total_orders"},
                    {"op": "avg", "field": "total", "alias": "avg_total"},
                    {"op": "max", "field": "total", "alias": "max_total"}
                ]
            }
        }
    ],
    "edges": [
        {"id": "e1", "source": "src", "target": "enrich"},
        {"id": "e2", "source": "enrich", "target": "big_orders"},
        {"id": "e3", "source": "big_orders", "target": "by_category"},
        {"id": "e4", "source": "enrich", "target": "overall"}
    ]
}


ERROR_WORKFLOW = {
    "nodes": [
        {
            "id": "bad_src",
            "type": "input",
            "label": "含脏数据的输入",
            "position": {"x": 60, "y": 200},
            "params": {
                "data": [
                    {"name": "alpha", "score": 90},
                    {"name": "beta", "score": "oops"},
                    {"name": "gamma", "score": 72}
                ]
            }
        },
        {
            "id": "broken_transform",
            "type": "transform",
            "label": "引用不存在的字段",
            "position": {"x": 340, "y": 80},
            "params": {
                "assignments": [
                    {"target": "doubled", "expression": "score * 2"},
                    {"target": "adjusted", "expression": "doubled + missing_field"}
                ]
            }
        },
        {
            "id": "downstream_filter",
            "type": "filter",
            "label": "失败分支下游(应跳过)",
            "position": {"x": 620, "y": 80},
            "params": {"expression": "adjusted > 100"}
        },
        {
            "id": "healthy_transform",
            "type": "transform",
            "label": "独立健康分支",
            "position": {"x": 340, "y": 340},
            "params": {
                "assignments": [
                    {"target": "score_text", "expression": "str(score)"}
                ]
            }
        },
        {
            "id": "healthy_summary",
            "type": "aggregate",
            "label": "健康分支汇总",
            "position": {"x": 620, "y": 340},
            "params": {
                "operations": [
                    {"op": "count", "alias": "record_count"}
                ]
            }
        }
    ],
    "edges": [
        {"id": "ee1", "source": "bad_src", "target": "broken_transform"},
        {"id": "ee2", "source": "broken_transform", "target": "downstream_filter"},
        {"id": "ee3", "source": "bad_src", "target": "healthy_transform"},
        {"id": "ee4", "source": "healthy_transform", "target": "healthy_summary"}
    ]
}


SAMPLES = {"normal": NORMAL_WORKFLOW, "error": ERROR_WORKFLOW}


def get_sample(name: str) -> Workflow:
    return Workflow.model_validate(SAMPLES[name])
