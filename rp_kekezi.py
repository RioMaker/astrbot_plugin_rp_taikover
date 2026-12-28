"""可可子主题共用的原画坐标、缩放与文字衬底。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageChops


@dataclass(frozen=True)
class Scene:
    max_rp: int
    asset: str
    name: str
    # 以 1672 × 941 为参考，记录评级或分数的中心与边长。None 表示画面中央留空。
    orb: tuple[int, int, int] | None
    accent: str
    background: str

    def badge(self, width: int, height: int) -> tuple[int, int, int] | None:
        if self.orb is None:
            return None
        x, y, size = self.orb
        return (
            round(x * width / 1672),
            round(y * height / 941),
            round(size * height / 941),
        )

    def load(
        self, folder: Path, width: int, height: int | None = None
    ) -> Image.Image | None:
        try:
            with Image.open(folder / f"{self.asset}.jpg") as source:
                if height is None:
                    height = round(width * source.height / source.width)
                return source.convert("RGB").resize(
                    (width, height), Image.Resampling.LANCZOS
                )
        except OSError:
            return None

    def _tint(
        self,
        art: Image.Image,
        *,
        opacity: int,
        extent: float = 0.298,
        feather: float = 0.085,
        top_fade: float = 0.20,
        foot_start: float = 0.87,
    ) -> Image.Image:
        """只在两侧加文字衬底，底部渐隐。中央的脸、双手和评级保持原色。"""
        width, height = art.size
        # 先生成一维蒙版，避免在 Python 中逐像素处理整幅插画。
        side = Image.new("L", (width, 1))
        side.putdata(
            [
                round(
                    opacity
                    * max(0, min(1, (extent - min(x, width - 1 - x) / width) / feather))
                )
                for x in range(width)
            ]
        )
        vertical = Image.new("L", (1, height))
        vertical.putdata(
            [
                round(
                    255
                    * min(1, y / (top_fade * height), (height - y) / (0.22 * height))
                )
                for y in range(height)
            ]
        )
        shade = ImageChops.multiply(side.resize(art.size), vertical.resize(art.size))
        foot = Image.new("L", (1, height))
        foot.putdata(
            [
                round(
                    255
                    * max(0, (y / (height - 1) - foot_start) / (1 - foot_start)) ** 1.5
                )
                for y in range(height)
            ]
        )
        shade = ImageChops.screen(shade, foot.resize(art.size))
        return Image.composite(Image.new("RGBA", art.size, self.background), art, shade)
