from io import BytesIO
from typing import Any

from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.presentation import Presentation as PresentationType
from pptx.slide import Slide
from pptx.util import Inches, Pt

from slidecraft_backend.domain.errors import ApplicationError
from slidecraft_backend.domain.slide_content import (
    BulletListSlideContent,
    ChartSlideContent,
    ImageTextSlideContent,
    SlideContentBase,
    SlidePlan,
    TitleSlideContent,
    TwoColumnSlideContent,
)
from slidecraft_backend.rendering.registry import LayoutRegistry
from slidecraft_backend.rendering.theme import DEFAULT_THEME, Theme
from slidecraft_backend.rendering.validator import LayoutValidator

SLIDE_WIDTH = Inches(13.333)
SLIDE_HEIGHT = Inches(7.5)
MARGIN = Inches(0.7)
CONTENT_WIDTH = SLIDE_WIDTH - 2 * MARGIN


class RenderValidationError(ApplicationError):
    code = "RENDER_VALIDATION_FAILED"
    http_status = 422


class OutputValidationError(ApplicationError):
    code = "INVALID_PPTX_OUTPUT"
    http_status = 500


class PresentationRenderer:
    def __init__(
        self,
        *,
        registry: LayoutRegistry | None = None,
        theme: Theme = DEFAULT_THEME,
    ) -> None:
        self.registry = registry or LayoutRegistry.default()
        self.theme = theme
        self.validator = LayoutValidator(self.registry)

    def render(self, plan: SlidePlan) -> bytes:
        errors = self.validator.validate(plan)
        if errors:
            raise RenderValidationError(
                "页面计划未通过渲染前校验。",
                details={"errors": errors},
            )

        presentation = Presentation()
        presentation.slide_width = SLIDE_WIDTH
        presentation.slide_height = SLIDE_HEIGHT
        blank_layout = presentation.slide_layouts[6]

        for index, content in enumerate(plan.slides):
            slide = presentation.slides.add_slide(blank_layout)
            _set_background(slide, self.theme.background)
            self.registry.get_handler(content.layout_type)(slide, content, self.theme)
            _add_page_number(slide, index + 1, len(plan.slides), self.theme)

        output = BytesIO()
        presentation.save(output)
        data = output.getvalue()
        self.validate_output(data, expected_slide_count=len(plan.slides))
        return data

    @staticmethod
    def validate_output(
        data: bytes,
        *,
        expected_slide_count: int,
    ) -> PresentationType:
        if not data:
            raise OutputValidationError("生成的 PPTX 文件为空。")
        try:
            presentation = Presentation(BytesIO(data))
        except Exception as exc:
            raise OutputValidationError("生成的 PPTX 无法被 python-pptx 重新打开。") from exc
        if len(presentation.slides) != expected_slide_count:
            raise OutputValidationError(
                "生成的 PPTX 页数与页面计划不一致。",
                details={
                    "expected": expected_slide_count,
                    "actual": len(presentation.slides),
                },
            )
        return presentation


def _set_background(slide: Slide, color: RGBColor) -> None:
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def _add_textbox(
    slide: Slide,
    *,
    left: int,
    top: int,
    width: int,
    height: int,
    text: str,
    font_size: float,
    color: RGBColor,
    bold: bool = False,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    font_name: str = "Microsoft YaHei",
    vertical_anchor: MSO_ANCHOR = MSO_ANCHOR.TOP,
) -> Any:
    shape = slide.shapes.add_textbox(left, top, width, height)
    frame = shape.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.vertical_anchor = vertical_anchor
    frame.margin_left = Inches(0.08)
    frame.margin_right = Inches(0.08)
    frame.margin_top = Inches(0.04)
    frame.margin_bottom = Inches(0.04)
    paragraph = frame.paragraphs[0]
    paragraph.alignment = align
    run = paragraph.add_run()
    run.text = text
    _style_run(run, font_size=font_size, color=color, bold=bold, font_name=font_name)
    return shape


def _add_bullets(
    slide: Slide,
    items: list[str],
    *,
    left: int,
    top: int,
    width: int,
    height: int,
    theme: Theme,
    font_size: float = 24,
    color: RGBColor | None = None,
) -> Any:
    shape = slide.shapes.add_textbox(left, top, width, height)
    frame = shape.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.margin_left = Inches(0.08)
    frame.margin_right = Inches(0.08)
    frame.margin_top = Inches(0.04)
    frame.margin_bottom = Inches(0.04)
    for index, item in enumerate(items):
        paragraph = frame.paragraphs[0] if index == 0 else frame.add_paragraph()
        paragraph.space_after = Pt(12)
        run = paragraph.add_run()
        run.text = f"• {item}"
        _style_run(
            run,
            font_size=font_size,
            color=color or theme.ink,
            font_name=theme.body_font,
        )
    return shape


def _style_run(
    run: Any,
    *,
    font_size: float,
    color: RGBColor,
    font_name: str,
    bold: bool = False,
) -> None:
    run.font.name = font_name
    run.font.size = Pt(font_size)
    run.font.bold = bold
    run.font.color.rgb = color


def _add_panel(
    slide: Slide,
    *,
    left: int,
    top: int,
    width: int,
    height: int,
    fill_color: RGBColor,
    line_color: RGBColor | None = None,
) -> Any:
    shape = slide.shapes.add_shape(
        MSO_SHAPE.ROUNDED_RECTANGLE,
        left,
        top,
        width,
        height,
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = fill_color
    if line_color is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = line_color
    return shape


def render_title(slide: Slide, content: SlideContentBase, theme: Theme) -> None:
    if not isinstance(content, TitleSlideContent):
        raise TypeError("TITLE renderer received incompatible content.")
    _set_background(slide, theme.accent)
    accent_bar = _add_panel(
        slide,
        left=MARGIN,
        top=Inches(1.25),
        width=Inches(1.1),
        height=Inches(0.12),
        fill_color=theme.white,
    )
    accent_bar.name = "Title accent"
    _add_textbox(
        slide,
        left=MARGIN,
        top=Inches(1.75),
        width=Inches(11.5),
        height=Inches(2.25),
        text=content.title,
        font_size=44,
        color=theme.white,
        bold=True,
        font_name=theme.heading_font,
    )
    _add_textbox(
        slide,
        left=MARGIN,
        top=Inches(4.35),
        width=Inches(10.8),
        height=Inches(1.1),
        text=content.subtitle,
        font_size=22,
        color=theme.accent_soft,
        font_name=theme.body_font,
    )


def render_bullet_list(
    slide: Slide,
    content: SlideContentBase,
    theme: Theme,
) -> None:
    if not isinstance(content, BulletListSlideContent):
        raise TypeError("BULLET_LIST renderer received incompatible content.")
    _render_standard_title(slide, content.title, theme)
    font_size = 26 if len(content.bullets) <= 4 else 21
    _add_bullets(
        slide,
        content.bullets,
        left=MARGIN,
        top=Inches(1.75),
        width=CONTENT_WIDTH,
        height=Inches(4.8),
        theme=theme,
        font_size=font_size,
    )


def render_two_column(
    slide: Slide,
    content: SlideContentBase,
    theme: Theme,
) -> None:
    if not isinstance(content, TwoColumnSlideContent):
        raise TypeError("TWO_COLUMN renderer received incompatible content.")
    _render_standard_title(slide, content.title, theme)
    gap = Inches(0.35)
    column_width = int((CONTENT_WIDTH - gap) / 2)
    panel_top = Inches(1.75)
    panel_height = Inches(4.8)
    for column_index, items in enumerate(
        (content.left_column, content.right_column),
    ):
        left = MARGIN + column_index * (column_width + gap)
        panel = _add_panel(
            slide,
            left=left,
            top=panel_top,
            width=column_width,
            height=panel_height,
            fill_color=theme.panel,
            line_color=theme.accent_soft,
        )
        panel.name = f"Column panel {column_index + 1}"
        _add_bullets(
            slide,
            items,
            left=left + Inches(0.30),
            top=panel_top + Inches(0.25),
            width=column_width - Inches(0.60),
            height=panel_height - Inches(0.50),
            theme=theme,
            font_size=22,
        )


def render_image_text(
    slide: Slide,
    content: SlideContentBase,
    theme: Theme,
) -> None:
    if not isinstance(content, ImageTextSlideContent):
        raise TypeError("IMAGE_TEXT renderer received incompatible content.")
    _render_standard_title(slide, content.title, theme)
    image_left = MARGIN
    image_top = Inches(1.75)
    image_width = Inches(5.2)
    image_height = Inches(4.75)
    panel = _add_panel(
        slide,
        left=image_left,
        top=image_top,
        width=image_width,
        height=image_height,
        fill_color=theme.accent_soft,
        line_color=theme.accent,
    )
    panel.name = "Image placeholder"
    frame = panel.text_frame
    frame.clear()
    frame.word_wrap = True
    frame.vertical_anchor = MSO_ANCHOR.MIDDLE
    paragraph = frame.paragraphs[0]
    paragraph.alignment = PP_ALIGN.CENTER
    run = paragraph.add_run()
    run.text = f"图片占位\n{content.image_placeholder_description}"
    _style_run(
        run,
        font_size=19,
        color=theme.accent,
        font_name=theme.body_font,
        bold=True,
    )
    text_left = image_left + image_width + Inches(0.48)
    _add_bullets(
        slide,
        content.bullets,
        left=text_left,
        top=image_top,
        width=SLIDE_WIDTH - MARGIN - text_left,
        height=image_height,
        theme=theme,
        font_size=23,
    )


def render_chart(slide: Slide, content: SlideContentBase, theme: Theme) -> None:
    if not isinstance(content, ChartSlideContent):
        raise TypeError("CHART renderer received incompatible content.")
    _render_standard_title(slide, content.title, theme)
    _add_textbox(
        slide,
        left=MARGIN,
        top=Inches(1.48),
        width=CONTENT_WIDTH,
        height=Inches(0.48),
        text=content.chart_title,
        font_size=18,
        color=theme.muted,
        font_name=theme.body_font,
    )
    chart_data = CategoryChartData()
    chart_data.categories = content.chart_categories
    for series in content.chart_series:
        chart_data.add_series(series.name, series.values)
    chart_shape = slide.shapes.add_chart(
        XL_CHART_TYPE.COLUMN_CLUSTERED,
        MARGIN,
        Inches(2.05),
        CONTENT_WIDTH,
        Inches(4.45),
        chart_data,
    )
    chart = chart_shape.chart
    chart.has_title = False
    chart.has_legend = len(content.chart_series) > 1
    if chart.has_legend:
        chart.legend.position = XL_LEGEND_POSITION.BOTTOM
        chart.legend.include_in_layout = False


def _render_standard_title(slide: Slide, title: str, theme: Theme) -> None:
    _add_textbox(
        slide,
        left=MARGIN,
        top=Inches(0.48),
        width=CONTENT_WIDTH,
        height=Inches(0.82),
        text=title,
        font_size=30,
        color=theme.ink,
        bold=True,
        font_name=theme.heading_font,
    )
    accent = _add_panel(
        slide,
        left=MARGIN,
        top=Inches(1.32),
        width=Inches(0.72),
        height=Inches(0.07),
        fill_color=theme.accent,
    )
    accent.name = "Heading accent"


def _add_page_number(
    slide: Slide,
    current: int,
    total: int,
    theme: Theme,
) -> None:
    _add_textbox(
        slide,
        left=SLIDE_WIDTH - MARGIN - Inches(1.0),
        top=SLIDE_HEIGHT - Inches(0.48),
        width=Inches(1.0),
        height=Inches(0.26),
        text=f"{current} / {total}",
        font_size=10,
        color=theme.muted,
        align=PP_ALIGN.RIGHT,
        font_name=theme.body_font,
    )
