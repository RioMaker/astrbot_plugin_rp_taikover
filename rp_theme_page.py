"""AstrBot 内置页面接口。只读取和更新主题相关的插件配置。"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
from datetime import datetime

if __package__:
    from . import rp_festivals
    from . import rp_themes as themes
    from .rp_theme_gallery import render_gallery
else:
    import rp_festivals
    import rp_themes as themes
    from rp_theme_gallery import render_gallery


def _time(value: object) -> datetime:
    if value is None:
        return datetime.now(themes.CHINA_TZ)
    if isinstance(value, str):
        try:
            local = datetime.fromisoformat(value)
            if (
                not local.tzinfo
                and value
                in (
                    local.isoformat(timespec="minutes"),
                    local.isoformat(timespec="seconds"),
                )
                and 1900 <= local.year <= 2100
            ):
                return local.replace(tzinfo=themes.CHINA_TZ)
        except ValueError:
            pass
    raise ValueError("请使用 1900 至 2100 年间的北京时间。")


def _draft(data: object, config) -> tuple[bool, bool, dict]:
    if not isinstance(data, dict) or type(data.get("enabled")) is not bool:
        raise ValueError("请选择是否开启季节模式。")
    festivals = data.get("festival_enabled", themes.festival_mode(config))
    if type(festivals) is not bool:
        raise ValueError("请选择是否开启节日模式。")
    plan = themes.validate_plan(data.get("plan"))
    # 旧页面只提交自己认识的字段，不能借此重新开放已关闭的主题。
    for field in ("festivals", "public_themes"):
        if field not in data["plan"]:
            plan[field] = themes.read_plan(config)[field]
    return data["enabled"], festivals, plan


def _preview(
    plan: dict,
    enabled: bool,
    festival_enabled: bool,
    fallback: str,
    when: datetime,
    year: int | None = None,
) -> dict:
    if year is None:
        year = min(2100, rp_festivals.upcoming_year(when.date()))
    if type(year) is not int or not 1900 <= year <= 2100:
        raise ValueError("请选择 1900 至 2100 年间的春节。")
    schedule = rp_festivals.schedule(year)
    result = themes.resolve(
        plan, enabled, fallback, when, festival_enabled=festival_enabled
    )
    result["theme_list"] = themes.theme_list(result["public_themes"], result["themes"])
    result["calendar"] = {
        "year": schedule.year,
        "zodiac": schedule.zodiac,
        "dates": {
            key: [d.isoformat() for d in days] for key, days in schedule.dates.items()
        },
    }
    result["terms"] = {
        key: start.strftime("%Y-%m-%d %H:%M:%S")
        for key, start in themes.season_starts(when.year).items()
    }
    return result


class ThemePage:
    def __init__(self, config, renderer):
        self.config = config
        self.renderer = renderer
        self._lock = asyncio.Lock()

    def register(self, context, plugin_name: str) -> None:
        path = f"/{plugin_name}/themes"
        context.register_web_api(path, self.get, ["GET"], "查看 RP 主题安排")
        context.register_web_api(
            path + "/preview", self.preview, ["POST"], "预览指定时间的 RP 主题"
        )
        context.register_web_api(
            path + "/save", self.save, ["POST"], "保存 RP 主题安排"
        )

    def revision(self) -> str:
        data = [
            self.renderer.global_theme,
            self.config.get("SEASON_MODE", False),
            themes.festival_mode(self.config),
            self.config.get("THEME_SCHEDULE", ""),
        ]
        return hashlib.sha256(json.dumps(data).encode()).hexdigest()

    def state(self) -> dict:
        now = _time(None)
        enabled = self.config.get("SEASON_MODE") is True
        festival_enabled = themes.festival_mode(self.config)
        warning = ""
        try:
            plan = themes.read_plan(self.config)
        except (ValueError, TypeError, RecursionError):
            warning = "已保存的规则无法读取，目前沿用全局主题。下方展示初始方案，保存后将覆盖原规则。"
            plan = themes.default_plan()
        fallback = self.renderer.global_theme
        # 损坏的排期不会开放手动代号。编辑区仍提供可恢复的初始方案。
        current = _preview(
            {**plan, "public_themes": []} if warning else plan,
            enabled and not warning,
            festival_enabled and not warning,
            fallback,
            now,
        )
        return {
            "enabled": enabled,
            "festival_enabled": festival_enabled,
            "plan": plan,
            "warning": warning,
            "revision": self.revision(),
            "fallback": fallback,
            "themes": [
                {"code": code, "key": key, "name": name}
                for code, (key, name) in themes.RP_THEMES.items()
            ],
            "festivals": [
                {
                    "key": f.key,
                    "code": f.code,
                    "name": f.name,
                    "lunar": f.lunar,
                    "custom": f.custom,
                    "zodiac": f.zodiac,
                }
                for f in rp_festivals.FESTIVALS
            ],
            "current": current,
        }

    async def get(self):
        from astrbot.api.web import json_response

        async with self._lock:
            return json_response(self.state())

    async def preview(self):
        from astrbot.api.web import error_response, json_response, request

        data = await request.json(default={})
        try:
            enabled, festivals, plan = _draft(data, self.config)
            when = _time(data.get("when"))
            result = _preview(
                plan,
                enabled,
                festivals,
                self.renderer.global_theme,
                when,
                data.get("festival_year"),
            )
            # 只在管理员主动预览图片时生成，常规勾选和每分钟刷新仍返回轻量数据。
            if data.get("gallery") is True and result["public_themes"]:
                image = await asyncio.to_thread(render_gallery, self.renderer, result)
                result["gallery"] = base64.b64encode(image).decode("ascii")
        except (TypeError, ValueError) as exc:
            return error_response(str(exc))
        return json_response(result)

    async def save(self):
        from astrbot.api import logger
        from astrbot.api.web import error_response, json_response, request

        data = await request.json(default={})
        try:
            enabled, festivals, plan = _draft(data, self.config)
        except (TypeError, ValueError) as exc:
            return error_response(str(exc))
        async with self._lock:
            if data.get("revision") != self.revision():
                return error_response(
                    "配置已在别处修改，请重新载入后再编辑。", status_code=409
                )
            changes = {
                "SEASON_MODE": enabled,
                "FESTIVAL_MODE": festivals,
                "THEME_SCHEDULE": json.dumps(
                    plan, ensure_ascii=False, separators=(",", ":")
                ),
            }
            before = {k: self.config[k] for k in changes if k in self.config}
            self.config.update(changes)
            try:
                await asyncio.to_thread(self.config.save_config)
            except (OSError, ValueError, TypeError, RuntimeError):
                for key in changes.keys() - before.keys():
                    self.config.pop(key, None)
                self.config.update(before)
                logger.exception("保存 RP 主题安排失败")
                return error_response("写入配置失败，已保留原设置。", status_code=500)
            return json_response(self.state())
