# 数据模型

> 状态：阶段 1 已按本文语义建立 Pydantic 模型与 SQLite 表。本文记录实现边界；
> API 字段和后续迁移仍可能随评审调整。

## 1. 关系概览

```text
GenerationTask 1 ── 1 Presentation 1 ── N Slide
                              └──────── 1 ── N FileArtifact
```

UUID 由后端生成。时间使用带时区的 UTC 时间，展示时再由前端本地化。

实际表名：`generation_tasks`、`presentations`、`slides`、`file_artifacts`。
SQLite 保存 ISO 语义的无时区时间值，自定义 `UTCDateTime` 列类型在读写边界统一
转换为带 UTC 时区的 `datetime`。

## 2. GenerationTask

保存用户输入、生命周期状态、错误摘要和时间信息。

| 字段 | 类型草案 | 约束 |
| --- | --- | --- |
| id | UUID | 主键 |
| status | enum/string | 只能按状态机规则变化 |
| input_json | JSON | 经验证的原始需求 |
| error_message | text/null | 面向用户，不含密钥和堆栈 |
| created_at / updated_at | datetime | 非空 |
| started_at / finished_at | datetime/null | 根据状态写入 |

状态集合：

`QUEUED`、`ANALYZING`、`AWAITING_OUTLINE_CONFIRMATION`、`GENERATING`、
`VALIDATING`、`EXPORTING`、`COMPLETED`、`FAILED`、`INTERRUPTED`。

任何跳转都必须经过显式状态转换函数；任意字符串赋值应被拒绝。

当前实现通过 `ALLOWED_TASK_TRANSITIONS` 表约束，允许的主要路径为：

```text
QUEUED → ANALYZING → AWAITING_OUTLINE_CONFIRMATION → GENERATING
       → VALIDATING → EXPORTING → COMPLETED
```

运行中的 `ANALYZING`、`GENERATING`、`VALIDATING`、`EXPORTING` 可转为
`INTERRUPTED`；分析、生成、校验和导出阶段可转为 `FAILED`。终态不能再次跳转。

## 3. Presentation

保存演示文稿级信息。

| 字段 | 类型草案 | 约束 |
| --- | --- | --- |
| id | UUID | 主键 |
| task_id | UUID | 唯一外键 |
| title / audience / purpose | string | 非空、受限长度 |
| theme | JSON/string | 内置主题标识或主题配置 |
| slide_count | integer | 大于 0 |
| status | string | 受约束状态 |
| created_at / updated_at | datetime | 非空 |

## 4. Slide

保存单页结构化内容，页面顺序由 `slide_index` 决定。

| 字段 | 类型草案 | 约束 |
| --- | --- | --- |
| id | UUID | 主键 |
| presentation_id | UUID | 外键 |
| slide_index | integer | 同一演示文稿内唯一，从 0 或 1 起统一 |
| layout_type | string | 只允许注册布局 |
| title | string | 非空、受限长度 |
| content_json | JSON | Pydantic 校验后的布局内容 |
| validation_status | string | pending/passed/failed |
| validation_messages | JSON | 可定位到页面的错误列表 |
| updated_at | datetime | 非空 |

布局与必填字段的约束由阶段 1 的判别联合模型定义，不能把所有字段都设为可选后
直接渲染。

## 5. FileArtifact

保存导出文件元数据，文件本体放在受控目录。

| 字段 | 类型草案 | 约束 |
| --- | --- | --- |
| id | UUID | 主键 |
| presentation_id | UUID | 外键 |
| file_path | string | 只允许服务端内部使用 |
| original_filename | string | 安全化后的展示名称 |
| created_at | datetime | 非空 |
| file_size | integer | 大于 0 |

下载接口只接受 `artifact_id`，根据数据库记录解析路径，不接受客户端文件路径。

## 6. 当前实现决定

- 使用 SQLAlchemy 2.x 声明式模型；领域层用独立 Pydantic 模型隔离持久化对象。
- SQLite 每次连接执行 `PRAGMA foreign_keys=ON`。
- 状态跳转使用显式转换表与 `ensure_transition`，`TaskService` 在事务内更新。
- 任务启动时间在首次进入 `ANALYZING` 时写入，终态写入 `finished_at`。
- 服务启动可把遗留运行中任务批量标记为 `INTERRUPTED`，不修改排队或等待确认的任务。
- 当前主要通过 ORM 关系和数据库约束表达级联；删除策略在引入删除接口前再冻结。
