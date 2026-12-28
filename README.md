# 智能 PPT 制作 Agent

这是一个面向个人学习与求职展示的轻量级 AI 应用项目。项目采用 Python 后端、Vue3 前端和 LangGraph 工作流，目标是将用户的 PPT 需求转化为结构化页面方案，再通过确定性渲染代码生成可编辑的 `.pptx` 文件。

## 文档入口

- `PROJECT_SPEC.md`：产品范围、技术方案、数据模型、接口、验收标准。
- `GIT_WORKFLOW.md`：Git 新手协作与安全规范。
- `AGENTS.md`：Codex 在本仓库中的长期工作约束。
- `docs/IMPLEMENTATION_PLAN.md`：开发阶段和阶段验收。
- `docs/LEARNING_GUIDE.md`：项目负责人需要理解的核心知识。
- `docs/RESUME_NOTES.md`：项目完成后如何真实提炼简历内容。

## 推荐启动方式

1. 将整个目录复制到你准备好的独立项目空间。
2. 使用 Codex 打开项目根目录。
3. 先让 Codex 阅读 `AGENTS.md`、`PROJECT_SPEC.md` 和 `GIT_WORKFLOW.md`。
4. 发送 `CODEX_FIRST_MESSAGE.md` 中的初始化指令。
5. 先完成环境检查、Git 初始化和文档确认，不要直接生成全部代码。

## 重要边界

- 本项目第一版不做联网研究、RAG、多 Agent 协作、在线幻灯片编辑器、账号/付费体系。
- LLM 负责内容与页面规划；Python 负责校验、布局和 PPTX 渲染。
- 任何简历成果必须以实际实现、测试和可展示证据为准。

## 当前实现状态

项目已完成阶段 0–6 的后端闭环：从任务创建、大纲确认、页面规划到渲染下载，
以及单页编辑、局部重新生成和重新导出均已实现。当前已有：

- `backend/`：FastAPI、Pydantic Settings、CORS、健康检查与基础测试。
- `backend/src/slidecraft_backend/domain/`：Pydantic 模型、布局枚举和任务状态机。
- `backend/src/slidecraft_backend/persistence/`：SQLAlchemy 表结构、SQLite 会话与外键约束。
- `backend/src/slidecraft_backend/services/`：任务创建、读取、状态转换和中断标记。
- `backend/src/slidecraft_backend/providers/`：DeepSeek 与离线 Fake Provider。
- `POST /api/v1/outlines`：经 Pydantic 校验的结构化大纲预览。
- `backend/src/slidecraft_backend/workflows/`：确认大纲后的页面规划、校验与一次修复。
- `backend/src/slidecraft_backend/rendering/`：布局注册、主题、边界校验与可编辑 PPTX。
- `backend/src/slidecraft_backend/api/routes/`：任务、确认大纲、演示文稿、页面和下载接口。
- `frontend/`：Vue 3、TypeScript、Vite、Vue Router、Axios、Element Plus。
- DeepSeek 真实大纲与页面规划最小调用验证。
- 数据模型、API、Provider、工作流与渲染文档；浏览器端单页编辑和最终视觉验收尚未实现。

详细进度和验证结果见 [`docs/PROGRESS.md`](docs/PROGRESS.md)。

## 本地启动

后端使用 `uv` 管理 Python 3.12、虚拟环境和锁文件：

```powershell
cd backend
uv sync
uv run uvicorn slidecraft_backend.main:app --reload
```

前端在另一个终端启动：

```powershell
cd frontend
npm install
npm run dev
```

浏览器访问 `http://127.0.0.1:5173`，API 文档位于
`http://127.0.0.1:8000/docs`。

## 测试与构建

```powershell
cd backend
uv run pytest
uv run ruff check .

cd ..\frontend
npm run build
```

DeepSeek 配置方式见 [`backend/.env.example`](backend/.env.example)。复制为
`backend/.env` 后填写本地密钥即可；`.env` 已被 Git 忽略，不得提交。
