# LangGraph 页面规划工作流

## 1. 范围

阶段 3 实现“大纲已经由用户确认之后”的单 StateGraph：

```text
START
  → plan_slides
  → validate_slides
       ├─ 通过 ───────────────→ finalize → END
       ├─ 有错且预算未用完 ──→ repair_slides
       │                           └────→ validate_slides
       └─ 有错且预算已用完 ──→ finalize(FAILED) → END
```

大纲生成仍由阶段 2 的 `OutlineService` 完成。阶段 3 不把人工确认伪装成长期挂起的
图节点；确认是数据库中的 `AWAITING_OUTLINE_CONFIRMATION` 业务状态。

## 2. State

`PlanningState` 保存：

- `task_id`：可选 UUID 字符串；独立工作流测试可以为空。
- `request`：原始 `PresentationRequest` 的 JSON 数据。
- `outline`：用户确认的 `PresentationOutline` JSON 数据。
- `slides`：当前 `SlidePlan` JSON 数据。
- `validation_errors`：当前校验错误列表。
- `repair_attempts`：已经执行的修复次数。
- `max_repair_attempts`：只允许 0 或 1。
- `status`：`READY` 或 `FAILED`。
- `error`：不可修复的 Provider 错误摘要。

## 3. 节点

### plan_slides

调用 Provider 生成完整 `SlidePlan`。成功后保存规范化 JSON；Schema 错误交给
`validate_slides` 判断是否修复。超时、限流或连接失败直接转为终态失败。

### validate_slides

两层校验：

1. Pydantic 判别联合：根据 `layout_type` 选择对应布局模型与必填字段。
2. 语义一致性：页数、`slide_index`、标题、布局必须与确认大纲相同。

五种布局：

- `TITLE`：标题 + 副标题。
- `BULLET_LIST`：要点列表。
- `TWO_COLUMN`：左右两栏列表。
- `IMAGE_TEXT`：图片占位描述 + 要点。
- `CHART`：图表标题、分类与数值系列；分类数和每组数值数必须一致。

所有模型拒绝未声明字段，LLM 无法注入 Python 代码、HTML 或额外执行指令。

### repair_slides

仅当存在校验错误且 `repair_attempts < max_repair_attempts` 时进入。提示词包含原始
请求、确认大纲、上一版结果和校验错误，要求返回完整修复版。每次进入节点都会先
增加尝试计数，Provider 失败也会消耗该次预算。

### finalize

无错误时为 `READY` 并返回 `SlidePlan`；存在错误或 Provider 错误时为 `FAILED`，
不返回可继续渲染的页面计划。图一定到达 END，不存在无界循环。

## 4. 当前持久化边界

- 阶段 1 已能保存任务状态并执行合法转换。
- 阶段 3 的规划图可以通过 `task_id` 关联领域任务，但还没有 HTTP 路由把
  “确认大纲 → 后台启动图 → 保存页面”串成事务流程。
- 该编排计划放在阶段 5 的任务 API 与后台执行阶段，避免现阶段重复实现半套任务系统。

## 5. 已验证

- Fake Provider 正常路径：1 次模型调用，0 次修复。
- Schema 非法：修复 1 次后成功。
- 语义非法：修复 1 次后成功。
- 两次结果都非法：终态 FAILED，共 2 次调用，不再循环。
- 修复预算为 0：只调用 1 次后失败。
- 初始或修复阶段超时：图终止并保留脱敏错误摘要。
- 真实 DeepSeek 生成 3 页：`TITLE`、`BULLET_LIST`、`CHART`，
  `status=READY` 且 `repair_attempts=0`。
