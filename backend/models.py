from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field


NodeType = Literal["input", "transform", "filter", "aggregate"]


class Position(BaseModel):
    x: float
    y: float


class Edge(BaseModel):
    id: str
    source: str
    target: str


class Assignment(BaseModel):
    target: str
    expression: str


class RenameRule(BaseModel):
    source: str
    target: str


class AggregateOperation(BaseModel):
    op: Literal["count", "sum", "avg", "min", "max"]
    field: Optional[str] = None
    alias: Optional[str] = None


class NodeParams(BaseModel):
    # input 节点
    data: Any = None
    # transform 节点
    assignments: List[Assignment] = Field(default_factory=list)
    renames: List[RenameRule] = Field(default_factory=list)
    drop_fields: List[str] = Field(default_factory=list)
    # filter 节点
    expression: Optional[str] = None
    # aggregate 节点
    group_by: Optional[str] = None
    operations: List[AggregateOperation] = Field(default_factory=list)


class FlowNode(BaseModel):
    id: str
    type: NodeType
    label: str
    position: Position
    params: NodeParams = Field(default_factory=NodeParams)


class Workflow(BaseModel):
    nodes: List[FlowNode]
    edges: List[Edge]


class ValidationIssue(BaseModel):
    code: str
    message: str
    node_id: Optional[str] = None
    edge_id: Optional[str] = None


class ValidationResult(BaseModel):
    valid: bool
    issues: List[ValidationIssue] = Field(default_factory=list)


class RunSummary(BaseModel):
    run_id: str
    status: str
    node_states: Dict[str, str]
    created_at: float
    finished_at: Optional[float] = None
