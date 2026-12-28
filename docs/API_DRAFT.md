# API 草案

> 状态：阶段 5。任务主流程接口已实现；编辑和局部重生成仍是计划。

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
| PUT | `/slides/{slide_id}` | 计划：修改单页结构化内容并重新校验 |
| POST | `/slides/{slide_id}/regenerate` | 计划：只重新生成指定页 |
| POST | `/presentations/{presentation_id}/export` | 计划：根据当前数据重新导出 |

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
