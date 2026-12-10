from __future__ import annotations

from collections import defaultdict, deque
from typing import Dict, List, Tuple

from .expressions import ExpressionError, validate_expression
from .models import FlowNode, ValidationIssue, ValidationResult, Workflow


_SINGLE_INPUT_TYPES = {"transform", "filter"}
_OP_FIELDS = {"sum", "avg", "min", "max"}


def validate_workflow(workflow: Workflow) -> ValidationResult:
    issues: List[ValidationIssue] = []
    nodes: Dict[str, FlowNode] = {}
    for node in workflow.nodes:
        if node.id in nodes:
            issues.append(ValidationIssue(code="duplicate_node", message="节点 ID 重复: %s" % node.id, node_id=node.id))
        nodes[node.id] = node

    if not workflow.nodes:
        issues.append(ValidationIssue(code="empty_graph", message="流程图至少需要一个节点"))
        return ValidationResult(valid=False, issues=issues)

    incoming: Dict[str, List[str]] = defaultdict(list)
    outgoing: Dict[str, List[str]] = defaultdict(list)
    seen_edges = set()
    for edge in workflow.edges:
        if edge.source == edge.target:
            issues.append(ValidationIssue(code="self_loop", message="节点不能连接自身", edge_id=edge.id, node_id=edge.source))
            continue
        if edge.source not in nodes:
            issues.append(ValidationIssue(code="missing_endpoint", message="连线起点不存在: %s" % edge.source, edge_id=edge.id))
            continue
        if edge.target not in nodes:
            issues.append(ValidationIssue(code="missing_endpoint", message="连线终点不存在: %s" % edge.target, edge_id=edge.id))
            continue
        pair = (edge.source, edge.target)
        if pair in seen_edges:
            issues.append(ValidationIssue(code="duplicate_edge", message="重复连线", edge_id=edge.id))
            continue
        seen_edges.add(pair)
        incoming[edge.target].append(edge.source)
        outgoing[edge.source].append(edge.target)

    # 环检测（Kahn 拓扑排序）
    indegree = {node_id: len(incoming[node_id]) for node_id in nodes}
    queue = deque(node_id for node_id, degree in indegree.items() if degree == 0)
    visited = 0
    while queue:
        current = queue.popleft()
        visited += 1
        for neighbor in outgoing[current]:
            indegree[neighbor] -= 1
            if indegree[neighbor] == 0:
                queue.append(neighbor)
    if visited != len(nodes):
        cyclic = sorted(node_id for node_id, degree in indegree.items() if degree > 0)
        issues.append(ValidationIssue(code="cycle", message="流程图存在成环，环节点: %s" % ", ".join(cyclic)))

    # 节点级别约束
    for node in nodes.values():
        if node.type == "input":
            if incoming[node.id]:
                issues.append(ValidationIssue(code="input_has_incoming", message="输入节点不能有上游连线", node_id=node.id))
        else:
            if not incoming[node.id]:
                issues.append(ValidationIssue(code="missing_upstream", message="%s 节点缺少上游输入" % node.type, node_id=node.id))
        if node.type in _SINGLE_INPUT_TYPES and len(incoming[node.id]) > 1:
            issues.append(ValidationIssue(code="multiple_inputs", message="%s 节点只允许一个上游" % node.type, node_id=node.id))
        if not outgoing[node.id] and node.type == "input" and len(nodes) > 1:
            issues.append(ValidationIssue(code="isolated_node", message="节点没有任何连线", node_id=node.id))
        _validate_params(node, issues)

    return ValidationResult(valid=not issues, issues=issues)


def _validate_params(node: FlowNode, issues: List[ValidationIssue]) -> None:
    params = node.params
    if node.type == "input":
        if not isinstance(params.data, list):
            issues.append(ValidationIssue(code="bad_params", message="输入节点 data 必须是记录数组", node_id=node.id))
            return
        for index, record in enumerate(params.data):
            if not isinstance(record, dict):
                issues.append(ValidationIssue(code="bad_params", message="输入记录 #%d 必须是对象" % index, node_id=node.id))
                break
    elif node.type == "transform":
        if not params.assignments:
            issues.append(ValidationIssue(code="bad_params", message="字段变换至少需要一个赋值表达式", node_id=node.id))
        for assignment in params.assignments:
            try:
                validate_expression(assignment.expression)
            except ExpressionError as exc:
                issues.append(ValidationIssue(code="bad_expression", message=str(exc), node_id=node.id))
    elif node.type == "filter":
        if not params.expression or not params.expression.strip():
            issues.append(ValidationIssue(code="bad_params", message="过滤节点需要条件表达式", node_id=node.id))
        else:
            try:
                validate_expression(params.expression)
            except ExpressionError as exc:
                issues.append(ValidationIssue(code="bad_expression", message=str(exc), node_id=node.id))
    elif node.type == "aggregate":
        if not params.operations:
            issues.append(ValidationIssue(code="bad_params", message="汇总节点至少需要一个统计操作", node_id=node.id))
        for operation in params.operations:
            if operation.op in _OP_FIELDS and not operation.field:
                issues.append(ValidationIssue(code="bad_params", message="%s 操作需要指定字段" % operation.op, node_id=node.id))


def topological_order(workflow: Workflow) -> List[str]:
    """返回拓扑顺序；调用方需先通过 validate_workflow。"""
    incoming: Dict[str, List[str]] = defaultdict(list)
    outgoing: Dict[str, List[str]] = defaultdict(list)
    for edge in workflow.edges:
        incoming[edge.target].append(edge.source)
        outgoing[edge.source].append(edge.target)
    indegree = {node.id: len(incoming[node.id]) for node in workflow.nodes}
    queue = deque(node_id for node_id, degree in indegree.items() if degree == 0)
    order: List[str] = []
    while queue:
        current = queue.popleft()
        order.append(current)
        for neighbor in outgoing[current]:
            indegree[neighbor] -= 1
            if indegree[neighbor] == 0:
                queue.append(neighbor)
    return order


def adjacency(workflow: Workflow) -> Tuple[Dict[str, List[str]], Dict[str, List[str]]]:
    incoming: Dict[str, List[str]] = defaultdict(list)
    outgoing: Dict[str, List[str]] = defaultdict(list)
    for edge in workflow.edges:
        incoming[edge.target].append(edge.source)
        outgoing[edge.source].append(edge.target)
    return incoming, outgoing
