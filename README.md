# flow-studio

可视化自动化流程编排工作台的初始工程。

当前仅包含空白前端和健康检查接口。完整开发需求见 [TASK.md](TASK.md)。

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

## 初始工程验证

```bash
npm --prefix frontend run build
.venv/bin/python -c "from backend.app import app; print(app.title)"
```

依赖锁文件纳入版本管理；虚拟环境、依赖目录、本地数据和密钥不纳入版本管理。
