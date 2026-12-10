# flow-studio

本地 JSON 工作流画布：在深色工作台上通过拖放编排输入、字段变换、条件过滤和汇总节点，
由 FastAPI 校验 DAG 并并行执行，通过 SSE 实时回传节点状态、日志与输出。全程仅依赖本机服务。
## 功能

- 画布：节点拖放、端口拉线连接、平移、滚轮/按钮缩放、撤销重做（⌘/Ctrl+Z、⇧⌘Z 重做）
- 连线约束：前端即时拒绝自连、重复连线、成环，以及输入节点作为目标、汇总节点作为起点
- 后端 DAG 校验：拓扑环检测、入度约束、参数与受限表达式语法校验
- 并行调度：互不依赖的分支通过 `asyncio` 并行执行，汇总（汇合）节点等待全部上游完成
- 失败隔离：节点失败后仅其下游标记为 skipped，独立分支继续执行并展示输出
- SSE：事件携带运行 ID，前端只接受当前运行的事件，旧运行迟到事件直接丢弃
- 内置正常/错误两个示例，顶部按钮一键加载，无需任何外部服务

## 目录

- `backend/`：FastAPI 应用、Pydantic 模型、AST 白名单表达式、DAG 校验、异步执行器与 SSE
- `backend/tests/`：标准库 `unittest` 测试，覆盖 DAG 校验、并行调度、失败隔离与 SSE
- `frontend/src/`：React + TypeScript 画布、检查器、运行面板与状态动画

## 环境

- Python 3.9.6，虚拟环境位于根目录 `.venv/`
- Node.js 24.21.0，npm 11.19.0
- 后端：FastAPI、Uvicorn
- 前端：React、TypeScript、Vite
- 前端默认端口：5173；后端默认端口：8000
- 仅监听本机地址，不依赖外部模型或业务服务

## 首次安装

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/requirements.lock.txt
npm --prefix frontend ci
```

## 本地启动

分别在两个终端中，从仓库根目录运行：

```bash
.venv/bin/python -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
```

```bash
npm --prefix frontend run dev -- --host 127.0.0.1 --port 5173 --strictPort
```

浏览器打开 `http://127.0.0.1:5173`。前端通过 Vite 代理访问 `/api`；健康检查为 `/api/health`。

## 验证

```bash
npm --prefix frontend run build
.venv/bin/python -m unittest discover -s backend/tests -v
.venv/bin/python -c "from backend.app import app; print(app.title)"
```
## 主要接口

- `POST /api/workflows/validate`：仅校验，返回问题清单
- `POST /api/runs`：校验通过后创建运行，返回独立 `run_id`
- `GET /api/runs/{run_id}/events`：SSE 事件流（支持晚加入时回放历史事件）
- `GET /api/runs/{run_id}`：运行详情（状态、输出、错误、日志）
- `GET /api/samples/{normal|error}`：内置示例 JSON

依赖锁文件纳入版本管理；虚拟环境、依赖目录、本地数据和密钥不纳入版本管理。
