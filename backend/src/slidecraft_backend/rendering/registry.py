from collections.abc import Callable
from typing import Any

from slidecraft_backend.domain.enums import LayoutType
from slidecraft_backend.domain.slide_content import (
    BulletListSlideContent,
    ChartSlideContent,
    ImageTextSlideContent,
    SlideContentBase,
    TitleSlideContent,
    TwoColumnSlideContent,
)
from slidecraft_backend.rendering.theme import Theme

LayoutHandler = Callable[[Any, SlideContentBase, Theme], None]


class LayoutRegistry:
    def __init__(self) -> None:
        self._handlers: dict[LayoutType, LayoutHandler] = {}

    def register(self, layout: LayoutType, handler: LayoutHandler) -> None:
        if layout in self._handlers:
            raise ValueError(f"Layout {layout.value} is already registered.")
        self._handlers[layout] = handler

    def has_layout(self, layout: LayoutType) -> bool:
        return layout in self._handlers

    def get_handler(self, layout: LayoutType) -> LayoutHandler:
        try:
            return self._handlers[layout]
        except KeyError as exc:
            raise KeyError(f"No renderer registered for layout {layout.value}.") from exc

    @property
    def registered_layouts(self) -> frozenset[LayoutType]:
        return frozenset(self._handlers)

    @classmethod
    def default(cls) -> "LayoutRegistry":
        from slidecraft_backend.rendering.presentation import (
            render_bullet_list,
            render_chart,
            render_image_text,
            render_title,
            render_two_column,
        )

        registry = cls()
        registry.register(LayoutType.TITLE, _as_handler(render_title))
        registry.register(LayoutType.BULLET_LIST, _as_handler(render_bullet_list))
        registry.register(LayoutType.TWO_COLUMN, _as_handler(render_two_column))
        registry.register(LayoutType.IMAGE_TEXT, _as_handler(render_image_text))
        registry.register(LayoutType.CHART, _as_handler(render_chart))
        return registry


def _as_handler(handler: Callable[..., None]) -> LayoutHandler:
    return handler


def _type_contract(
    _: type[TitleSlideContent]
    | type[BulletListSlideContent]
    | type[TwoColumnSlideContent]
    | type[ImageTextSlideContent]
    | type[ChartSlideContent],
) -> None:
    """Document the concrete content union used by layout handlers."""
