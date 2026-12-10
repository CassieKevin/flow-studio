from __future__ import annotations

import asyncio
import json
import time
import uuid
from collections import defaultdict
from typing import Any, Dict, List, Optional

from .expressions import ExpressionError, evaluate
from .models import FlowNode, Workflow
from .validation import adjacency, validate_workflow


NODE_STATUSES = ("pending", "ready", "running", "success", "failed", "skipped")


class NodeFailure(Exception):
    pass


def _as_records(value: Any) -> List[Dict[str, Any]]:
    if not isinstance(value, list) or any(not isinstance(item, dict) for item in value):
        raise NodeFailure("上游输出不是记录数组")
    return value


def run_input(node: FlowNode) -> List[Dict[str, Any]]:
    data = node.params.data
    if not isinstance(data, list) or any(not isinstance(item, dict) for item in data):
        raise NodeFailure("输入数据必须是对象数组")
    json.dumps(data)  # 保证结果可 JSON 序列化
    return data


def run_transform(node: FlowNode, records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    output: List[Dict[str, Any]] = []
    for index, record in enumerate(records):
        current = dict(record)
        for rule in node.params.renames:
            if rule.source in current:
                current[rule.target] = current.pop(rule.source)
        for field in node.params.drop_fields:
            current.pop(field, None)
        for assignment in node.params.assignments:
            try:
                current[assignment.target] = evaluate(assignment.expression, current)
            except ExpressionError as exc:
                raise NodeFailure("记录 #%d 字段 %s 计算失败: %s" % (index, assignment.target, exc))
        output.append(current)
    return output


def run_filter(node: FlowNode, records: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    expression = node.params.expression or ""
    output: List[Dict[str, Any]] = []
    for index, record in enumerate(records):
        try:
            matched = evaluate(expression, record)
        except ExpressionError as exc:
            raise NodeFailure("记录 #%d 条件计算失败: %s" % (index, exc))
        if matched:
            output.append(record)
    return output

def _numeric(value: Any, field: str) -> float:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise NodeFailure("字段 %s 不是数值: %r" % (field, value))
    return float(value)


def _aggregate_group(records: List[Dict[str, Any]], operations: List[Any]) -> Dict[str, Any]:
    result: Dict[str, Any] = {}
    for operation in operations:
        alias = operation.alias or (operation.op if operation.op == "count" else "%s_%s" % (operation.op, operation.field))
        if operation.op == "count":
            result[alias] = len(records)
            continue
        field = operation.field or ""
        if not records:
            result[alias] = None
            continue
        values = [_numeric(record.get(field), field) for record in records]
        if operation.op == "sum":
            result[alias] = sum(values)
        elif operation.op == "avg":
            result[alias] = sum(values) / len(values)
        elif operation.op == "min":
            result[alias] = min(values)
        elif operation.op == "max":
            result[alias] = max(values)
    return result


def run_aggregate(node: FlowNode, inputs: List[List[Dict[str, Any]]]) -> List[Dict[str, Any]]:
    records: List[Dict[str, Any]] = [record for batch in inputs for record in batch]
    operations = node.params.operations
    group_by = node.params.group_by
    if not group_by:
        return [_aggregate_group(records, operations)]
    groups: Dict[Any, List[Dict[str, Any]]] = defaultdict(list)
    for record in records:
        groups[record.get(group_by)].append(record)
    output: List[Dict[str, Any]] = []
    for key, grouped in sorted(groups.items(), key=lambda item: str(item[0])):
        row = {group_by: key}
        row.update(_aggregate_group(grouped, operations))
        output.append(row)
    return output


class RunStore:
    def __init__(self, history_limit: int = 50) -> None:
        self._runs: Dict[str, "RunContext"] = {}
        self._history_limit = history_limit
        self._background_tasks: set = set()

    def create(self, workflow: Workflow) -> "RunContext":
        run_id = uuid.uuid4().hex[:12]
        context = RunContext(run_id, workflow)
        self._runs[run_id] = context
        if len(self._runs) > self._history_limit:
            oldest = sorted(self._runs.values(), key=lambda item: item.created_at)[0]
            self._runs.pop(oldest.run_id, None)
        return context

    def get(self, run_id: str) -> Optional["RunContext"]:
        return self._runs.get(run_id)

    def list_summaries(self) -> List[Dict[str, Any]]:
        return [
            {
                "run_id": context.run_id,
                "status": context.status,
                "node_states": dict(context.node_states),
                "created_at": context.created_at,
                "finished_at": context.finished_at,
            }
            for context in sorted(self._runs.values(), key=lambda item: item.created_at, reverse=True)
        ]


class RunContext:
    def __init__(self, run_id: str, workflow: Workflow) -> None:
        self.run_id = run_id
        self.workflow = workflow
        self.created_at = time.time()
        self.finished_at: Optional[float] = None
        self.status = "pending"
        self.node_states: Dict[str, str] = {node.id: "pending" for node in workflow.nodes}
        self.outputs: Dict[str, Any] = {}
        self.errors: Dict[str, str] = {}
        self.logs: List[Dict[str, Any]] = []
        self.events: List[Dict[str, Any]] = []
        self._subscribers: List["asyncio.Queue[Dict[str, Any]]"] = []
        self._lock = asyncio.Lock()
        self.running_count = 0
        self.max_parallelism = 0

    async def subscribe(self) -> "asyncio.Queue[Dict[str, Any]]":
        queue: asyncio.Queue[Dict[str, Any]] = asyncio.Queue(maxsize=512)
        async with self._lock:
            self._subscribers.append(queue)
            for event in list(self.events):
                queue.put_nowait(event)
            if self.status in ("success", "partial", "failed"):
                queue.put_nowait({"type": "end", "run_id": self.run_id})
        return queue

    def unsubscribe(self, queue: "asyncio.Queue[Dict[str, Any]]") -> None:
        self._subscribers = [item for item in self._subscribers if item is not queue]

    def emit(self, event: Dict[str, Any]) -> None:
        event.setdefault("run_id", self.run_id)
        self.events.append(event)
        if event.get("type") == "log":
            self.logs.append(
                {
                    "node_id": event.get("node_id"),
                    "level": event.get("level", "info"),
                    "message": event.get("message", ""),
                    "ts": event.get("ts", time.time()),
                }
            )
        for queue in list(self._subscribers):
            try:
                queue.put_nowait(event)
            except asyncio.QueueFull:
                pass

    def log(self, node_id: str, message: str, level: str = "info") -> None:
        self.emit({"type": "log", "node_id": node_id, "level": level, "message": message, "ts": time.time()})

    def set_state(self, node_id: str, state: str) -> None:
        self.node_states[node_id] = state
        self.emit({"type": "node_state", "node_id": node_id, "state": state, "ts": time.time()})

    def finish(self, status: str) -> None:
        self.status = status
        self.finished_at = time.time()
        self.emit(
            {
                "type": "run_finished",
                "status": status,
                "node_states": dict(self.node_states),
                "outputs": dict(self.outputs),
                "errors": dict(self.errors),
                "ts": self.finished_at,
            }
        )
        for queue in list(self._subscribers):
            queue.put_nowait({"type": "end", "run_id": self.run_id})


async def execute(store: RunStore, workflow: Workflow) -> RunContext:
    result = validate_workflow(workflow)
    if not result.valid:
        raise ValueError(result)
    context = store.create(workflow)
    task = asyncio.create_task(_run(context))
    store._background_tasks.add(task)
    task.add_done_callback(store._background_tasks.discard)
    return context


async def _run(context: RunContext) -> None:
    workflow = context.workflow
    nodes = {node.id: node for node in workflow.nodes}
    incoming, outgoing = adjacency(workflow)
    context.status = "running"
    context.emit({"type": "run_started", "ts": context.created_at})

    remaining_upstream: Dict[str, set] = {
        node_id: set(incoming[node_id]) for node_id in nodes
    }
    pending = set(nodes)
    ready: "asyncio.Queue[str]" = asyncio.Queue()
    started: set = set()

    def enqueue_ready() -> None:
        for node_id in list(pending):
            if node_id not in started and not remaining_upstream[node_id]:
                started.add(node_id)
                context.set_state(node_id, "ready")
                ready.put_nowait(node_id)

    enqueue_ready()
    tasks: Dict["asyncio.Task[None]", str] = {}
    while pending or tasks:
        while not ready.empty():
            node_id = ready.get_nowait()
            if node_id in pending:
                task = asyncio.create_task(_execute_node(context, nodes[node_id], incoming[node_id]))
                tasks[task] = node_id
        if not tasks:
            break
        done, _ = await asyncio.wait(tasks.keys(), return_when=asyncio.FIRST_COMPLETED)
        for finished_task in done:
            finished_id = tasks.pop(finished_task)
            try:
                finished_task.result()
            except Exception as exc:  # 兜底：节点内未捕获异常也不能中断其他分支
                context.errors.setdefault(
                    finished_id,
                    "调度器捕获未处理异常: %s: %s" % (type(exc).__name__, exc),
                )
                if context.node_states.get(finished_id) == "running":
                    context.set_state(finished_id, "failed")
                context.log(finished_id, str(exc), level="error")
            pending.discard(finished_id)
            for downstream in outgoing[finished_id]:
                remaining_upstream[downstream].discard(finished_id)
        enqueue_ready()

    failed = [node_id for node_id, state in context.node_states.items() if state == "failed"]
    skipped = [node_id for node_id, state in context.node_states.items() if state == "skipped"]
    if failed:
        context.finish("failed" if not skipped or len(failed) + len(skipped) == len(nodes) else "partial")
    else:
        context.finish("success")


async def _execute_node(context: RunContext, node: FlowNode, upstream_ids: List[str]) -> None:
    # 任一上游失败或跳过 => 跳过本节点及其下游
    blocked = [upstream for upstream in upstream_ids if context.node_states[upstream] in ("failed", "skipped")]
    if blocked:
        context.set_state(node.id, "skipped")
        context.log(node.id, "上游 %s 未成功，节点跳过" % ", ".join(blocked), level="warning")
        return

    context.set_state(node.id, "running")
    context.log(node.id, "开始执行 %s 节点" % node.type)
    context.running_count += 1
    context.max_parallelism = max(context.max_parallelism, context.running_count)
    try:
        await asyncio.sleep(0.05)  # 让并行分支与 SSE 状态变化可被观察
        try:
            if node.type == "input":
                output = await asyncio.to_thread(run_input, node)
            elif node.type == "transform":
                output = await asyncio.to_thread(run_transform, node, _as_records(context.outputs[upstream_ids[0]]))
            elif node.type == "filter":
                output = await asyncio.to_thread(run_filter, node, _as_records(context.outputs[upstream_ids[0]]))
            else:
                inputs = [_as_records(context.outputs[upstream]) for upstream in upstream_ids]
                output = await asyncio.to_thread(run_aggregate, node, inputs)
        except NodeFailure as exc:
            context.errors[node.id] = str(exc)
            context.set_state(node.id, "failed")
            context.log(node.id, str(exc), level="error")
            return
        except Exception as exc:  # 防御性兜底，保证独立分支不受影响
            message = "%s: %s" % (type(exc).__name__, exc)
            context.errors[node.id] = message
            context.set_state(node.id, "failed")
            context.log(node.id, message, level="error")
            return

        context.outputs[node.id] = output
        context.set_state(node.id, "success")
        context.emit({"type": "node_output", "node_id": node.id, "output": output, "ts": time.time()})
        context.log(node.id, "执行成功，输出 %d 条记录" % len(output))
    finally:
        context.running_count -= 1
