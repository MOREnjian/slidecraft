# PROJECT_SPEC — 智能 PPT 制作 Agent

- 项目代号：SlideCraft
- 项目类型：LLM 驱动的 PPT 自动生成 Web 应用
- 目标：构建一条可运行、可解释、可测试的端到端流程
- 项目负责人：用户
- 主要编码协作者：OpenAI Codex

---

## 1. 项目目标与成功定义

用户在 Web 页面填写主题、受众、目的、页数和视觉风格后，系统能够：

1. 创建一个生成任务并持久化任务状态。
2. 调用 LLM 生成结构化大纲。
3. 将大纲转换为逐页结构化内容与布局计划。
4. 通过 Python 渲染模块生成可编辑的 `.pptx` 文件。
5. 执行基本内容与版面检查。
6. 在前端展示任务状态、大纲和页面内容。
7. 允许用户修改单页内容并重新生成该页或重新渲染整份文件。
8. 提供 PPTX 下载。

项目重点是 Agent 工作流、结构化输出、工具边界、状态管理和确定性文档生成，不以生成结果达到专业设计师水准为目标。

### 1.1 第一版成功标准

- 在配置有效模型 API Key 后，能够完成至少 8 页的完整生成任务。
- 至少支持 5 种页面布局。
- 生成的 PPTX 能被 Microsoft PowerPoint 或 LibreOffice 打开。
- 页面内容可编辑，不是将整页导出成一张图片。
- 任务状态在刷新页面后仍可查询。
- 能编辑指定页面并重新导出，不影响其他页面的内容数据。
- 关键业务逻辑有自动化测试。
- 项目可按 README 在另一台开发环境中启动。

---

## 2. 范围控制

### 2.1 必须实现（P0）

- 用户需求表单。
- LLM API 接入，支持 OpenAI-compatible API 配置。
- Pydantic 结构化数据模型。
- LangGraph 单工作流。
- 大纲生成与确认。
- 页面内容和布局规划。
- PPTX 渲染。
- 基础布局/内容校验。
- 任务状态持久化。
- 页面内容查看、修改和局部重新生成。
- PPTX 下载。
- Vue3 独立前端。
- API 与核心服务测试。
- README、架构文档、接口文档和 Git 管理。

### 2.2 明确不做（第一版）

- 多 Agent 自主协作。
- 联网搜索、网页抓取和 RAG。
- 用户注册、登录、权限、付费。
- 多租户和多人协作。
- 云端对象存储。
- 在线编辑 PPT 的完整画布。
- AI 图片生成服务。
- 自动寻找并下载网络图片。
- Celery、RabbitMQ、Kafka 等任务队列。
- 微服务拆分。
- 复杂主题市场和动画系统。

如果 Codex 认为某项“不做”功能是实现 P0 的必要条件，必须先解释原因并等待负责人确认。

---

## 3. 技术选型

### 3.1 后端

- Python：使用当前稳定且与依赖兼容的版本，建议 Python 3.11 或 3.12。
- FastAPI：HTTP API。
- Pydantic v2：请求、响应和 LLM 输出结构校验。
- LangGraph：单工作流状态图。
- 模型接口：OpenAI-compatible Chat Completions 或官方 SDK 的兼容调用方式；优先封装统一 Provider Adapter。
- python-pptx：生成可编辑 PowerPoint。
- SQLite：保存任务、演示文稿元数据和页面结构。
- SQLAlchemy 2.x：SQLite 数据访问；如为降低复杂度选择 SQLModel，必须说明理由并统一使用，不得混用。
- pytest：测试。
- Ruff：格式与静态检查。

### 3.2 前端

- Vue 3
- TypeScript
- Vite
- Vue Router
- Pinia（只在确有共享状态时使用）
- Axios
- Element Plus

### 3.3 工程约束

- 前后端分离，前端通过 REST API 与后端通信。
- 不引入第二套后端框架。
- 不为“技术栈丰富”而增加 Redis、MySQL、消息队列。
- 模型 API Key 只能保存在后端环境变量，不得发送给浏览器。
- 依赖版本由 Codex 在初始化时选取兼容稳定版本并锁定；写入锁文件和依赖清单。
- 任何新增依赖都要说明用途。

---

## 4. 系统架构

### 4.1 逻辑分层

**Vue3 前端**
- 需求创建页面。
- 任务列表/任务详情。
- 大纲确认与编辑。
- 页面内容编辑。
- 生成进度与错误展示。
- PPTX 下载。

**FastAPI**
- API 路由与参数校验。
- 任务创建和查询。
- 任务执行触发。
- 任务状态与文件访问。
- 统一异常响应。

**Application / Service**
- PresentationService：演示文稿业务。
- GenerationService：组织生成流程。
- TaskService：任务状态与生命周期。
- ExportService：文件导出。

**Agent**
- LangGraph State。
- 需求解析节点。
- 大纲生成节点。
- 页面规划节点。
- 质量检查节点。
- 条件分支和有限次数修正。

**Rendering**
- LayoutRegistry：布局注册表。
- SlideRenderer：按页面类型渲染。
- PresentationRenderer：整份 PPTX 输出。
- LayoutValidator：边界、溢出和必要字段检查。

**Persistence**
- SQLite 保存任务、演示文稿、页面 JSON。
- 文件系统保存生成的 PPTX 和用户上传素材（若第一版实现素材上传）。

### 4.2 推荐流程

`创建任务 → 需求解析 → 生成大纲 → 等待用户确认 → 逐页规划 → 质量检查 → PPTX 渲染 → 导出完成`

大纲确认是一个人工介入点。第一版可先生成大纲并将任务状态设为 `AWAITING_OUTLINE_CONFIRMATION`；用户确认后再启动后续节点。

不要让 LangGraph 工作流在用户等待期间无限挂起。可以将“确认大纲”作为两次 API 调用之间的持久化业务状态；是否使用 LangGraph interrupt/resume 由 Codex评估，但必须保持可恢复、可测试和实现简单。

### 4.3 任务执行方式

第一版不引入 Celery 或消息队列。可使用 FastAPI BackgroundTasks 或受控的应用内后台任务。

必须明确其限制：
- 应用进程重启时，运行中的后台任务可能中断。
- SQLite 中的任务记录必须保留。
- 服务启动时，将遗留的 `RUNNING` 任务标记为 `INTERRUPTED` 或提供可恢复处理，不得永久显示运行中。
- 同一任务不能被重复并发执行。
- 对耗时模型调用设置超时和错误处理。

若 Codex 认为 BackgroundTasks 不适合所选实现，先提出最小替代方案，不得直接引入重量级队列。

---

## 5. 核心数据模型

具体 ORM 设计由 Codex 实现，但字段语义必须保持一致。

### 5.1 GenerationTask

- id：UUID 或不可猜测的任务 ID
- status：任务状态
- input_json：原始需求
- error_message：可供用户理解的错误摘要
- created_at
- updated_at
- started_at
- finished_at

状态建议：
- `QUEUED`
- `ANALYZING`
- `AWAITING_OUTLINE_CONFIRMATION`
- `GENERATING`
- `VALIDATING`
- `EXPORTING`
- `COMPLETED`
- `FAILED`
- `INTERRUPTED`

状态变更必须有明确规则，禁止任意跳转。

### 5.2 Presentation

- id
- task_id
- title
- audience
- purpose
- theme
- slide_count
- status
- created_at
- updated_at

### 5.3 Slide

- id
- presentation_id
- slide_index
- layout_type
- title
- content_json
- validation_status
- validation_messages
- updated_at

页面内容以经过 Pydantic 校验的 JSON 结构保存。不要将模型原始文本直接当作可信数据渲染。

### 5.4 FileArtifact

- id
- presentation_id
- file_path（仅服务端内部使用）
- original_filename
- created_at
- file_size

下载接口必须根据数据库中的文件记录查找文件，不允许接受任意客户端路径，避免路径穿越。

---

## 6. LLM 输出与页面 Schema

LLM 输出必须使用明确的 Pydantic Schema 校验。建议先定义以下模型，再实现工作流。

### 6.1 PresentationOutline

- title：演示文稿标题
- audience：目标受众
- purpose：演示目的
- narrative：整体叙事逻辑
- slides：页面大纲数组

每个页面大纲：
- slide_index
- title
- key_message
- layout_type
- key_points

### 6.2 SlideContent

- slide_index
- layout_type
- title
- subtitle（可选）
- bullets（可选）
- left_column（可选）
- right_column（可选）
- image_placeholder_description（可选）
- chart_title（可选）
- chart_categories（可选）
- chart_series（可选）
- speaker_notes（可选）

不同 layout_type 必须有对应字段约束，不能让所有字段都无条件可空。

### 6.3 支持的布局

第一版至少支持：

1. `TITLE`：标题页。
2. `BULLET_LIST`：标题 + 要点列表。
3. `TWO_COLUMN`：左右双栏。
4. `IMAGE_TEXT`：图片占位/用户上传图片 + 文字。
5. `CHART`：简单柱状图或折线图。

布局渲染由 Python 确定性代码完成。LLM 只能选择允许的布局类型并提供数据，不能输出任意 Python 代码、HTML 或 VBA 供系统执行。

### 6.4 LLM 可靠性

- 优先使用模型提供的 JSON/结构化输出能力。
- 返回内容仍必须经过 Pydantic 校验。
- 校验失败时最多进行有限次数修复（建议 1 次）。
- 记录模型调用失败类别，但日志不得记录 API Key。
- 对超时、限流、余额不足、无效响应提供可理解错误。
- 不要把模型生成的内容直接拼接为 SQL、shell 命令或可执行代码。

---

## 7. Agent 工作流设计

使用单个 LangGraph StateGraph，不使用多 Agent。

建议 State 包含：
- task_id
- user_request
- parsed_requirements
- outline
- slides
- validation_errors
- retry_count
- final_artifact_id
- error

节点职责：

1. `analyze_requirements`：规范化用户需求。
2. `generate_outline`：生成页面大纲。
3. `plan_slides`：生成每页结构化内容。
4. `validate_slides`：检查 Schema、内容完整性和页面约束。
5. `repair_slides`：只修复失败页面，最多一次。
6. `render_presentation`：调用确定性 PPTX 渲染器。
7. `finalize_task`：更新任务状态和产物记录。

条件分支：
- 大纲生成后等待用户确认。
- 页面校验通过则渲染。
- 校验失败且未达到修复次数则修复。
- 修复后仍失败则标记失败或保留可下载的部分结果，并清楚展示错误。
- 不允许无限循环。

Agent 只负责组织步骤和调用工具；PPT 渲染、文件保存、数据库操作由普通 Python 服务完成。

---

## 8. PPTX 渲染要求

- 输出标准 `.pptx`。
- 页面元素必须可编辑。
- 使用统一的页面尺寸、主题色、字体和间距。
- 使用 LayoutRegistry 将布局类型映射到渲染函数。
- 所有文本框、图片和图表必须限制在页面边界内。
- 对文本框进行基础溢出检查；若无法可靠判断实际渲染溢出，必须说明检测局限，不得宣称完全消除溢出。
- 不允许将整页渲染成一张背景图片来冒充可编辑 PPT。
- 图片仅使用用户上传的素材或本地内置示例素材；第一版不做自动联网搜图。
- 图表只支持简单、可验证的数据形式。
- 文件名安全化，防止路径注入。
- 导出后检查文件存在、大小大于零、可被 python-pptx 重新打开。

---

## 9. API 设计

统一前缀：`/api/v1`

### 任务与生成

- `POST /tasks`：创建生成任务并生成大纲。
- `GET /tasks`：任务列表。
- `GET /tasks/{task_id}`：任务详情和状态。
- `POST /tasks/{task_id}/confirm-outline`：确认大纲并启动页面生成。
- `POST /tasks/{task_id}/cancel`：取消尚未完成的任务（若当前执行机制支持安全取消；否则明确返回不支持）。

### 演示文稿与页面

- `GET /presentations/{presentation_id}`：获取演示文稿。
- `GET /presentations/{presentation_id}/slides`：获取页面列表。
- `PUT /slides/{slide_id}`：修改页面结构化内容。
- `POST /slides/{slide_id}/regenerate`：重新生成指定页面。
- `POST /presentations/{presentation_id}/export`：重新导出 PPTX。

### 文件

- `GET /artifacts/{artifact_id}/download`：下载文件。

所有请求和响应必须定义 Pydantic 模型。错误响应统一、明确，不向客户端暴露堆栈或密钥。

---

## 10. 前端页面

必须有独立 Vue3 前端，至少包括：

1. 新建 PPT：输入主题、受众、目的、页数、风格。
2. 任务详情：显示任务状态、错误信息和大纲。
3. 大纲编辑：确认或修改大纲。
4. 页面编辑：查看页面内容，修改文本，选择支持的布局。
5. 重新生成：针对指定页面重新生成。
6. 下载：下载最终 PPTX。
7. 任务列表：查看已有任务。

界面可以简洁，不需要复杂动画和在线幻灯片画布。

必须提供加载态、空状态、失败状态和表单校验。

---

## 11. 文件与安全

- API Key 仅在后端环境变量中。
- 提供 `.env.example`，不提交真实 `.env`。
- `.gitignore` 排除数据库文件、生成 PPT、上传文件、缓存和密钥。
- 下载接口使用 artifact ID，不接受任意路径。
- 限制上传文件类型和大小（若实现上传）。
- 文件名经过安全处理。
- 不执行模型返回的代码。
- 日志不得输出密钥或完整敏感配置。

---

## 12. 测试要求

### 单元测试
- Pydantic Schema 合法与非法数据。
- 布局注册与布局参数校验。
- LayoutValidator 页面边界和必填字段。
- PPTX 渲染器输出文件有效性。
- 任务状态转换规则。

### 服务/API 测试
- 创建任务。
- 查询任务。
- 确认大纲。
- 修改页面。
- 单页重新生成（LLM 使用 Mock）。
- 下载文件。
- 不存在的任务/页面/产物返回正确错误。

### 工作流测试
- 正常路径。
- LLM 返回非法结构。
- LLM 超时或失败。
- 页面校验失败后修复。
- 修复后仍失败。
- 任务执行中服务重启后的状态处理。

测试不能依赖真实付费模型 API。提供可替换的 Fake/Mock Provider。

---

## 13. 可观测性与调试

每个任务记录：
- task_id
- 当前阶段
- 开始/结束时间
- 成功或失败状态
- 错误类别
- 模型调用次数（如可统计）

不要求复杂监控系统。使用结构化日志和任务记录即可。

---

## 14. 交付标准

- 后端、前端可独立启动。
- 配置模型 API Key 后可生成 PPT。
- 无 API Key 时可运行 Mock 演示模式。
- 能创建任务、确认大纲、生成页面、导出文件。
- 至少五种布局有效。
- 页面修改和单页重新生成有效。
- 任务状态刷新后仍可查询。
- 自动化测试通过。
- README 能指导全新环境启动。
- 架构、API、数据模型文档完整。
- Git 历史清晰，所有功能按分支和提交规范管理。

不得伪造性能指标、成功率或模型效果数据。

---

## 15. 项目负责人学习目标

项目负责人需要能解释：
- LLM API 请求和响应。
- Prompt 与结构化输出。
- Pydantic 数据校验。
- LangGraph State、Node、Edge、条件分支。
- FastAPI 路由和依赖注入。
- 后台任务与任务持久化的限制。
- Vue3 组件和响应式状态。
- python-pptx 页面渲染。
- 单元测试与集成测试。

Codex 每完成一个核心模块，应提供简短的原理说明和关键代码位置。
