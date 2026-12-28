# 数据模型草案

> 状态：阶段 0 草案，供阶段 1 实现和评审。以下字段名用于统一语义，不是已存在的
> ORM 类或数据库迁移。

## 1. 关系概览

```text
GenerationTask 1 ── 1 Presentation 1 ── N Slide
                              └──────── 1 ── N FileArtifact
```

UUID 由后端生成。时间使用带时区的 UTC 时间，展示时再由前端本地化。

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

## 6. 待阶段 1 决定

- 表名使用单复数及保留字规避方式。
- SQLAlchemy 2.x 声明式模型与 Pydantic 模型的边界。
- SQLite 外键启用方式与并发写入设置。
- 状态跳转是表驱动还是显式函数实现。
- 删除策略：仅逻辑状态，还是允许删除未完成任务的关联记录。
