# LLM Provider 设计与配置

## 1. Provider 边界

`OutlineService` 只依赖 `LLMProvider` 协议：

```python
async def generate_structured(
    *,
    system_prompt: str,
    user_prompt: str,
    response_model: type[StructuredModel],
    context: Mapping[str, Any] | None = None,
) -> StructuredModel: ...
```

领域服务不关心底层是 DeepSeek 还是离线 Fake。Provider 返回的 Python 对象已经过
Pydantic 校验，调用方不会接收未校验的字典或可执行代码。

## 2. DeepSeekProvider

- 使用 `httpx.AsyncClient` 直接调用 `/chat/completions`，不依赖 OpenAI SDK。
- 从 `DEEPSEEK_API_KEY` 读取密钥，只在 Authorization 请求头中使用。
- 使用 `response_format={"type": "json_object"}` 请求 JSON 输出。
- system prompt 附带目标 Pydantic 模型的 JSON Schema。
- 返回内容先解析 JSON，再用 `response_model.model_validate` 验证。
- 默认超时 60 秒，可在 `.env` 中调整。

错误映射：

| 异常 | API 错误码 | HTTP 状态 |
| --- | --- | --- |
| ProviderNotConfiguredError | `LLM_NOT_CONFIGURED` | 503 |
| ProviderTimeoutError | `LLM_TIMEOUT` | 502 |
| ProviderConnectionError | `LLM_UNAVAILABLE` | 502 |
| ProviderRequestError | `LLM_REQUEST_FAILED` | 502 |
| ProviderAuthenticationError | `LLM_AUTH_FAILED` | 502 |
| ProviderInsufficientBalanceError | `LLM_INSUFFICIENT_BALANCE` | 402 |
| ProviderRateLimitError | `LLM_RATE_LIMITED` | 429 |
| LLMResponseValidationError | `LLM_INVALID_RESPONSE` | 502 |

错误消息不包含 API Key 或上游响应正文。模型服务返回的原始内容不会直接写入日志。

## 3. FakeProvider

- 默认根据结构化上下文生成确定性的演示大纲，支持 1—50 页。
- 网络不可用或自动化测试时不需要 API Key。
- 可以注入合法或非法载荷，用于验证 Schema 失败路径。
- 离线大纲只用于测试流程与界面状态，不代表真实模型生成质量。

设置 `LLM_PROVIDER=fake` 可切换到离线模式；默认值为 `deepseek`。

## 4. 配置

`backend/.env.example` 提供占位值：

```dotenv
LLM_PROVIDER=deepseek
DEEPSEEK_API_KEY=replace-with-your-deepseek-api-key
DEEPSEEK_BASE_URL=https://api.deepseek.com
DEEPSEEK_MODEL=deepseek-chat
DEEPSEEK_TIMEOUT_SECONDS=60
```

真实 `.env` 已被 Git 忽略。当前环境变量中已有的真实 Key 只在本地验证脚本中读取，
未输出、复制或写入仓库。

## 5. 已验证范围

- 真实 DeepSeek 调用生成 3 页大纲，布局为 `TITLE`、`BULLET_LIST`、
  `BULLET_LIST`，Pydantic 和页数校验均通过。
- 自动化测试使用 `httpx.MockTransport` 检查请求格式及所有错误映射，不发生付费调用。
- 大纲服务对非法 JSON/Schema 或页数不一致最多修复一次；页面规划图同样只有一次修复预算。
