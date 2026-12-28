# GIT_WORKFLOW — SlideCraft

## 1. 项目负责人背景

这是项目负责人第一次使用 Codex 管理完整 Git 项目。Codex 必须负责主要 Git 命令执行，并用中文解释关键操作。不得默认负责人理解 Git。

每次操作前后说明：
- 当前分支。
- 操作目的。
- 可能影响。
- 是否有风险。
- 操作结果。

## 2. 基本工作流

- `main`：稳定、可运行分支。
- `feature/<功能名>`：独立功能开发分支。
- 功能完成、测试通过、负责人验收后合并。
- 初期使用普通 merge，不使用复杂 Git Flow。
- 初期只使用本地仓库，远程仓库由负责人另行决定。

建议分支：
- `feature/project-init`
- `feature/llm-provider`
- `feature/outline-workflow`
- `feature/slide-planning`
- `feature/pptx-renderer`
- `feature/task-api`
- `feature/frontend`
- `feature/slide-editing`
- `feature/tests-and-docs`

## 3. 初始化前检查

1. 检查目录内容，不覆盖现有文件。
2. 检查是否已有 `.git`。
3. 若已有仓库，先检查状态和历史，不重新初始化。
4. 检查 `git config user.name` 和 `user.email`。
5. 未配置时向负责人解释并指导设置。
6. 创建 `.gitignore`。
7. 检查首次提交文件清单。
8. 初始化并提交。
9. 创建初始化 Tag（建议 `v0.1.0`）。
10. 创建第一个功能分支。

## 4. Commit 规范

使用 Conventional Commits：

- `feat:` 新功能
- `fix:` 修复
- `refactor:` 重构
- `docs:` 文档
- `test:` 测试
- `chore:` 配置和维护

示例：
- `feat: add structured outline generation`
- `feat: implement pptx layout renderer`
- `fix: handle interrupted generation tasks`
- `test: cover slide schema validation`
- `docs: describe generation workflow`

每次提交应是一个可理解的独立变化。不要把无关文件混在一个提交中。

## 5. 提交前检查

- `git status`
- `git diff`
- 检查暂存区 Diff
- 检查密钥、`.env`、数据库、生成文件和临时文件
- 运行相关测试
- 确认提交内容只包含预期修改

## 6. 安全规则

未经负责人明确同意，禁止：
- `git reset --hard`
- `git clean -fd`
- `git push --force`
- `git push --force-with-lease`
- 覆盖或重写已有提交历史
- 删除分支
- 覆盖已有文件
- 擅自配置或修改远程仓库

如确实需要危险操作，先停止，解释风险，提供安全替代方案并等待批准。

禁止提交：
- `.env` 和真实 API Key
- SQLite 数据库文件
- 生成的 PPTX 和用户上传文件
- `.venv`、`node_modules`、`dist`、缓存
- IDE 私有配置（除非团队明确决定共享）

## 7. 合并与 Tag

功能完成后：
1. 测试。
2. 检查 Diff。
3. 汇报修改和风险。
4. 等负责人验收。
5. 合并到 main。
6. 合并后运行关键测试。
7. 确认工作区状态。

建议里程碑 Tag：
- `v0.1.0`：初始化
- `v0.2.0`：LLM 与大纲
- `v0.3.0`：Agent 页面规划
- `v0.4.0`：PPTX 渲染
- `v0.5.0`：前端与任务管理
- `v1.0.0`：验收交付

Tag 只在实际达到里程碑时创建。

## 8. 汇报格式

每个阶段结束后用中文汇报：
- 当前分支
- 修改文件
- Commit
- 测试结果
- 工作区状态
- 是否合并
- 下一步

负责人保留最终决策权。
