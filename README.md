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
