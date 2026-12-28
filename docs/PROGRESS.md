# SlideCraft 开发进度

## 阶段 0：初始化与设计确认

状态：**已实现、通过验收并合并到 `main`；里程碑标签 `v0.1.0`**。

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

## 阶段 1：领域模型与持久化

状态：**已实现、通过验证并合并到 `main`**。

### 已实现

- Pydantic v2 模型：生成需求、任务、演示文稿、页面和文件产物。
- 布局枚举只允许 `TITLE`、`BULLET_LIST`、`TWO_COLUMN`、`IMAGE_TEXT`、`CHART`。
- 显式任务状态机：只允许合法跳转，终态不可再次跳转。
- SQLAlchemy 2.x 四张表、关系、外键、唯一约束和检查约束。
- `Database` 管理 SQLite 引擎、会话、事务回滚与释放。
- `TaskService` 支持创建、读取、状态转换、失败摘要和启动时中断恢复。
- FastAPI 生命周期在应用启动时自动建表。
- UTC 时间在 SQLite 读写边界保持时区语义。

### 实际验证

```text
uv run ruff check .
All checks passed!

uv run ruff format --check .
21 files already formatted

uv run pytest -q
42 passed
```

测试包含：

- 每种合法的任务状态跳转。
- 非法跳转和终态跳转被拒绝，数据库记录保持不变。
- 任务创建后关闭并重新打开 SQLite 文件仍可读取。
- 开始时间、结束时间、失败摘要和缺失任务错误。
- 服务启动只中断真正处于运行状态的任务。
- Pydantic 非法页数、文本清理和未注册布局拒绝。
- 四张表关系、JSON 字段、页面顺序、SQLite 外键和重复页索引。

另用真实 Uvicorn 启动应用，确认：

- 启动日志显示应用生命周期完成。
- 当前目录生成被 Git 忽略的 `slidecraft.db`，大小 57,344 字节。
- `GET /api/v1/health` 仍返回 `200`。

### 明确未做

- 没有新增任务 HTTP 接口；任务能力目前只存在于 Service 层。
- 没有实现 DeepSeek 调用、LangGraph 工作流、PPTX 渲染或页面编辑。
- `create_all` 只用于当前结构初始化；尚未引入数据库迁移工具。

## 阶段 2：模型 Provider 与大纲

状态：**已实现、通过离线与真实最小调用验证并合并到 `main`；里程碑标签
`v0.2.0`**。

### 已实现

- `LLMProvider` 统一异步协议，以 Pydantic 模型作为结构化输出契约。
- `DeepSeekProvider`：直接 HTTP 调用、JSON Output、JSON Schema 提示、超时与错误映射。
- `FakeProvider`：支持 1—50 页离线确定性大纲及非法载荷注入。
- `PresentationOutline` 与 `OutlineSlide`：顺序页码、允许布局、必填文本与列表约束。
- `OutlineService`：校验页数，并用原始请求的受众和目标覆盖模型返回字段。
- `POST /api/v1/outlines`：经 Pydantic 校验的结构化大纲预览。
- 统一 API 错误包络；上游错误正文和密钥不会返回客户端。
- `.env.example` 增加 Provider、模型地址、模型名和超时配置。

### 实际验证

离线自动化测试：

```text
uv run pytest -q
64 passed
```

其中使用 `httpx.MockTransport` 检查：

- DeepSeek URL、模型、JSON 模式、system schema 与 Authorization 头。
- 缺少 Key、超时、连接失败、HTTP 429、非法 JSON 和非法 Schema。
- 离线生成、页数错误、非连续页码、未知布局、额外字段和权威请求字段保护。
- FastAPI 依赖覆盖、422/502/503 响应和稳定错误包络。

真实 DeepSeek 最小调用（3 页）只输出了脱敏摘要：

```text
REAL_DEEPSEEK_OK slides=3 layouts=TITLE,BULLET_LIST,BULLET_LIST
```

真实密钥存在于当前进程环境变量，未输出、未复制、未写入仓库；临时验证脚本在
调用完成后已删除。

### 明确未做

- `/api/v1/outlines` 不持久化任务，也不触发后续逐页规划。
- 尚无 Schema 自动修复循环；非法响应当前返回 `LLM_INVALID_RESPONSE`。
- 未实现 LangGraph、页面内容规划或 PPTX 渲染。

## 阶段 3：LangGraph 工作流

状态：**已实现并通过离线与真实最小调用验证，合并到 `main`；里程碑标签
`v0.3.0`**。

### 已实现

- `SlidePlanningWorkflow`：单个 LangGraph `StateGraph`。
- 四个节点：`plan_slides`、`validate_slides`、`repair_slides`、`finalize`。
- 条件边只在预算允许且存在校验错误时进入修复。
- 修复预算只允许 0 或 1；每次修复进入节点即计数，Provider 失败也消耗预算。
- `SlidePlan` 五种布局判别联合、布局必填字段、图表维度一致性与顺序页码校验。
- 语义校验要求页数、页码、标题、布局与用户确认的大纲一致。
- Provider 输出错误可触发一次修复；超时、限流、连接错误直接安全终止。
- `SlidePlanningResult` 明确区分 `READY`/`FAILED`、错误、调用尝试和可渲染计划。
- 详细说明见 `docs/WORKFLOW.md`。

### 实际验证

```text
uv run ruff check .
All checks passed!

uv run ruff format --check .
41 files already formatted

uv run pytest -q
77 passed
```

真实 DeepSeek 页面规划只输出脱敏摘要：

```text
REAL_WORKFLOW_OK status=READY repair_attempts=0 layouts=TITLE,BULLET_LIST,CHART
```

临时验证脚本在完成后已删除，真实密钥没有进入仓库或输出。

### 明确未做

- 尚无“确认大纲”HTTP 接口或后台任务执行器；图目前通过服务层调用。
- 图结果尚未写回 `slides` 表；阶段 5 将完成 API、后台运行和持久化编排。
- 尚未实现 PPTX 渲染与布局溢出检查。

## 阶段 4：PPTX 渲染

状态：**已实现并通过实际文件生成与重新打开验证，合并到 `main`；里程碑标签
`v1.0.0` 暂不在交付验收前创建**。

### 已实现

- `PresentationRenderer`：16:9 标准 PPTX、主题样式、统一页边距和页码。
- `LayoutRegistry`：分派 `TITLE`、`BULLET_LIST`、`TWO_COLUMN`、`IMAGE_TEXT`、`CHART`。
- `LayoutValidator`：渲染前检查布局注册与标题等必要条件。
- 原生可编辑文本框、圆角面板与柱状图；不把页面导出成图片。
- 统一主题色、字体和元素层级，所有渲染元素保持在页面边界内。
- 输出后从内存重新打开并核对页数。
- `RenderValidationError` 与 `OutputValidationError` 的稳定错误代码。
- 详细说明与限制见 `docs/RENDERING.md`。

### 实际验证

```text
uv run ruff check .
All checks passed!

uv run ruff format --check .
47 files already formatted

uv run pytest -q
86 passed
```

实际生成临时 `.pptx` 并由 `python-pptx` 重新打开：

```text
RENDER_CHECK_OK bytes=40588 slides=5 charts=1
```

测试确认所有五种布局可打开、每页标题保持为文本形状、无整页 Picture 冒充、
所有 shape 均在页面内、图表含原生 chart shape，以及损坏/空/页数错误输出被拒绝。

### 明确未做

- 尚未用 Microsoft PowerPoint 或 LibreOffice 做人工视觉检查；自动结论只覆盖
  OOXML 有效性、可编辑对象和基础边界。
- `IMAGE_TEXT` 目前渲染占位描述，未实现上传图片或自动搜图。
- 尚未接入文件落盘、Artifact 数据库记录和下载 API。
- 未创建最终 `v1.0.0` 标签，项目还有任务 API、后台编排、前端与局部重生成等阶段。

## 阶段 5：任务 API 与业务前端

状态：**已实现并完成真实 HTTP 端到端闭环，本地集成验证通过**。

### 已实现

- `POST /api/v1/tasks`：创建任务并后台生成大纲，初始返回 202/QUEUED。
- `GET /api/v1/tasks`：分页任务列表并附带 presentation/artifact 提示。
- `GET /api/v1/tasks/{id}`：状态、错误、结构化大纲与产物关联。
- `POST /api/v1/tasks/{id}/confirm-outline`：确认原始大纲 JSON，后台规划、渲染并保存产物。
- `GET /api/v1/presentations/{id}` 与 `/slides`：读取演示文稿元数据与页面。
- `GET /api/v1/artifacts/{id}/download`：按 UUID 与数据库记录安全下载 PPTX。
- `GenerationOrchestrator`：串联状态机、Provider、LangGraph、渲染、Artifact 和失败记录。
- Vue 工作台：创建表单、任务列表、详情轮询、结构化/JSON 大纲编辑与确认、
  五布局页面预览、Artifact 下载、加载/失败/重试/移动端状态。
- 确认接口请求体已与实际 FastAPI 契约对齐为原始 `PresentationOutline`。

### 实际验证

```text
uv run pytest -q
94 passed

npm run build
✓ built
```

使用 `LLM_PROVIDER=fake` 启动真实 Uvicorn，通过 HTTP 走完整流程：

```json
{
  "status": "COMPLETED",
  "created_status": "QUEUED",
  "confirmed_status": "GENERATING",
  "presentation_status": "READY",
  "slides": 5,
  "layouts": ["TITLE", "BULLET_LIST", "TWO_COLUMN", "IMAGE_TEXT", "CHART"],
  "pptx_bytes": 41295,
  "zip_signature": true
}
```

临时数据库、产物与验收脚本均在验证后删除。

### 明确未做

- BackgroundTasks 是单进程演示级执行，进程重启只会将遗留运行中任务标为
  `INTERRUPTED`，不会自动续跑。
- 浏览器端仅完成 TypeScript 生产构建和静态契约核对，未做人工像素级视觉验收。
- 页面编辑、单页局部重生成和重新导出仍属于下一阶段。

## 独立审查与加固

只读审查代理对阶段 0–4 提出 3 个 P1 实施缺陷和 3 个 P2，已逐项处理：

- **P1 启动恢复**：FastAPI lifespan 现会调用 `mark_running_tasks_interrupted()`；
  新测试真实启动应用并确认 `ANALYZING` 任务转为 `INTERRUPTED`。
- **P1 状态竞争**：`transition_task` 改为带旧状态条件的 UPDATE/CAS；新并发测试用
  两个独立数据库连接和 barrier 同时抢占，确认恰好一个成功、一个冲突。
- **P1 修复误改无错页面**：工作流记录失败页索引，修复后强制恢复未失败页面；
  新测试让修复响应偷改正常图表，最终结果仍保留原内容。
- **P2 文本容量**：渲染前增加各布局字符容量、图表维度与有限数值检查。
- **P2 Provider 错误**：鉴权、余额不足、限流和普通 HTTP 错误拥有不同稳定错误码。
- **P2 大纲修复**：非法 JSON/Schema 或页数错误最多修复一次，两次失败终止。
- 审查指出阶段 0–4 尚未达到 v1，这是正确判断；其中任务 API、后台编排、前端闭环
  已在阶段 5 补上，页面编辑、真实 MySQL/Office 人工验证等仍在后续检查表中保持未完成。

加固后最终自动化结果：

```text
uv run ruff check .
All checks passed!

uv run ruff format --check .
55 files already formatted

uv run pytest -q
103 passed
```

## 阶段 6：编辑与局部重新生成

状态：**后端实现与验证完成，已合并 `main`；浏览器端未提供完整页面编辑表单**。

### 已实现

- `PUT /api/v1/slides/{slide_id}`：完整判别联合页面 JSON 编辑；未知布局、额外字段、
  超容量内容和试图修改已确认 `slide_index`/标题/布局均被拒绝。
- `POST /api/v1/slides/{slide_id}/regenerate`：Provider 只接收目标大纲页和当前内容，
  一次调用重生成目标页；其他页面数据库行逐列保持不变。
- 重新生成使用 compare-and-swap；模型调用期间页面被更新时，旧响应以
  `409 SLIDE_CONFLICT` 拒绝覆盖。
- `POST /api/v1/presentations/{id}/export`：从当前有序页面派生 `SlidePlan`，
  重新渲染为新 PPTX Artifact，并返回安全下载元数据。
- 12 项新增离线 API 测试；总测试数 **115 passed**。

### 已核验与未核验

- 自动化测试重新打开导出文件并检查编辑内容进入 PPTX。
- 未在 Microsoft PowerPoint/LibreOffice 做人工视觉检查。
- 浏览器工作台仍覆盖创建、确认、查看和下载；没有单页可视化编辑/重生成按钮，
  该能力当前通过 REST API 可用，不把后端完成写成前端已完成。
