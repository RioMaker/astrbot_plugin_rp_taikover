"""可可子宇宙主题。星体位置跟随原画，独立于卡片下方的文字高度。"""

from __future__ import annotations

from dataclasses import dataclass
from itertools import pairwise
from pathlib import Path

from PIL import Image, ImageChops, ImageEnhance


@dataclass(frozen=True)
class CosmicScene:
    max_rp: int
    asset: str
    name: str
    # 原画尺寸为 1672 × 941，坐标指图标或文字的中心。低分数字略高于吸积盘。
    orb: tuple[int, int, int]
    accent: str
    night: str

    def badge(self, width: int, height: int) -> tuple[int, int, int]:
        x, y, size = self.orb
        return (
            round(x * width / 1672),
            round(y * height / 941),
            round(size * height / 941),
        )


SCENES = (
    CosmicScene(0, "zero", "宇宙寂灭", (838, 680, 210), "#C8C8D3", "#030305"),
    CosmicScene(24, "abyss", "黑洞", (926, 642, 210), "#D6B3FF", "#0C0616"),
    CosmicScene(49, "ember", "原恒星", (757, 630, 224), "#FFB6A1", "#160812"),
    CosmicScene(79, "sun", "恒星", (901, 671, 248), "#FFDA89", "#170B0B"),
    CosmicScene(99, "neutron", "中子星", (924, 678, 245), "#95E8FF", "#050B24"),
    CosmicScene(100, "bang", "宇宙大爆炸", (714, 661, 253), "#FFE393", "#11082B"),
)


def scene_for_score(score: int) -> CosmicScene:
    if not 0 <= score <= 100:
        raise ValueError("RP 必须在 0 到 100 之间")
    return next(scene for scene in SCENES if score <= scene.max_rp)


def stellar_light(art: Image.Image, score: int) -> Image.Image:
    """同一幅画内随分数连续提升曝光和饱和度，光色由暗紫过渡到金红、蓝白。"""
    if score in (0, 100):
        return art
    # 对整幅画做逐通道映射，避免两个姿势直接交叠形成重影。
    stops = (
        (1, (0.57, 0.53, 0.74)),
        (25, (0.87, 0.71, 0.84)),
        (50, (1.00, 0.87, 0.79)),
        (70, (1.02, 0.98, 0.93)),
        (99, (0.98, 1.04, 1.09)),
    )
    for (lo, cold), (hi, hot) in pairwise(stops):
        if lo <= score <= hi:
            t = (score - lo) / (hi - lo)
            gains = [a + t * (b - a) for a, b in zip(cold, hot)]
            break
    power = (score - 1) / 98
    gamma = 1.22 - 0.34 * power
    levels = [255 * (value / 255) ** gamma for value in range(256)]
    art = art.point([min(255, round(v * gain)) for gain in gains for v in levels])
    return ImageEnhance.Color(art).enhance(0.64 + 0.45 * power)


def load_sky(resource_dir: Path, score: int, width: int) -> Image.Image | None:
    scene = scene_for_score(score)
    try:
        with Image.open(
            resource_dir / "background" / "cosmos" / f"{scene.asset}.jpg"
        ) as source:
            height = round(width * source.height / source.width)
            art = source.convert("RGB").resize(
                (width, height), Image.Resampling.LANCZOS
            )
    except OSError:
        return None
    return stellar_light(art, score).convert("RGBA")


def shade_for_text(art: Image.Image, scene: CosmicScene) -> Image.Image:
    """仅压暗两侧文字区，在底部渐隐，保留中央的脸、星体和双手。"""
    width, height = art.size
    # 先生成一维蒙版，避免在 Python 中逐像素处理整幅插画。
    side = Image.new("L", (width, 1))
    opacity = 158 if scene.asset == "bang" else 183
    side.putdata(
        [
            round(
                opacity
                * max(0, min(1, (0.298 - min(x, width - 1 - x) / width) / 0.085))
            )
            for x in range(width)
        ]
    )
    vertical = Image.new("L", (1, height))
    vertical.putdata(
        [
            round(255 * min(1, y / (0.20 * height), (height - y) / (0.22 * height)))
            for y in range(height)
        ]
    )
    shade = ImageChops.multiply(side.resize(art.size), vertical.resize(art.size))
    foot = Image.new("L", (1, height))
    foot.putdata(
        [
            round(255 * max(0, (y / (height - 1) - 0.87) / 0.13) ** 1.5)
            for y in range(height)
        ]
    )
    shade = ImageChops.screen(shade, foot.resize(art.size))
    return Image.composite(Image.new("RGBA", art.size, scene.night), art, shade)
