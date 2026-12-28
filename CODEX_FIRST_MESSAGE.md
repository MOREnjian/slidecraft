# 发给 Codex 的首次启动指令

我们开始一个正式项目：SlideCraft（智能 PPT 制作 Agent）。

这是我第一次使用 Codex 管理一个完整 Git 项目。我希望你不仅负责编码，也负责指导我理解项目架构、关键技术和 Git 工作流。

请先完整阅读：
- `AGENTS.md`
- `PROJECT_SPEC.md`
- `GIT_WORKFLOW.md`
- `docs/IMPLEMENTATION_PLAN.md`
- `docs/LEARNING_GUIDE.md`

**当前只进行环境检查、项目初始化和方案确认，不要直接开发业务功能。**

按顺序执行：

1. 检查当前目录和现有文件，不得覆盖或删除任何内容。
2. 检查 Python、pip、Node.js、npm、Git 的版本。
3. 检查是否已有 Git 仓库、当前状态和分支。
4. 检查 Git 用户名和邮箱；未配置时用中文解释并指导我设置。
5. 说明 Repository、Working Tree、Commit、Branch、Merge、Diff 的含义，并结合本项目举例。
6. 检查模型 API 配置需求，但不要要求我把密钥粘贴到聊天或提交到仓库。
7. 提出并确认目录结构、依赖管理方式和本地存储方案。
8. 创建 `.gitignore`、环境变量示例文件和必要的项目骨架。
9. 初始化或检查 Git 仓库，按 `GIT_WORKFLOW.md` 完成首次提交。
10. 创建第一个功能分支。
11. 建立 README 和开发进度文档。

不要创建远程仓库，不要推送代码，不要执行危险 Git 操作。

初始化完成后，向我提供环境检查报告、目录结构、Git 状态和待我确认的事项。等待我确认后再开始第一个开发阶段。
