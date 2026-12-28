# SlideCraft 开发进度

## 阶段 0：初始化与设计确认

状态：**已实现并通过本地验收，待负责人审阅后合并**。

### 环境检查

| 工具 | 验证结果 |
| --- | --- |
| Python | 3.12.16，由 `uv` 管理的独立 CPython |
| uv | 0.14.0 |
| FastAPI | 0.169.1 |
| LangGraph | 1.3.6 |
| SQLAlchemy | 2.1.10 |
| python-pptx | 1.0.2 |
| Node.js | v24.16.0 |
| npm | 11.16.0 |
| Vue | 3.5.48 |
| Vite | 8.4.6 |
| TypeScript | 6.0.3 |
| Git | 2.54.0.windows.1 |

系统 Python 应用别名无法启动，因此没有用它承担项目运行；后端使用
`backend/.venv`、`backend/.python-version` 与 `backend/uv.lock` 固定运行环境。

### 当前文件范围

- `backend/src/slidecraft_backend/`：应用工厂、配置、路由和健康检查。
- `backend/tests/`：健康接口、根路由和 CORS 测试。
- `backend/.env.example`：DeepSeek 与本地服务配置占位，不含真实密钥。
- `frontend/src/`：最小 Vue 页面、Axios 健康请求、Vue Router 和失败重试状态。
- `docs/ARCHITECTURE.md`：当前结构与后续分层边界。
- `docs/DATA_MODEL_DRAFT.md`：阶段 1 数据模型草案。
- `docs/API_DRAFT.md`：已实现和计划接口清单。

### 实际验证

在 `backend/` 执行：

```text
uv run ruff check .
All checks passed!

uv run ruff format --check .
9 files already formatted

uv run pytest -q
3 passed

uv lock --check
Resolved 65 packages
```

在 `frontend/` 执行：

```text
npm run build
✓ built
```

联调时同时启动 Uvicorn（`127.0.0.1:8000`）和 Vite
（`127.0.0.1:5173`），实际检查结果：

- `GET http://127.0.0.1:8000/api/v1/health` 返回 `200` 和预期 JSON。
- `GET http://127.0.0.1:8000/docs`、`/openapi.json` 返回 `200`。
- `GET http://127.0.0.1:5173/` 返回包含 SlideCraft 标题的页面。
- 通过 Vite 代理请求 `GET http://127.0.0.1:5173/api/v1/health` 返回相同健康数据。

### 本阶段明确未做

- 未发起 DeepSeek 请求；只验证了配置模型和安全占位。
- 未实现任务、大纲、LangGraph 工作流、数据库或 PPTX 渲染。
- 未生成或声称任何模型效果、成功率、性能或简历成果。
- 未创建 `v0.1.0` 标签；合并稳定分支前由负责人验收。

## 下一阶段：领域模型与持久化

先确认 `DATA_MODEL_DRAFT.md`，再定义 Pydantic 模型、SQLAlchemy 表、状态机和
数据库测试。业务代码继续在功能分支中提交，不直接写入 `main`。
