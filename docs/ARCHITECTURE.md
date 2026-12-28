# SlideCraft 架构

> 状态：阶段 6 后端。本文区分当前实现与后续计划；未标记为当前的内容尚未实现。

## 1. 当前骨架

```text
浏览器
  └─ Vue 3 + TypeScript + Vite（frontend）
       └─ GET /api/v1/health（开发代理到 127.0.0.1:8000）
            └─ FastAPI（backend）
                 └─ Pydantic Settings
```

- `frontend` 只负责界面、状态展示和调用 REST API。
- `backend` 当前只提供根路由、健康检查、CORS 和配置加载。
- 应用启动时通过 SQLAlchemy 在 SQLite 中创建任务、演示文稿、页面和产物四张表。
- `domain` 保存 Pydantic 数据结构、布局枚举和显式任务状态转换表。
- `TaskService` 已支持创建、读取、合法状态转换、失败摘要与运行中任务中断标记。
- `OutlineService` 通过统一 Provider 协议生成并校验结构化大纲。
- `DeepSeekProvider` 使用 JSON Output 与 Pydantic；`FakeProvider` 支持离线确定性测试。
- `POST /api/v1/outlines` 返回经校验的大纲，但不创建任务或写入数据库。
- `SlidePlanningWorkflow` 使用 LangGraph `StateGraph` 完成规划、校验、一次修复和终止。
- `SlidePlan` 用判别联合限定五种布局的必填字段，额外字段一律拒绝。
- `PresentationRenderer` 将 `SlidePlan` 渲染为 16:9、五布局、可重新打开的可编辑 PPTX。
- `LayoutRegistry`、`LayoutValidator` 与 `Theme` 分离布局分派、渲染前校验和样式。
- `GenerationOrchestrator` 串联持久化状态、DeepSeek/Fake、LangGraph、渲染与 Artifact。
- FastAPI 任务接口以 BackgroundTasks 执行模型流程；前端轮询状态并在确认后下载文件。
- `SlideService` 支持受约束单页编辑、只重生成目标页和 CAS 编辑冲突保护。
- `ExportService` 从当前数据库页面重新渲染并保存新 Artifact。
- `.env` 仅由后端读取，API Key 永远不进入浏览器。
- `uv.lock` 与 `package-lock.json` 固定后端、前端依赖解析结果。

## 2. 后续目标分层

```text
Vue 3 页面
  └─ REST API
       └─ FastAPI 路由与 Pydantic 请求/响应
            └─ Application / Service
                 ├─ TaskService
                 ├─ GenerationService
                 ├─ PresentationService
                 └─ ExportService
                      ├─ LangGraph 页面规划（已实现）
                      ├─ LLM Provider Adapter（DeepSeek / Fake）
                      ├─ Pydantic 内容模型与校验
                      ├─ LayoutRegistry + PresentationRenderer（已实现）
                      └─ SQLite / SQLAlchemy 持久化
```

Application、后台任务编排与 Rendering 等模块按实施计划逐阶段加入，尚未提前创建空壳。

## 3. 关键设计决策

### 3.1 模型与渲染分离

LLM 只生成经过 Pydantic 校验的结构化数据，并从句法上允许的布局中选择。
Python 渲染器负责坐标、样式和文件生成，不执行模型返回的代码。

### 3.2 DeepSeek 作为真实 Provider

DeepSeek 配置由后端环境变量注入。阶段 2 已实现统一 Provider 接口：

- `DeepSeekProvider`：真实 HTTP 调用。
- `FakeProvider`：离线测试和演示。

Provider 对非法 JSON/Schema 返回稳定错误；页面规划工作流捕获该输出错误，并在
预算允许时修复一次。超时、限流和连接错误直接终止，不建立无限重试循环。

### 3.3 大纲确认是持久化业务状态

生成大纲后任务进入 `AWAITING_OUTLINE_CONFIRMATION`。用户确认后由下一次请求
触发后续流程，不要求一个 HTTP 请求或图执行长期挂起等待。

### 3.4 本地演示级后台执行

第一版不引入消息队列。任务状态先持久化到 SQLite，再启动应用内后台执行；
服务启动时将遗留的运行中任务标记为 `INTERRUPTED`。该方案不是可靠分布式任务
队列，必须在文档中保留这一限制。

### 3.5 当前数据库边界

- 使用 SQLAlchemy 2.x 声明式映射与 Python 3.12。
- SQLite 连接启用 `PRAGMA foreign_keys=ON`，外键与检查约束由数据库再次验证。
- 时间统一按 UTC 写入；自定义列类型在读取时恢复时区信息。
- 当前通过 `create_all` 建表，版本迁移工具在数据库结构开始演进前再评估引入。
- 任务、确认大纲、演示文稿、页面和 Artifact 下载路由均已接入真实 SQLite。
- 进程重启中断处理由任务状态服务支持；应用内 BackgroundTasks 仍不是消息队列。

## 4. 边界

- 不使用多 Agent、RAG、联网搜索、真实支付、账号或云对象存储。
- 不以整页图片冒充可编辑 PowerPoint。
- 文本坐标和长度检查不等于真实视觉排版测量，验收陈述不得夸大。
