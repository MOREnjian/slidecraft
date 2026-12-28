from dataclasses import dataclass

from pptx.dml.color import RGBColor


@dataclass(frozen=True)
class Theme:
    name: str
    background: RGBColor
    ink: RGBColor
    muted: RGBColor
    accent: RGBColor
    accent_soft: RGBColor
    panel: RGBColor
    white: RGBColor
    heading_font: str = "Microsoft YaHei"
    body_font: str = "Microsoft YaHei"


DEFAULT_THEME = Theme(
    name="default",
    background=RGBColor(248, 246, 238),
    ink=RGBColor(23, 32, 28),
    muted=RGBColor(99, 112, 104),
    accent=RGBColor(23, 107, 82),
    accent_soft=RGBColor(220, 235, 228),
    panel=RGBColor(255, 253, 247),
    white=RGBColor(255, 255, 255),
)
