from __future__ import annotations

import asyncio
import json
from typing import Dict

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse

from .executor import RunStore, execute
from .models import ValidationResult, Workflow
from .samples import SAMPLES, get_sample
from .validation import validate_workflow


app = FastAPI(title="Flow Studio")
store = RunStore()


@app.get("/api/health")
def health() -> Dict[str, str]:
    return {"status": "ok", "stage": "ready"}


@app.get("/api/samples")
def list_samples() -> Dict[str, list]:
    return {
        "samples": [
            {"name": "normal", "label": "正常示例：并行分支与汇合汇总"},
            {"name": "error", "label": "错误示例：节点失败与失败隔离"},
        ]
    }


@app.get("/api/samples/{name}")
def sample_detail(name: str) -> dict:
    if name not in SAMPLES:
        raise HTTPException(status_code=404, detail="示例不存在")
    return SAMPLES[name]


@app.post("/api/workflows/validate", response_model=ValidationResult)
def validate(workflow: Workflow) -> ValidationResult:
    return validate_workflow(workflow)


@app.post("/api/runs")
async def create_run(workflow: Workflow) -> dict:
    result = validate_workflow(workflow)
    if not result.valid:
        raise HTTPException(status_code=422, detail=result.model_dump())
    context = await execute(store, workflow)
    return {"run_id": context.run_id, "status": context.status, "created_at": context.created_at}


@app.get("/api/runs")
def list_runs() -> dict:
    return {"runs": store.list_summaries()}


@app.get("/api/runs/{run_id}")
def get_run(run_id: str) -> dict:
    context = store.get(run_id)
    if context is None:
        raise HTTPException(status_code=404, detail="运行不存在")
    return {
        "run_id": context.run_id,
        "status": context.status,
        "created_at": context.created_at,
        "finished_at": context.finished_at,
        "node_states": context.node_states,
        "outputs": context.outputs,
        "errors": context.errors,
        "logs": context.logs,
    }


@app.get("/api/runs/{run_id}/events")
async def run_events(run_id: str, request: Request) -> StreamingResponse:
    context = store.get(run_id)
    if context is None:
        raise HTTPException(status_code=404, detail="运行不存在")

    async def event_stream():
        queue = await context.subscribe()
        disconnected = False
        try:
            while True:
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=1.0)
                except asyncio.TimeoutError:
                    if disconnected or await request.is_disconnected():
                        break
                    yield ": keepalive\n\n"
                    continue
                if disconnected:
                    break
                payload = json.dumps(event, ensure_ascii=False, default=str)
                yield "data: %s\n\n" % payload
                if event.get("type") == "end":
                    break
        finally:
            context.unsubscribe(queue)

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
