# API 草案

> 状态：阶段 6。任务主流程、单页编辑、单页局部重生成与重新导出均已实现。

统一前缀：`/api/v1`。请求和响应使用 JSON，错误采用统一结构：

```json
{
  "error": {
    "code": "TASK_NOT_FOUND",
    "message": "生成任务不存在",
    "details": null
  }
}
```

## 1. 已实现

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/api/v1/health` | 返回服务名、版本、环境和状态 |
| POST | `/api/v1/outlines` | 根据生成需求返回经校验的结构化大纲 |

`GET /` 不在 OpenAPI 中，只用于返回服务元数据和文档地址。

`POST /api/v1/outlines` 是阶段 2 的独立预览接口，不持久化任务。阶段 5 的
`POST /tasks` 会复用同一 `OutlineService`，再接入任务状态和持久化。

Provider 错误采用相同错误包络，例如：

```json
{
  "error": {
    "code": "LLM_REQUEST_FAILED",
    "message": "模型服务返回 HTTP 429。",
    "details": {"provider_status": 429}
  }
}
```

## 2. 已实现的任务接口

| 方法 | 路径 | 输入概要 | 输出概要 |
| --- | --- | --- | --- |
| POST | `/tasks` | topic、audience、purpose、slide_count、style | 202 + QUEUED 任务，后台生成大纲 |
| GET | `/tasks` | limit、offset | 摘要列表、总数和 Artifact 提示 |
| GET | `/tasks/{task_id}` | 无 | 状态、错误、大纲、presentation_id、artifact_id |
| POST | `/tasks/{task_id}/confirm-outline` | 原始 `PresentationOutline` JSON | 202 + GENERATING 任务 |

创建接口成功返回 `202`，模型调用由应用内后台任务执行；输入校验失败返回 `422`，
资源不存在返回 `404`，非法状态转换返回 `409`。确认接口的请求体直接是
`PresentationOutline`，不是 `{ "outline": ... }` 包装对象。

## 3. 已实现的演示文稿接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/presentations/{presentation_id}` | 获取演示文稿元数据 |
| GET | `/presentations/{presentation_id}/slides` | 按 slide_index 获取页面 |
| PUT | `/slides/{slide_id}` | 修改单页结构化内容并重新校验，返回 `SlideData` |
| POST | `/slides/{slide_id}/regenerate` | 只重新生成指定页，返回更新后的 `SlideData` |
| POST | `/presentations/{presentation_id}/export` | 根据当前页面重新渲染并保存新产物，`201` |

`PUT /slides/{slide_id}` 的请求体是原始结构化页面内容，不是包装对象。请求必须通过
对应 `layout_type` 的完整判别联合 Schema；未知布局与额外字段返回 `422`。`title`、
`layout_type` 和 `slide_index` 属于已确认大纲，修改它们返回
`422 SLIDE_OUTLINE_MISMATCH`；布局容量或渲染前检查失败返回
`422 SLIDE_VALIDATION_FAILED`。失败时数据库不写入任何页面。

`POST /slides/{slide_id}/regenerate` 只将目标页的大纲信息与当前内容交给 Provider，
要求返回单页 `RegeneratedSlide`，一次请求只调用 Provider 一次。输出仍须满足目标页的
标题、布局、页码与容量约束，否则不写入。若 Provider 调用期间目标页出现更新的编辑，
接口返回 `409 SLIDE_CONFLICT`，不会覆盖新内容。两种写操作都只更新目标行。

`POST /presentations/{presentation_id}/export` 从数据库当前页面派生 `SlidePlan`，
经校验和渲染后创建新 Artifact。响应返回 `id`、`presentation_id`、
`original_filename`、`created_at`、`file_size` 与 `download_url`，不返回服务器内部
`file_path`；旧 Artifact 与其文件保持不变。

## 4. 文件接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/artifacts/{artifact_id}/download` | 通过数据库记录安全返回文件 |

Artifact 下载已实现：数据库只保存服务端相对路径，下载接口只接受 UUID，
响应使用 `application/vnd.openxmlformats-officedocument.presentationml.presentation`。

## 5. 接口契约原则

- 客户端不能提交可信价格、角色、任务状态、文件路径或模型原始指令。
- 每个请求和响应都有 Pydantic 模型，FastAPI 自动生成 OpenAPI。
- 领域错误映射为稳定错误码，不向客户端返回堆栈或密钥。
- 单页修改只改变目标页面，不能覆盖其他页面的结构化数据。
- 阶段 1 实现任务接口时补充示例、状态码和字段约束。
