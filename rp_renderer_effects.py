from __future__ import annotations

import math
import random
from collections.abc import Callable, Mapping
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, ClassVar

from PIL import Image as PILImage
from PIL import ImageColor, ImageDraw, ImageEnhance, ImageFilter, ImageOps

if __package__:
    from . import (
        rp_autumn,
        rp_cosmos,
        rp_festivals,
        rp_kekezi,
        rp_newyear,
        rp_spring,
        rp_summer,
        rp_themes,
        rp_winter,
    )
    from .renderer_style import load_renderer_style
    from .rp_core import CHINA_TZ
    from .rp_renderer import RpImageRenderer as BaseRpImageRenderer
else:  # 兼容 local_test/preview.py 和直接运行测试
    import rp_autumn
    import rp_cosmos
    import rp_festivals
    import rp_kekezi
    import rp_newyear
    import rp_spring
    import rp_summer
    import rp_themes
    import rp_winter
    from renderer_style import load_renderer_style
    from rp_core import CHINA_TZ
    from rp_renderer import RpImageRenderer as BaseRpImageRenderer

Scene = rp_cosmos.CosmicScene | rp_kekezi.SeasonalScene


class RpImageRenderer(BaseRpImageRenderer):
    """全画布特殊效果与 D3C 横版布局渲染器。"""

    DEFAULT_THEME = rp_themes.DEFAULT
    COSMOS_THEME = rp_themes.COSMOS
    WINTER_THEME = rp_themes.WINTER_SNOW
    WINTER_GINGERBREAD_THEME = rp_themes.WINTER_GINGERBREAD
    WINTER_WHALE_THEME = rp_themes.WINTER_WHALE
    SUMMER_THEME = rp_themes.SUMMER
    SPRING_TRAIN_THEME = rp_themes.SPRING_TRAIN
    SPRING_GARDEN_THEME = rp_themes.SPRING_GARDEN
    SPRING_RABBIT_THEME = rp_themes.SPRING_RABBIT
    AUTUMN_MAPLE_THEME = rp_themes.AUTUMN_MAPLE
    AUTUMN_CHESTNUT_THEME = rp_themes.AUTUMN_CHESTNUT
    AUTUMN_MOON_THEME = rp_themes.AUTUMN_MOON

    DAILY_FIELD_COLORS: ClassVar[dict[str, tuple[int, int, int]]] = {
        "fortune_text": (221, 143, 24),
        "color": (129, 92, 222),
        "advice_do": (27, 151, 94),
        "advice_dont": (220, 70, 76),
        "taiko_bpm": (15, 143, 171),
        "taiko_stars": (230, 109, 42),
        "taiko_advice": (52, 108, 220),
        "today_events": (126, 78, 202),
    }

    def __init__(self, resource_dir, rank_catalog, config=None):
        super().__init__(resource_dir, rank_catalog, config)
        config = config if config is not None else {}
        self._config = config
        self.renderer_style = load_renderer_style(resource_dir, config)
        typography = self.renderer_style["typography"]
        self.rp_value_font_size = int(typography["rp_value_font_size"])
        self.user_greeting_font_size = int(typography["user_greeting_font_size"])
        # 可在 AstrBot 插件配置中修改：值越大，RP=0 的雪花颗粒越粗。
        self.static_block_size = max(4, min(40, int(config.get("STATIC_BLOCK_SIZE", 12))))
        # 横向撕裂/故障块数量。
        self.static_glitch_bands = max(5, min(60, int(config.get("STATIC_GLITCH_BANDS", 24))))

    def _static_background(self, size: tuple[int, int], seed: int = 0) -> PILImage.Image:
        """生成带 RGB 错位、横向撕裂和扫描线的故障屏。"""
        width, height = size
        rng = random.Random(seed)
        noise_width = math.ceil(width / self.static_block_size)
        noise_height = math.ceil(height / self.static_block_size)
        coarse_noise = PILImage.frombytes(
            "L", (noise_width, noise_height), rng.randbytes(noise_width * noise_height)
        )
        coarse_noise = ImageEnhance.Contrast(coarse_noise).enhance(2.35)
        coarse_noise = coarse_noise.resize(size, PILImage.Resampling.NEAREST)
        background = ImageOps.colorize(
            coarse_noise, black="#040404", white="#909090"
        ).convert("RGBA")

        # 模拟信号不同步：随机切出横条并左右错位。
        displaced = background.copy()
        for _ in range(max(8, self.static_glitch_bands // 2)):
            y = rng.randrange(height)
            band_height = rng.randrange(4, 24)
            shift = rng.randrange(-70, 71)
            band = background.crop((0, y, width, min(height, y + band_height)))
            displaced.alpha_composite(band, (shift, y))
        background = displaced


        effects = PILImage.new("RGBA", size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(effects)
        # 宽故障带横跨画布主体，避免特效只剩边缘可见。
        for _ in range(self.static_glitch_bands):
            y = rng.randrange(height)
            band_height = rng.randrange(5, 20)
            x = rng.randrange(-width // 5, width // 3)
            segment_width = rng.randrange(width // 3, width + width // 3)
            shade = rng.choice((8, 24, 195, 235))
            alpha = rng.randrange(75, 175)
            draw.rectangle(
                (x, y, x + segment_width, y + band_height),
                fill=(shade, shade, shade, alpha),
            )
        for y in range(0, height, 6):
            if rng.random() < 0.55:
                shade = rng.choice((28, 210))
                offset = rng.choice((-12, -8, 8, 12))
                draw.rectangle(
                    (x + offset, y, x + segment_width + offset, y + max(2, band_height // 3)),
                    fill=(shade, shade, shade, 75),
                )
            draw.line((0, y, width, y), fill=(0, 0, 0, 72), width=2)
        for _ in range(7):
            y = rng.randrange(height)
            draw.rectangle((0, y, width, y + rng.randrange(2, 7)), fill=(3, 4, 5, 175))
        return PILImage.alpha_composite(background, effects)

    @staticmethod
    def _daily_fields(rp_data: Mapping[str, Any]) -> tuple[dict[str, str], dict[str, str]]:
        raw_fields = rp_data.get("content_fields")
        if isinstance(raw_fields, Mapping):
            fields = {
                str(key): str(value)
                for key, value in raw_fields.items()
                if value not in (None, "")
            }
        else:
            known = (
                "fortune_text", "color", "advice_do", "advice_dont",
                "taiko_bpm", "taiko_stars", "taiko_advice", "today_events",
            )
            fields = {key: str(rp_data[key]) for key in known if rp_data.get(key)}
        default_labels = {
            "fortune_text": "今日签",
            "color": "幸运色",
            "advice_do": "宜",
            "advice_dont": "忌",
            "taiko_bpm": "推荐 BPM",
            "taiko_stars": "推荐星级",
            "taiko_advice": "太鼓建议",
            "today_events": "今日事件",
        }
        raw_labels = rp_data.get("content_labels")
        labels = {
            key: str(raw_labels.get(key) if isinstance(raw_labels, Mapping) else "")
            or default_labels.get(key)
            or key.replace("_", " ")
            for key in fields
        }
        return fields, labels

    @staticmethod
    def _daily_field_rows(fields: Mapping[str, str]) -> list[list[str]]:
        rows: list[list[str]] = []
        used: set[str] = set()
        for group in (
            ("fortune_text", "color"),
            ("advice_do", "advice_dont"),
            ("taiko_bpm", "taiko_stars"),
            ("taiko_advice",),
            ("today_events",),
        ):
            present = [key for key in group if key in fields]
            if present:
                rows.append(present)
                used.update(present)
        remaining = [key for key in fields if key not in used]
        rows.extend(remaining[index:index + 2] for index in range(0, len(remaining), 2))
        return rows

    @staticmethod
    def _rank_rgb(color: str) -> tuple[int, int, int]:
        color = str(color).strip().lstrip("#")
        if len(color) != 6:
            return 100, 116, 139
        try:
            return tuple(int(color[index:index + 2], 16) for index in (0, 2, 4))
        except ValueError:
            return 100, 116, 139

    @staticmethod
    def _soft_background(size: tuple[int, int]) -> PILImage.Image:
        """普通分数使用柔和渐变和虚化色块，避免大面积纯白。"""
        width, height = size
        background = PILImage.new("RGBA", size, (246, 248, 252, 255))
        draw = ImageDraw.Draw(background)
        start = (250, 251, 253)
        end = (237, 242, 248)
        for y in range(height):
            ratio = y / max(1, height - 1)
            color = tuple(
                round(start[channel] * (1 - ratio) + end[channel] * ratio)
                for channel in range(3)
            )
            draw.line((0, y, width, y), fill=(*color, 255))

        glow = PILImage.new("RGBA", size, (0, 0, 0, 0))
        glow_draw = ImageDraw.Draw(glow)
        glow_draw.ellipse(
            (width - 360, -150, width + 170, 350),
            fill=(124, 109, 250, 58),
        )
        glow_draw.ellipse(
            (-210, height - 380, 300, height + 100),
            fill=(14, 165, 233, 42),
        )
        glow_draw.ellipse(
            (width // 2 - 170, 155, width // 2 + 260, 540),
            fill=(251, 146, 60, 25),
        )
        glow = glow.filter(ImageFilter.GaussianBlur(72))
        return PILImage.alpha_composite(background, glow)

    @staticmethod
    def _rgba(
        value: Any, alpha: int = 255, fallback: str = "#000000"
    ) -> tuple[int, int, int, int]:
        try:
            red, green, blue = ImageColor.getrgb(str(value or fallback))[:3]
        except (TypeError, ValueError):
            red, green, blue = ImageColor.getrgb(fallback)[:3]
        return red, green, blue, max(0, min(255, int(alpha)))

    def _configured_background(
        self,
        size: tuple[int, int],
        rp_value: int,
        style: Mapping[str, Any],
    ) -> PILImage.Image:
        image_path = str(style.get("image") or "").strip()
        canvas: PILImage.Image | None = None
        if image_path:
            try:
                with PILImage.open(image_path) as source:
                    source = source.convert("RGBA")
                    if str(style.get("image_fit") or "cover").lower() == "contain":
                        contained = ImageOps.contain(source, size, PILImage.Resampling.LANCZOS)
                        canvas = PILImage.new("RGBA", size, (8, 10, 14, 255))
                        canvas.alpha_composite(
                            contained,
                            ((size[0] - contained.width) // 2, (size[1] - contained.height) // 2),
                        )
                    else:
                        canvas = ImageOps.fit(source, size, PILImage.Resampling.LANCZOS)
            except (OSError, TypeError, ValueError):
                canvas = None

        if canvas is None:
            mode = str(style.get("mode") or "soft_gradient").lower()
            if mode == "rainbow":
                canvas = self._rainbow_background(size)
            elif mode in {"glitch", "static", "fault"}:
                canvas = self._static_background(size, seed=20260813 + rp_value)
            else:
                canvas = self._soft_background(size)

        overlay_opacity = max(0, min(255, int(style.get("overlay_opacity", 0) or 0)))
        if overlay_opacity:
            overlay = PILImage.new(
                "RGBA",
                size,
                self._rgba(style.get("overlay_color"), overlay_opacity),
            )
            canvas = PILImage.alpha_composite(canvas.convert("RGBA"), overlay)
        return canvas.convert("RGBA")

    def _surface_colors(
        self, style: Mapping[str, Any]
    ) -> tuple[tuple[int, int, int, int], tuple[int, int, int, int]]:
        raw = style.get("surface") if isinstance(style.get("surface"), Mapping) else {}
        return (
            self._rgba(raw.get("fill"), int(raw.get("opacity", 0) or 0), "#FFFFFF"),
            self._rgba(
                raw.get("outline"),
                int(raw.get("outline_opacity", 0) or 0),
                "#FFFFFF",
            ),
        )

    @staticmethod
    def _draw_surface(
        canvas: PILImage.Image,
        box: tuple[int, int, int, int],
        radius: int,
        fill: tuple[int, int, int, int],
        outline: tuple[int, int, int, int],
        shadow: tuple[int, int, int, int] | None = None,
        accent: tuple[int, int, int, int] | None = None,
    ) -> None:
        overlay = PILImage.new("RGBA", canvas.size, (0, 0, 0, 0))
        draw = ImageDraw.Draw(overlay)
        left, top, right, bottom = box
        if shadow:
            draw.rounded_rectangle(
                (left, top + 7, right, bottom + 7),
                radius=radius,
                fill=shadow,
            )
        draw.rounded_rectangle(
            box,
            radius=radius,
            fill=fill,
            outline=outline,
            width=1,
        )
        if accent:
            draw.rounded_rectangle(
                (left + 1, top + 18, left + 7, bottom - 18),
                radius=3,
                fill=accent,
            )
        canvas.alpha_composite(overlay)

    @staticmethod
    def _center_daily_text(
        draw,
        width: int,
        text: str,
        y: int,
        font,
        fill,
        stroke_fill=None,
        stroke_width: int = 0,
    ) -> None:
        box = draw.textbbox((0, 0), text, font=font)
        draw.text(
            ((width - (box[2] - box[0])) // 2, y),
            text,
            font=font,
            fill=fill,
            stroke_width=stroke_width if stroke_fill else 0,
            stroke_fill=stroke_fill,
        )

    def _adaptive_daily_font(
        self,
        draw,
        text: str,
        width: int,
        max_size: int,
        min_size: int,
        max_lines: int,
        bold: bool = False,
    ):
        """正常内容优先用大字号，只在超出目标行数时逐级缩小。"""
        for size in range(max_size, min_size - 1, -1):
            font = self.font(size, bold=bold)
            lines = self._wrap_text(draw, text, font, width)
            if len(lines) <= max_lines:
                return font, lines
        font = self.font(min_size, bold=bold)
        return font, self._wrap_text(draw, text, font, width)

    def _draw_daily_focus(
        self,
        canvas: PILImage.Image,
        icon_id: str,
        rp_value: int,
        center_y: int,
        size: int,
        accent: tuple[int, int, int],
        dark: bool,
    ) -> None:
        if rp_value < 50:
            return

        center_x = canvas.width // 2
        halo = PILImage.new("RGBA", canvas.size, (0, 0, 0, 0))
        halo_draw = ImageDraw.Draw(halo)
        halo_draw.ellipse(
            (
                center_x - size // 2 - 58,
                center_y - size // 2 - 58,
                center_x + size // 2 + 58,
                center_y + size // 2 + 58,
            ),
            fill=(255, 255, 255, 20 if dark else 112),
        )
        halo_draw.ellipse(
            (
                center_x - size // 2 - 28,
                center_y - size // 2 - 28,
                center_x + size // 2 + 28,
                center_y + size // 2 + 28,
            ),
            fill=(*accent, 25),
        )
        canvas.alpha_composite(halo.filter(ImageFilter.GaussianBlur(20)))

        icon = self._load_icon(icon_id, (size, size))
        if icon:
            canvas.alpha_composite(icon, (center_x - size // 2, center_y - size // 2))
            return
        draw = ImageDraw.Draw(canvas)
        error_font = self.font(16)
        self._center_daily_text(
            draw, canvas.width, "等级图加载失败", center_y - 9, error_font, (220, 70, 70, 255)
        )

    def _draw_daily_radial_item(
        self,
        canvas: PILImage.Image,
        field: str,
        text: str,
        label: str,
        x: int,
        y: int,
        width: int,
        side: str,
        font,
        lines: list[str],
        primary,
        stroke_fill=None,
        stroke_width: int = 0,
        surface_fill=(0, 0, 0, 0),
        surface_outline=(0, 0, 0, 0),
    ) -> None:
        draw = ImageDraw.Draw(canvas)
        accent = self.DAILY_FIELD_COLORS.get(field, (100, 116, 139))
        if surface_fill[3] or surface_outline[3]:
            surface_bottom = y + 34 + len(lines) * (font.size + 5)
            self._draw_surface(
                canvas,
                (x - 12, y - 10, x + width + 12, surface_bottom + 8),
                18,
                surface_fill,
                surface_outline,
            )

        label_font = self.font(15, bold=True)
        label_box = draw.textbbox((0, 0), label, font=label_font)
        label_x = x if side == "left" else x + width - (label_box[2] - label_box[0])
        draw.text(
            (label_x, y), label, font=label_font, fill=(*accent, 255),
            stroke_width=stroke_width if stroke_fill else 0, stroke_fill=stroke_fill,
        )
        value_y = y + 27
        for line in lines:
            line_box = draw.textbbox((0, 0), line, font=font)
            line_x = x if side == "left" else x + width - (line_box[2] - line_box[0])
            draw.text(
                (line_x, value_y), line, font=font, fill=primary,
                stroke_width=stroke_width if stroke_fill else 0, stroke_fill=stroke_fill,
            )
            value_y += font.size + 5

    def _draw_daily_long_item(
        self,
        canvas: PILImage.Image,
        field: str,
        text: str,
        label: str,
        x: int,
        y: int,
        width: int,
        font,
        lines: list[str],
        primary,
        title_right: bool = False,
        stroke_fill=None,
    ) -> None:
        draw = ImageDraw.Draw(canvas)
        stroke_width: int = 0
        surface_fill = (0, 0, 0, 0)
        surface_outline = (0, 0, 0, 0)
        accent = self.DAILY_FIELD_COLORS.get(field, (100, 116, 139))
        label_font = self.font(16, bold=True)
        title = f"●  {label}"
        if surface_fill[3] or surface_outline[3]:
            surface_bottom = y + 38 + len(lines) * (font.size + 7)
            self._draw_surface(
                canvas,
                (x - 12, y - 10, x + width + 12, surface_bottom + 8),
                18,
                surface_fill,
                surface_outline,
            )

        title_box = draw.textbbox((0, 0), title, font=label_font)
        title_x = x + width - (title_box[2] - title_box[0]) if title_right else x
        draw.text(
            (title_x, y), title, font=label_font, fill=(*accent, 255),
            stroke_width=stroke_width if stroke_fill else 0, stroke_fill=stroke_fill,
        )
        value_y = y + 31
        for line in lines:
            draw.text(
                (x, value_y), line, font=font, fill=primary,
                stroke_width=stroke_width if stroke_fill else 0, stroke_fill=stroke_fill,
            )
            value_y += font.size + 7

    @staticmethod
    def _credit_notice_data(rp_data: Mapping[str, Any]) -> tuple[str, str, str] | None:
        """Validate the transient receipt once for numeric and text displays."""
        receipt = rp_data.get("access_gate_credit")
        if not isinstance(receipt, Mapping):
            return None
        if (
            receipt.get("date")
            and rp_data.get("date")
            and receipt["date"] != rp_data["date"]
        ):
            return None
        status = receipt.get("status")
        if not isinstance(status, str):
            return None
        if status == "error":
            return status, "", ""
        if status not in {"awarded", "claimed"}:
            return None

        def number(value: Any) -> str:
            if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
                raise ValueError("invalid credit value")
            amount = Decimal(str(value))
            if not amount.is_finite() or abs(amount) > Decimal("1000000000000"):
                raise ValueError("invalid credit value")
            return (
                format(amount.quantize(Decimal("0.000001")), "f")
                .rstrip("0")
                .rstrip(".")
                or "0"
            )

        try:
            balance = number(receipt.get("balance"))
            points = (
                number(receipt.get("awarded_points")) if status == "awarded" else "0"
            )
            if Decimal(points) < 0:
                return None
        except (ValueError, InvalidOperation):
            return None
        return status, balance, points

    @classmethod
    def credit_notice_lines(cls, rp_data: Mapping[str, Any]) -> tuple[str, str] | None:
        """Keep explicit status wording for fallback and LLM text responses."""
        data = cls._credit_notice_data(rp_data)
        if data is None:
            return None
        status, balance, points = data
        if status == "error":
            return "积分登记暂未确认", "请再次 /rp 重试"
        title = f"签到积分 +{points}" if status == "awarded" else "今日积分已领取"
        return title, f"当前积分 {balance}"

    @classmethod
    def credit_notice_numbers(
        cls, rp_data: Mapping[str, Any]
    ) -> tuple[str, str] | None:
        data = cls._credit_notice_data(rp_data)
        if data is None or data[0] == "error":
            return None
        return data[1], data[2]

    def _credit_layout(self, draw, numbers: tuple[str, str], max_width: int) -> dict:
        """Measure the balance, raised increment and unit as one centered group."""
        balance, increment = numbers
        for size in range(28, 11, -1):
            fonts = (
                self.font(size, bold=True),
                self.font(max(10, size * 3 // 5), bold=True),
                self.font(max(12, size * 3 // 4)),
            )
            texts = (balance, f"+{increment}", "积分")
            boxes = [
                draw.textbbox((0, 0), text, font=font, anchor="lt")
                for text, font in zip(texts, fonts)
            ]
            widths = [box[2] - box[0] for box in boxes]
            heights = [box[3] - box[1] for box in boxes]
            total_width = sum(widths) + 7
            if total_width <= max_width:
                break
        rise = max(6, size // 3)
        bottom = rise + heights[0]
        positions = (
            (0, rise),
            (widths[0] + 3, 0),
            (widths[0] + widths[1] + 7, bottom - heights[2]),
        )
        return {
            "width": total_width,
            "height": max(bottom, heights[1]),
            "parts": list(zip(texts, fonts, positions)),
        }

    @staticmethod
    def _draw_credit_notice(canvas, layout, top: int, primary, stroke_fill=None):
        """Only numbers and the unit below the username, without a panel."""
        draw = ImageDraw.Draw(canvas)
        left = (canvas.width - layout["width"]) // 2
        gain_color = (
            (125, 238, 188, 255)
            if stroke_fill and primary[0] > 200
            else (17, 133, 88, 255)
        )
        for index, (text, font, (x, y)) in enumerate(layout["parts"]):
            draw.text(
                (left + x, top + y),
                text,
                font=font,
                anchor="lt",
                fill=gain_color if index == 1 else primary,
                stroke_width=2 if stroke_fill else 0,
                stroke_fill=stroke_fill,
            )

    def _kekezi_background(
        self, scene: Scene, rp_value: int, icon_id: str, width: int
    ) -> PILImage.Image | None:
        """先对齐原画中的评级，再排文字，避免长签文或积分改变图标位置。"""
        canvas = scene.artwork(self.resource_dir, rp_value, width)
        if canvas is None:
            return None

        badge = scene.badge(*canvas.size)
        if badge is None:
            return canvas
        cx, cy, size = badge
        icon = self._load_icon(icon_id, (size, size)) if rp_value >= 50 else None
        if icon:
            canvas.alpha_composite(icon, (cx - icon.width // 2, cy - icon.height // 2))
        elif isinstance(scene, rp_cosmos.CosmicScene):
            ImageDraw.Draw(canvas).text(
                (cx, cy),
                f"RP {rp_value}",
                font=self.font(round(size * 0.34), bold=True),
                anchor="mm",
                fill=scene.accent if rp_value == 0 else "#FFF8FF",
                stroke_width=2,
                stroke_fill="#05020E",
            )
        return canvas

    def _render_cosmos(self, rp_data: Mapping[str, Any]) -> PILImage.Image | None:
        return self._render_kekezi(
            rp_data, rp_cosmos.scene_for_score(int(rp_data["luck_value"]))
        )

    def _render_winter(self, rp_data: Mapping[str, Any]) -> PILImage.Image | None:
        return self._render_kekezi(
            rp_data, rp_winter.scene_for_score(int(rp_data["luck_value"]))
        )

    def _render_gingerbread(self, rp_data: Mapping[str, Any]) -> PILImage.Image | None:
        return self._render_kekezi(
            rp_data,
            rp_winter.scene_for_score(
                int(rp_data["luck_value"]), rp_winter.GINGERBREAD
            ),
        )

    def _render_whale(self, rp_data: Mapping[str, Any]) -> PILImage.Image | None:
        return self._render_kekezi(
            rp_data,
            rp_winter.scene_for_score(int(rp_data["luck_value"]), rp_winter.WHALE),
        )

    def _render_summer(self, rp_data: Mapping[str, Any]) -> PILImage.Image | None:
        return self._render_kekezi(
            rp_data, rp_summer.scene_for_score(int(rp_data["luck_value"]))
        )

    def _render_train(self, rp_data: Mapping[str, Any]) -> PILImage.Image | None:
        return self._render_kekezi(
            rp_data,
            rp_spring.scene_for_score(rp_spring.TRAIN, int(rp_data["luck_value"])),
        )

    def _render_garden(self, rp_data: Mapping[str, Any]) -> PILImage.Image | None:
        return self._render_kekezi(
            rp_data,
            rp_spring.scene_for_score(rp_spring.GARDEN, int(rp_data["luck_value"])),
        )

    def _render_rabbit(self, rp_data: Mapping[str, Any]) -> PILImage.Image | None:
        return self._render_kekezi(
            rp_data,
            rp_spring.scene_for_score(rp_spring.RABBIT, int(rp_data["luck_value"])),
        )

    def _render_maple(self, rp_data: Mapping[str, Any]) -> PILImage.Image | None:
        return self._render_kekezi(
            rp_data,
            rp_autumn.scene_for_score(rp_autumn.MAPLE, int(rp_data["luck_value"])),
        )

    def _render_chestnut(self, rp_data: Mapping[str, Any]) -> PILImage.Image | None:
        return self._render_kekezi(
            rp_data,
            rp_autumn.scene_for_score(rp_autumn.CHESTNUT, int(rp_data["luck_value"])),
        )

    def _render_moon(self, rp_data: Mapping[str, Any]) -> PILImage.Image | None:
        return self._render_kekezi(
            rp_data,
            rp_autumn.scene_for_score(rp_autumn.MOON, int(rp_data["luck_value"])),
        )

    def _render_kekezi(
        self, rp_data: Mapping[str, Any], scene: Scene
    ) -> PILImage.Image | None:
        """左右两列避开双手。用户名、积分和长文只向插画下方延伸。"""
        score = int(rp_data["luck_value"])
        icon_id = str(rp_data.get("rp_id") or self.rank_catalog.for_score(score).icon)
        art = self._kekezi_background(
            scene, score, icon_id, max(960, self.canvas_width)
        )
        if art is None:
            return None
        width, top = art.size
        fields, labels = self._daily_fields(rp_data)
        seasonal = isinstance(scene, rp_kekezi.SeasonalScene)
        if seasonal:
            ink = (17, 41, 70) if scene.daylight else (244, 250, 255)
            shadow = scene.background if scene.daylight else "#020A1C"
        else:
            ink = (226, 226, 235) if score == 0 else (250, 250, 255)
            shadow = (1, 2, 11)
        measure = ImageDraw.Draw(art)
        items = []
        placed = set()
        pairs = (
            ("fortune_text", "color"),
            ("advice_do", "advice_dont"),
            ("taiko_bpm", "taiko_stars"),
            ("taiko_advice", "today_events"),
        )
        for row, pair in enumerate(pairs):
            for side, field in enumerate(pair):
                if field not in fields:
                    continue
                bottom = row == 3
                if bottom:
                    span, x, y = round(width * 0.32), round(width * 0.185), top + 34
                else:
                    span_ratio, x_ratio, y = scene.column_layout(side, row, top)
                    span, x = round(width * span_ratio), round(width * x_ratio)
                text = fields[field]
                if seasonal and field in {"advice_do", "advice_dont"}:
                    text = scene.advice_breaks.get(text, text)
                if field in {"taiko_bpm", "taiko_stars"}:
                    text = text.replace("：", "\n", 1)
                # 只差几个字时适当缩小字号，避免最后一个字单独占一行。
                single = (
                    "\n" not in text
                    and measure.textlength(text, font=self.font(20, bold=True)) <= span
                )
                font, lines = self._adaptive_daily_font(
                    measure,
                    text,
                    span,
                    23 if bottom else 25,
                    18,
                    1 if single else 2,
                    bold=True,
                )
                if not bottom and len(lines) > 2:
                    continue
                if seasonal and "\n" not in text and len(lines) == 2:
                    lines = rp_kekezi.balance_lines(measure, font, span, lines)
                items.append((field, x if side == 0 else width - x, y, font, lines))
                placed.add(field)

        name = f"Hi，{rp_data.get('user_name') or '???'}"
        name_font, name_lines = self._adaptive_daily_font(
            measure, name, width // 4, 24, 15, 2, bold=True
        )
        numbers = self.credit_notice_numbers(rp_data)
        credit = self._credit_layout(measure, numbers, width // 4) if numbers else None
        credit_y = top + 57 + len(name_lines) * (name_font.size + 5)
        date_y = credit_y + (credit["height"] + 15 if credit else 8)
        end = max(
            [date_y + 25]
            + [y + 26 + len(lines) * (font.size + 5) for _, _, y, font, lines in items]
        )
        for field in fields:
            if field in placed:
                continue
            font, lines = self._adaptive_daily_font(
                measure, fields[field], width - 80, 23, 18, 3, bold=True
            )
            items.append((field, width // 2, end + 20, font, lines))
            end += 48 + len(lines) * (font.size + 5)

        canvas = PILImage.new("RGBA", (width, end + 6), scene.background)
        canvas.paste(scene.shade_for_text(art))
        draw = ImageDraw.Draw(canvas)
        label_font = self.font(19, bold=True)
        for field, x, y, font, lines in items:
            label = labels[field]
            accent = scene.accent
            if score == 100:
                rgb = self.DAILY_FIELD_COLORS.get(field, (148, 183, 239))
                accent = (
                    tuple(round(channel * 0.70) for channel in rgb)
                    if seasonal and scene.daylight
                    else tuple(146 + round(channel * 0.45) for channel in rgb)
                )
            label_half = round(measure.textlength(label, font=label_font) / 2)
            for sign in (-1, 1):
                dx = x + sign * (label_half + 16)
                draw.polygon(
                    [
                        (dx, y - 5),
                        (dx + 2, y - 1),
                        (dx + 6, y),
                        (dx + 2, y + 1),
                        (dx, y + 5),
                        (dx - 2, y + 1),
                        (dx - 6, y),
                        (dx - 2, y - 1),
                    ],
                    accent,
                )
                draw.line((dx, y, dx + sign * 26, y), fill=accent)
            draw.text(
                (x, y),
                label,
                font=label_font,
                fill=accent,
                anchor="mm",
                stroke_width=1,
                stroke_fill=shadow,
            )
            for i, line in enumerate(lines):
                draw.text(
                    (x, y + 34 + i * (font.size + 5)),
                    line,
                    font=font,
                    fill=ink,
                    anchor="mm",
                    stroke_width=1,
                    stroke_fill=shadow,
                )

        footer_score = seasonal or score >= 50
        if footer_score:
            draw.text(
                (width // 2, top + 5),
                f"RP {score}",
                font=self.font(48, bold=True),
                anchor="mm",
                fill=ink,
                stroke_width=3,
                stroke_fill=scene.background,
            )
        draw.text(
            (width // 2, top + (38 if footer_score else 25)),
            scene.name,
            font=self.font(19 if footer_score else 36, bold=True),
            fill=scene.accent,
            anchor="mm",
        )
        for i, line in enumerate(name_lines):
            draw.text(
                (width // 2, top + 65 + i * (name_font.size + 5)),
                line,
                font=name_font,
                fill=ink,
                anchor="mm",
            )
        if credit:
            self._draw_credit_notice(canvas, credit, credit_y, ink, shadow)
        draw.text(
            (width // 2, date_y),
            self._display_date(rp_data),
            font=self.font(16, bold=True),
            fill=scene.accent,
            anchor="mm",
        )
        return canvas

    @staticmethod
    def _display_date(rp_data: Mapping[str, Any]) -> str:
        return str(rp_data.get("date") or datetime.now(CHINA_TZ).date()).replace(
            "-", "."
        )

    def _render_default(self, rp_data: Mapping[str, Any]) -> PILImage.Image:
        rp_value = int(rp_data["luck_value"])
        rank = self.rank_catalog.for_score(rp_value)
        icon_id = str(rp_data.get("rp_id") or rank.icon)
        user_name = str(rp_data.get("user_name") or "???")
        fields, labels = self._daily_fields(rp_data)

        width = max(960, self.canvas_width)
        center_x = width // 2
        center_y = 260
        logo_size = 238
        side_margin = 38
        center_gap = logo_size // 2 + 70
        side_width = center_x - center_gap - side_margin
        long_top = center_y + logo_size // 2 + 48
        long_gap = 44
        long_width = (width - side_margin * 2 - long_gap) // 2
        today_x = center_x + logo_size // 2 + 18
        today_width = width - side_margin - today_x

        measure = ImageDraw.Draw(PILImage.new("RGB", (width, 8), "white"))
        greeting_font, greeting_lines = self._adaptive_daily_font(
            measure, f"Hi，{user_name}", logo_size + 90, 18, 14, 2
        )
        greeting_top = center_y + logo_size // 2 + 12
        numbers = self.credit_notice_numbers(rp_data)
        credit_layout = self._credit_layout(measure, numbers, logo_size + 90) if numbers else None
        credit_top = 0
        if credit_layout:
            last_line = greeting_lines[min(2, len(greeting_lines)) - 1]
            last_top = greeting_top + (min(2, len(greeting_lines)) - 1) * (greeting_font.size + 5)
            greeting_bottom = last_top + measure.textbbox((0, 0), last_line, font=greeting_font)[3]
            credit_top = greeting_bottom + 10
            long_top = max(long_top, credit_top + credit_layout["height"] + 16)
        radial_pairs = (
            ("fortune_text", "color"),
            ("advice_do", "advice_dont"),
            ("taiko_bpm", "taiko_stars"),
        )
        row_offsets = (-116, -12, 92)
        radial_specs: list[dict[str, Any]] = []
        overflow_fields: list[str] = []
        radial_known = {field for pair in radial_pairs for field in pair}
        for row_offset, pair in zip(row_offsets, radial_pairs):
            for side, field in zip(("left", "right"), pair):
                if field not in fields:
                    continue
                font, lines = self._adaptive_daily_font(
                    measure, fields[field], side_width, 26, 18, 2
                )
                if len(lines) > 2:
                    overflow_fields.append(field)
                    continue
                radial_specs.append(
                    {
                        "field": field,
                        "side": side,
                        "x": side_margin if side == "left" else center_x + center_gap,
                        "y": center_y + row_offset - 24,
                        "font": font,
                        "lines": lines,
                    }
                )

        bottom_specs: list[dict[str, Any]] = []
        bottom_edges: list[int] = []
        for field, x, field_width, title_right in (
            ("taiko_advice", side_margin, long_width, False),
            ("today_events", today_x, today_width, True),
        ):
            if field not in fields:
                continue
            font, lines = self._adaptive_daily_font(
                measure, fields[field], field_width, 27, 18, 3
            )
            spec = {
                "field": field,
                "x": x,
                "y": long_top,
                "width": field_width,
                "font": font,
                "lines": lines,
                "title_right": title_right,
            }
            bottom_specs.append(spec)
            bottom_edges.append(long_top + 31 + len(lines) * (font.size + 7))

        handled = radial_known | {"taiko_advice", "today_events"}
        extra_fields = overflow_fields + [
            field for field in fields if field not in handled and field not in overflow_fields
        ]
        extra_y = max(bottom_edges, default=long_top) + (18 if bottom_edges else 0)
        extra_width = width - side_margin * 2
        for field in extra_fields:
            font, lines = self._adaptive_daily_font(
                measure, fields[field], extra_width, 27, 18, 3
            )
            bottom_specs.append(
                {
                    "field": field,
                    "x": side_margin,
                    "y": extra_y,
                    "width": extra_width,
                    "font": font,
                    "lines": lines,
                    "title_right": False,
                }
            )
            extra_y += 31 + len(lines) * (font.size + 7) + 18
            bottom_edges.append(extra_y - 18)

        content_bottom = max(bottom_edges, default=long_top)
        height = max(520, content_bottom + 75)
        size = (width, height)
        is_static = rp_value == 0
        is_rainbow = rp_value == 100
        if is_rainbow:
            canvas = self._rainbow_background(size)
        elif is_static:
            canvas = self._static_background(size, seed=20260813)
        else:
            canvas = self._soft_background(size)

        rank_rgb = self._rank_rgb(rank.color)
        if is_static:
            primary = (246, 248, 250, 255)
            secondary = (210, 218, 227, 255)
            score_color = (248, 250, 252, 255)
            stroke_fill = (0, 0, 0, 215)
        elif is_rainbow:
            primary = (20, 27, 39, 255)
            secondary = (62, 72, 89, 255)
            score_color = (18, 24, 35, 255)
            stroke_fill = (255, 255, 255, 205)
        else:
            primary = (24, 32, 45, 255)
            secondary = (88, 101, 120, 255)
            score_color = (*rank_rgb, 255)
            stroke_fill = None

        draw = ImageDraw.Draw(canvas)
        meta_font = self.font(13, bold=True)
        brand = "TAIKO DAILY"
        current_date = self._display_date(rp_data)
        date_box = draw.textbbox((0, 0), current_date, font=meta_font)
        draw.text(
            (30, 25), brand, font=meta_font, fill=secondary,
            stroke_width=2 if stroke_fill else 0, stroke_fill=stroke_fill,
        )
        draw.text(
            (width - 30 - (date_box[2] - date_box[0]), 25),
            current_date,
            font=meta_font,
            fill=secondary,
            stroke_width=2 if stroke_fill else 0,
            stroke_fill=stroke_fill,
        )

        self._draw_daily_focus(
            canvas, icon_id, rp_value, center_y, logo_size, rank_rgb, is_static
        )
        draw = ImageDraw.Draw(canvas)
        score_font = self.font(30, bold=True)
        logo_top = center_y - logo_size // 2
        self._center_daily_text(
            draw, width, f"RP {rp_value}", logo_top - 45, score_font, score_color, stroke_fill
        )
        greeting_y = greeting_top
        for line in greeting_lines[:2]:
            self._center_daily_text(
                draw, width, line, greeting_y, greeting_font, secondary, stroke_fill
            )
            greeting_y += greeting_font.size + 5

        for spec in radial_specs:
            field = spec["field"]
            self._draw_daily_radial_item(
                canvas,
                field,
                fields[field],
                labels[field],
                spec["x"],
                spec["y"],
                side_width,
                spec["side"],
                spec["font"],
                spec["lines"],
                primary,
                stroke_fill,
            )

        for spec in bottom_specs:
            field = spec["field"]
            self._draw_daily_long_item(
                canvas,
                field,
                fields[field],
                labels[field],
                spec["x"],
                spec["y"],
                spec["width"],
                spec["font"],
                spec["lines"],
                primary,
                spec["title_right"],
                stroke_fill,
            )

        if credit_layout:
            self._draw_credit_notice(
                canvas, credit_layout, credit_top, primary, stroke_fill
            )

        draw = ImageDraw.Draw(canvas)
        footer_font = self.font(12, bold=True)
        footer_y = height - 35
        footer_left = "TAIKO RP · DAILY FORTUNE"
        version_text = f"CONTENT V{int(rp_data.get('content_schema_version', 1))}"
        version_box = draw.textbbox((0, 0), version_text, font=footer_font)
        draw.text(
            (32, footer_y),
            footer_left,
            font=footer_font,
            fill=secondary,
            stroke_width=2 if stroke_fill else 0,
            stroke_fill=stroke_fill,
        )
        draw.text(
            (width - 32 - (version_box[2] - version_box[0]), footer_y),
            version_text,
            font=footer_font,
            fill=secondary,
            stroke_width=2 if stroke_fill else 0,
            stroke_fill=stroke_fill,
        )
        return canvas

    # 键与 _conf_schema.json 的 GLOBAL_THEME.options 一致。缺少主题资源时返回 None。
    THEME_RENDERERS: ClassVar[
        dict[str, Callable[[RpImageRenderer, Mapping[str, Any]], PILImage.Image | None]]
    ] = {
        DEFAULT_THEME: _render_default,
        COSMOS_THEME: _render_cosmos,
        WINTER_THEME: _render_winter,
        WINTER_GINGERBREAD_THEME: _render_gingerbread,
        WINTER_WHALE_THEME: _render_whale,
        SUMMER_THEME: _render_summer,
        SPRING_TRAIN_THEME: _render_train,
        SPRING_GARDEN_THEME: _render_garden,
        SPRING_RABBIT_THEME: _render_rabbit,
        AUTUMN_MAPLE_THEME: _render_maple,
        AUTUMN_CHESTNUT_THEME: _render_chestnut,
        AUTUMN_MOON_THEME: _render_moon,
    }

    @property
    def global_theme(self) -> str:
        """每次出图读取插件配置，群聊、私聊和工具调用共享同一主题。"""
        if (
            "GLOBAL_THEME" not in self._config
            and self._config.get("USE_KEKEZI_BACKGROUND") is True
        ):
            return self.COSMOS_THEME
        theme = self._config.get("GLOBAL_THEME")
        if isinstance(theme, str) and theme in self.THEME_RENDERERS:
            return theme
        return self.DEFAULT_THEME

    def render_rp_image(
        self,
        rp_data: Mapping[str, Any],
        output_path: str | Path | None = None,
        *,
        theme: str | None = None,
    ) -> Path:
        """显式主题只供本次绘制使用，不修改共享配置或当天记录。"""
        if theme is None:
            theme = rp_themes.draw_theme(self._config, self.global_theme)
        # 限定插画只由农历规则或显式预览选中，不加入常驻的全局主题。
        festival = rp_festivals.BY_KEY.get(theme)
        if festival:
            scene = rp_newyear.scene_for_score(
                festival.asset, int(rp_data["luck_value"])
            )
            canvas = self._render_kekezi(rp_data, scene)
        else:
            canvas = self.THEME_RENDERERS[theme](self, rp_data)
        if canvas is None:
            canvas = self._render_default(rp_data)
        return self._save(canvas, output_path)
