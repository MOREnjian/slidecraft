# SlideCraft 架构草案

> 状态：阶段 0 草案。本文区分当前骨架与后续计划；未标记为“当前”的内容尚未实现。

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
                      ├─ LangGraph 单工作流
                      ├─ LLM Provider Adapter（DeepSeek / Fake）
                      ├─ Pydantic 内容模型与校验
                      ├─ LayoutRegistry + PresentationRenderer
                      └─ SQLite / SQLAlchemy 持久化
```

这些模块按实施计划逐阶段加入，不在阶段 0 提前创建空壳。

## 3. 关键设计决策

### 3.1 模型与渲染分离

LLM 只生成经过 Pydantic 校验的结构化数据，并从句法上允许的布局中选择。
Python 渲染器负责坐标、样式和文件生成，不执行模型返回的代码。

### 3.2 DeepSeek 作为真实 Provider

DeepSeek 配置由后端环境变量注入。阶段 2 将实现统一 Provider 接口：

- `DeepSeekProvider`：真实 HTTP 调用。
- `FakeProvider`：离线测试和演示。

Pydantic 校验失败时最多修复一次，不建立无限重试循环。

### 3.3 大纲确认是持久化业务状态

生成大纲后任务进入 `AWAITING_OUTLINE_CONFIRMATION`。用户确认后由下一次请求
触发后续流程，不要求一个 HTTP 请求或图执行长期挂起等待。

### 3.4 本地演示级后台执行

第一版不引入消息队列。任务状态先持久化到 SQLite，再启动应用内后台执行；
服务启动时将遗留的运行中任务标记为 `INTERRUPTED`。该方案不是可靠分布式任务
队列，必须在文档中保留这一限制。

## 4. 边界

- 不使用多 Agent、RAG、联网搜索、真实支付、账号或云对象存储。
- 不以整页图片冒充可编辑 PowerPoint。
- 文本坐标和长度检查不等于真实视觉排版测量，验收陈述不得夸大。
