# PPTX 渲染

## 1. 输入与输出

`PresentationRenderer.render(plan: SlidePlan) -> bytes` 接收经过 Pydantic 校验的
页面计划，输出标准 `.pptx` 二进制内容。

渲染器不调用 LLM，不执行模型文本，不访问网络。它是确定性的 Python 形状生成层。

## 2. 页面规格

- 16:9，宽度 `13.333 in`，高度 `7.5 in`。
- 背景、标题、正文、强调色和中文字体由统一 `Theme` 提供。
- 所有幻灯片使用空白版式，再显式创建文本框、形状与图表，避免依赖 Office 模板。
- 每页添加页码文本，所有元素均在页面边界内。

## 3. 五种布局

| 布局 | 可编辑元素 |
| --- | --- |
| TITLE | 强调色背景、标题、副标题与装饰条 |
| BULLET_LIST | 标题、要点文本框 |
| TWO_COLUMN | 标题、两个面板及各自要点 |
| IMAGE_TEXT | 标题、图片占位面板、右侧要点 |
| CHART | 标题、图表标题、原生可编辑柱状图 |

`IMAGE_TEXT` 当前只渲染可替换的占位形状与描述，不声称已实现图片上传或自动搜图。
`CHART` 使用 `python-pptx` 原生图表对象和内嵌数据，不是页面截图。

## 4. 组件边界

- `LayoutRegistry`：布局枚举到渲染函数的注册表，重复注册与缺失布局均报错。
- `LayoutValidator`：渲染前检查 Pydantic 模型、已注册布局与非空标题。
- `PresentationRenderer`：创建页面、调度布局、输出并重新打开文件。
- `Theme`：集中管理 RGB 颜色和字体，不把样式散落在业务代码中。
- `RenderValidationError`：渲染前数据错误。
- `OutputValidationError`：空文件、损坏文件或页数不一致。

## 5. 输出验证与限制

每次渲染后使用 `python-pptx` 从内存重新打开输出并核对页数。自动测试还确认：

- 返回内容具有 ZIP/OOXML 文件头。
- 五页内容可重新打开，页面尺寸为 16:9。
- 每页标题与计划一致，文本仍是文本形状。
- 没有用整页图片冒充幻灯片。
- 所有形状坐标和宽高都在页面边界内。
- 图表页包含原生 chart shape、1 个系列、2 个分类。
- 空数据、伪造数据和页数不匹配被拒绝。

基础坐标检查不等于真实视觉渲染溢出检测。当前没有调用 Microsoft PowerPoint
或 LibreOffice 做逐字体换行测量，也没有人工视觉验收结果；正文长度由 Schema 和
布局容量做保守限制，展示前仍应在目标 Office 软件中人工检查。

## 6. 实际验证

使用离线规划结果执行完整“大纲 → 页面计划 → 5 页 PPTX”渲染，并写入临时文件后
重新打开：

```text
RENDER_CHECK_OK bytes=40588 slides=5 charts=1
```

临时 `.pptx` 不在 Git 中保存。自动化测试总数 `86 passed`。
