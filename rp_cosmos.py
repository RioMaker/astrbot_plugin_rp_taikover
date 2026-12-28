"""可可子宇宙主题。星体位置跟随原画，独立于卡片下方的文字高度。"""

from __future__ import annotations

from itertools import pairwise
from pathlib import Path

from PIL import Image, ImageEnhance

if __package__:
    from .rp_kekezi import Scene
else:
    from rp_kekezi import Scene


class CosmicScene(Scene):
    def artwork(self, resource_dir: Path, score: int, width: int) -> Image.Image | None:
        art = self.load(resource_dir / "background" / "cosmos", width)
        if art is None:
            return None
        return stellar_light(art, score).convert("RGBA")

    def shade_for_text(self, art: Image.Image) -> Image.Image:
        return self._tint(art, opacity=158 if self.asset == "bang" else 183)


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
    return scene_for_score(score).artwork(resource_dir, score, width)
