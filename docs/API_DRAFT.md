# API 草案

> 状态：阶段 0。除健康检查外，以下接口都是计划，尚未实现。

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

`GET /` 不在 OpenAPI 中，只用于返回服务元数据和文档地址。

## 2. 计划中的任务接口

| 方法 | 路径 | 输入概要 | 输出概要 |
| --- | --- | --- | --- |
| POST | `/tasks` | topic、audience、purpose、slide_count、style | 202 + 任务 |
| GET | `/tasks` | 分页参数 | 任务摘要列表 |
| GET | `/tasks/{task_id}` | 无 | 任务状态、错误和大纲摘要 |
| POST | `/tasks/{task_id}/confirm-outline` | 确认后的大纲 | 触发页面生成 |
| POST | `/tasks/{task_id}/cancel` | 无 | 支持时取消，否则明确报错 |

创建接口成功返回 `202`，因为模型调用由后台任务执行；输入校验失败返回 `422`，
资源不存在返回 `404`，非法状态转换返回 `409`。

## 3. 计划中的演示文稿接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/presentations/{presentation_id}` | 获取演示文稿元数据 |
| GET | `/presentations/{presentation_id}/slides` | 按 slide_index 获取页面 |
| PUT | `/slides/{slide_id}` | 修改单页结构化内容并重新校验 |
| POST | `/slides/{slide_id}/regenerate` | 只重新生成指定页 |
| POST | `/presentations/{presentation_id}/export` | 根据当前数据重新导出 |

## 4. 文件接口

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| GET | `/artifacts/{artifact_id}/download` | 通过数据库记录安全返回文件 |

## 5. 接口契约原则

- 客户端不能提交可信价格、角色、任务状态、文件路径或模型原始指令。
- 每个请求和响应都有 Pydantic 模型，FastAPI 自动生成 OpenAPI。
- 领域错误映射为稳定错误码，不向客户端返回堆栈或密钥。
- 单页修改只改变目标页面，不能覆盖其他页面的结构化数据。
- 阶段 1 实现任务接口时补充示例、状态码和字段约束。
