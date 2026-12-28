import asyncio
import hashlib
import math
import random
import time
import urllib.request
from calendar import monthrange
from datetime import date
from pathlib import Path

import astrbot.api.message_components as Comp
from astrbot.api import logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.event.filter import PermissionType
from astrbot.api.star import Context, Star, StarTools, register
from astrbot.core import AstrBotConfig

if __package__:
    from . import rp_festivals, rp_themes
    from .rp_core import (
        ContentStore,
        LuckDatabase,
        RankCatalog,
        migrate_legacy_database,
        select_content_path,
        validate_query_limit,
    )
    from .rp_renderer_effects import RpImageRenderer
    from .rp_theme_page import ThemePage
else:  # 兼容直接运行源码进行本地调试
    import rp_festivals
    import rp_themes
    from rp_core import (
        ContentStore,
        LuckDatabase,
        RankCatalog,
        migrate_legacy_database,
        select_content_path,
        validate_query_limit,
    )
    from rp_renderer_effects import RpImageRenderer
    from rp_theme_page import ThemePage


BASE_DIR = Path(__file__).resolve().parent
PLUGIN_DATA_DIR_NAME = "astrbot_plugin_taiko_rp"
DB_FILENAME = "luck_records_advanced.db"
LEGACY_DB_PATH = BASE_DIR / DB_FILENAME
HISTORY_FORWARD_MAX_NODES = 100
RP_THEMES = rp_themes.RP_THEMES

INTRO_INFO = [
    "小咚祈祷中...",
    "小咔祈祷中...",
    "通关祈祷中...",
    "全连祈祷中...",
    "全良祈祷中...",
    "超级 combo 祈祷中...别断了...",
    "满分之梦祈祷中...求个好运气...",
    "太鼓之魂祈祷中...请给我好运...",
    "音符流畅祈祷中...求个完美音符...",
    "鼓声低语中...命运的回响已起...",
    "节奏涌动中...无尽的波动在召唤...",
    "灵魂共振中...节奏与我同在...",
]


def _migrate_legacy_theme(config: AstrBotConfig) -> None:
    """AstrBot 会先补齐新键的默认值，旧开关仅在首次升级时生效。"""
    if config.get("USE_KEKEZI_BACKGROUND") is not True:
        return
    if config.get("GLOBAL_THEME") in (None, RpImageRenderer.DEFAULT_THEME):
        config["GLOBAL_THEME"] = RpImageRenderer.COSMOS_THEME
    config["USE_KEKEZI_BACKGROUND"] = False
    if not hasattr(config, "save_config"):
        return
    try:
        config.save_config()
    except OSError as exc:
        logger.warning(f"taiko_rp：本次已切换主题，未能保存迁移后的配置（{exc}）")


@register("taiko_rp", "Rio", "测一下 taiko 人品", "0.14.0")
class taikoRP(Star):
    """每日 RP、历史统计与可扩展宜忌内容库。"""

    def __init__(self, context: Context, config: AstrBotConfig):
        super().__init__(context)
        self.config = config
        _migrate_legacy_theme(config)
        self.admins_id = {
            str(value) for value in context.get_config().get("admins_id", [])
        }

        self.plugin_dir = Path(__file__).resolve().parent
        # AstrBot 官方规范要求持久化文件位于 data/plugin_data/{plugin_name}，
        # 该目录不会在普通的插件更新或卸载重装中随源码目录一起删除。
        self.plugin_data_dir = StarTools.get_data_dir(PLUGIN_DATA_DIR_NAME)
        self.resource_dir = self.plugin_dir / "resource"
        self.image_dir = self.resource_dir / "image"
        self.plugin_data_dir.mkdir(parents=True, exist_ok=True)

        database_path = self.plugin_data_dir / DB_FILENAME
        if migrate_legacy_database(LEGACY_DB_PATH, database_path):
            logger.info(
                f"taiko_rp：已将旧数据库从插件目录迁移到持久层：{database_path}"
            )

        self.rank_catalog = RankCatalog.from_file(self.resource_dir / "ranks.json")
        self.content_path = select_content_path(self.resource_dir)
        self.content_store = ContentStore.from_file(self.content_path)
        self.database = LuckDatabase(database_path, self.content_store)
        self.database.init()
        self.renderer = RpImageRenderer(self.resource_dir, self.rank_catalog, config)
        if hasattr(context, "register_web_api"):
            self.theme_page = ThemePage(config, self.renderer)
            self.theme_page.register(context, PLUGIN_DATA_DIR_NAME)
        logger.info("taiko_rp：数据库、内容库与图片渲染器初始化完成")

    def _decorate_record(self, record: dict, user_name: str) -> dict:
        result = dict(record)
        result["rp_id"] = self.rank_catalog.result_icon_for_score(result["luck_value"])
        result["user_name"] = user_name
        return result

    def _format_record_text(self, record: dict) -> str:
        """保留抽取时的全部字段及版本标签，供聊天模型和历史命令读取。"""
        rank = self.rank_catalog.for_score(record["luck_value"])
        lines = [f"{record['date']}：RP {record['luck_value']} / {rank.name}"]
        labels = record.get("content_labels", {})
        lines.extend(
            f"{labels.get(key, key)}：{value}"
            for key, value in record.get("content_fields", {}).items()
        )
        notice = RpImageRenderer.credit_notice_lines(record)
        if notice:
            lines.extend(notice)
        return "\n".join(lines)

    async def _get_today_rp_record(self, event: AstrMessageEvent) -> dict:
        """命令和 LLM 共用抽取、每日复用及群成员登记流程。"""
        user_id = str(event.get_sender_id())
        record = await asyncio.to_thread(self.database.get_or_create_today, user_id)
        group_scope = self._group_scope(event)
        if group_scope:
            try:
                await asyncio.to_thread(
                    self.database.track_group_member,
                    group_scope,
                    user_id,
                    event.get_sender_name(),
                    self._sender_avatar_url(event),
                    date_string=record["date"],
                )
            except Exception:
                logger.exception("记录群 RP 排行榜成员失败")
        return record

    def _get_statistics_data(self, user_id: str) -> tuple[list[dict], dict[str, int]]:
        records = self.database.get_recent_records(user_id, limit=30)
        counts = self.database.count_ranks(user_id, self.rank_catalog)
        return records, counts

    async def _get_leaderboard_records(
        self, event: AstrMessageEvent, limit: int
    ) -> list[dict]:
        group_scope = self._group_scope(event)
        if not group_scope:
            raise ValueError("RP 排行榜仅可在群聊中使用。")
        # 复用已有今日记录，确认当前群成员身份，不替用户生成新 RP。
        try:
            await asyncio.to_thread(
                self.database.track_group_member_if_has_today_rp,
                group_scope,
                str(event.get_sender_id()),
                event.get_sender_name(),
                self._sender_avatar_url(event),
            )
        except Exception:
            logger.exception("同步排行榜发起者的跨群 RP 记录失败")
        return await asyncio.to_thread(
            self.database.get_group_leaderboard, group_scope, limit=limit
        )

    @filter.llm_tool(name="get_today_rp")
    async def get_today_rp(
        self, event: AstrMessageEvent, show_image: bool = True
    ) -> str:
        """获取当前发送者的今日 RP、人品、运势及全部宜忌内容，等同于 /rp。

        今天尚未抽取时生成并保存；已抽取时复用原记录。按北京时间换日。
        默认按当前主题安排发送今日 RP 图片，同时返回真实记录供你解读。查询历史用 get_rp_history。

        Args:
            show_image(boolean): 是否向当前会话发送 RP 图片，默认 true；仅需文字解读时用 false
        """
        if not isinstance(show_image, bool):
            return "show_image 必须是布尔值 true 或 false。"
        try:
            record = await self._get_today_rp_record(event)
            if show_image:
                await self.send_rendered_rp(
                    event,
                    self._decorate_record(record, event.get_sender_name()),
                    str(event.get_sender_id()),
                )
            return (
                f"【{event.get_sender_name()} 的今日 RP（北京时间）】\n"
                + self._format_record_text(record)
            )
        except Exception:
            logger.exception("LLM 获取今日 RP 失败")
            return "今日 RP 获取失败，请稍后重试或检查插件日志。"

    @filter.llm_tool(name="get_rp_history")
    async def get_rp_history(
        self,
        event: AstrMessageEvent,
        start_date: str = "",
        end_date: str = "",
        limit: int = 30,
    ) -> str:
        """查询当前发送者已保存的历史 RP 及当时的签文、幸运色、宜忌等完整内容。

        对应 /rp 历史 详情；只查询真实历史，不补抽缺失日期，不查询其他人的私人历史。
        指定某一天时将 start_date 和 end_date 设为同一天；日期边界包含当天。
        默认取最近 30 条记录（不是最近 30 个日历日），按日期从旧到新返回。

        Args:
            start_date(string): 开始日期 YYYY-MM-DD，留空不限下界，按北京时间理解日期
            end_date(string): 结束日期 YYYY-MM-DD，留空不限上界
            limit(number): 最多返回的记录条数，1~365 的整数，默认 30
        """
        header, records = await self._query_history(event, start_date, end_date, limit)
        entries = [self._format_record_text(record) for record in records]
        return "\n\n".join([header, *entries])

    async def _query_history(
        self,
        event: AstrMessageEvent,
        start_date: str = "",
        end_date: str = "",
        limit: int | str = 30,
    ) -> tuple[str, list[dict]]:
        """日历、详情和 AI 工具共用同一份只读历史查询与提示。"""
        try:
            records = await asyncio.to_thread(
                self.database.get_history_records,
                str(event.get_sender_id()),
                start_date=start_date,
                end_date=end_date,
                limit=limit,
            )
            if not records:
                return "所查询范围内没有已保存的 RP 记录；未补抽或生成任何记录。", []
            header = (
                f"【{event.get_sender_name()} 的 RP 历史（北京时间）】\n"
                f"返回范围内最近 {len(records)} 条已保存记录，按日期从旧到新排列；"
                "未抽取的日期没有记录。"
            )
            return header, records
        except ValueError as exc:
            return f"历史 RP 查询参数无效：{exc}", []
        except Exception:
            logger.exception("查询历史 RP 失败")
            return "历史 RP 查询失败，请稍后重试或检查插件日志。", []

    @filter.llm_tool(name="get_rp_statistics")
    async def get_rp_statistics(self, event: AstrMessageEvent) -> str:
        """获取当前发送者最近 30 条 RP 分数和全部历史等级计数，等同于 /rp 统计。

        返回可直接分析的文字数据。近 30 条是抽取记录数，不是日历天数；
        等级计数覆盖全部已保存历史。需要某天完整宜忌内容时用 get_rp_history。
        """
        try:
            records, counts = await asyncio.to_thread(
                self._get_statistics_data, str(event.get_sender_id())
            )
            if not records:
                return "还没有 RP 记录，可以用 get_today_rp 抽取今天的 RP。"
            scores = "\n".join(
                f"{record['date']}：RP {record['luck_value']} / "
                f"{self.rank_catalog.for_score(record['luck_value']).name}"
                for record in records
            )
            ranks = "\n".join(
                f"{rank.name}：{counts[rank.id]} 次" for rank in self.rank_catalog.ranks
            )
            return (
                f"【{event.get_sender_name()} 的 RP 统计（北京时间）】\n"
                f"最近 {len(records)} 条记录（从旧到新）：\n{scores}\n\n"
                f"全部已保存历史：{sum(counts.values())} 条\n{ranks}"
            )
        except Exception:
            logger.exception("LLM 获取 RP 统计失败")
            return "RP 统计获取失败，请稍后重试或检查插件日志。"

    @filter.llm_tool(name="get_rp_leaderboard")
    async def get_rp_leaderboard(self, event: AstrMessageEvent, limit: int = 50) -> str:
        """获取当前群的今日 RP 排行榜，等同于 /rp 排行榜；只在群聊可用。

        仅返回插件已确认的本群成员，按 RP 降序排列，不代表全部群成员。
        复用当前发送者已抽取的今日 RP 并登记到本群；不会为任何人重新抽取。

        Args:
            limit(number): 排行榜人数，1~200 的整数，默认 50
        """
        try:
            limit = validate_query_limit(limit, 200)
            records = await self._get_leaderboard_records(event, limit)
            if not records:
                return "本群今天还没有上榜成员，先让大家发送 /rp 吧。"
            lines = [
                f"{index}. {record['user_name']}：RP {record['luck_value']} / "
                f"{self.rank_catalog.for_score(record['luck_value']).name}"
                for index, record in enumerate(records, 1)
            ]
            return (
                f"【本群今日 RP 排行榜 · {records[0]['date']}（北京时间）】\n"
                "仅包含插件已确认且有今日 RP 的本群成员。\n" + "\n".join(lines)
            )
        except ValueError as exc:
            return str(exc)
        except Exception:
            logger.exception("LLM 获取群 RP 排行榜失败")
            return "群 RP 排行榜获取失败，请稍后重试或检查插件日志。"

    @staticmethod
    def _object_value(source, key: str):
        if isinstance(source, dict):
            return source.get(key)
        return getattr(source, key, None)

    def _group_scope(self, event: AstrMessageEvent) -> str:
        group_id = str(event.get_group_id() or "")
        if not group_id:
            return ""
        try:
            platform_name = str(event.get_platform_name() or "")
        except Exception:
            platform_name = ""
        return f"{platform_name}:{group_id}" if platform_name else group_id

    def _sender_avatar_url(self, event: AstrMessageEvent) -> str:
        """尽量从适配器事件提取头像；QQ 缺失时使用公开头像地址。"""
        message_obj = getattr(event, "message_obj", None)
        sender = getattr(message_obj, "sender", None)
        raw_message = getattr(message_obj, "raw_message", None)
        containers = [sender, raw_message]
        if isinstance(raw_message, dict):
            containers.extend(
                raw_message.get(key)
                for key in ("sender", "user", "author", "member")
                if raw_message.get(key)
            )

        for container in containers:
            for key in ("avatar_url", "avatar", "icon_url", "icon", "face"):
                candidate = self._object_value(container, key)
                if isinstance(candidate, dict):
                    candidate = candidate.get("url") or candidate.get("src")
                candidate = str(candidate or "").strip()
                if candidate.startswith(("http://", "https://")):
                    return candidate

        user_id = str(event.get_sender_id())
        try:
            platform_name = str(event.get_platform_name() or "").lower()
        except Exception:
            platform_name = ""
        if user_id.isdigit() and (
            "qq" in platform_name or "aiocqhttp" in platform_name
        ):
            return f"https://q1.qlogo.cn/g?b=qq&nk={user_id}&s=640"
        return ""

    def _download_avatar(self, user_id: str, avatar_url: str) -> Path | None:
        cache_dir = self.plugin_data_dir / "avatar_cache"
        cache_dir.mkdir(parents=True, exist_ok=True)
        cache_key = hashlib.sha256(
            f"{user_id}\0{avatar_url}".encode("utf-8")
        ).hexdigest()[:24]
        cache_path = cache_dir / f"{cache_key}.img"
        try:
            if (
                cache_path.exists()
                and cache_path.stat().st_size > 0
                and time.time() - cache_path.stat().st_mtime < 24 * 60 * 60
            ):
                return cache_path
            request = urllib.request.Request(
                avatar_url,
                headers={"User-Agent": "AstrBot taiko_rp leaderboard/0.6"},
            )
            with urllib.request.urlopen(request, timeout=8) as response:
                content = response.read(5 * 1024 * 1024 + 1)
            if not content or len(content) > 5 * 1024 * 1024:
                raise ValueError("头像为空或超过 5 MiB")
            temporary_path = cache_path.with_suffix(".tmp")
            temporary_path.write_bytes(content)
            temporary_path.replace(cache_path)
            return cache_path
        except Exception as exc:
            logger.debug(f"排行榜头像获取失败 user_id={user_id}: {exc}")
            cache_path.with_suffix(".tmp").unlink(missing_ok=True)
            return cache_path if cache_path.exists() else None

    async def _prepare_leaderboard_entries(self, records: list[dict]) -> list[dict]:
        semaphore = asyncio.Semaphore(8)

        async def prepare(record: dict) -> dict:
            result = dict(record)
            avatar_url = str(record.get("avatar_url") or "")
            if not avatar_url:
                result["avatar_path"] = None
                return result
            async with semaphore:
                avatar_path = await asyncio.to_thread(
                    self._download_avatar,
                    str(record["user_id"]),
                    avatar_url,
                )
            result["avatar_path"] = avatar_path
            return result

        return list(await asyncio.gather(*(prepare(record) for record in records)))

    def _is_plugin_admin(self, event: AstrMessageEvent) -> bool:
        return str(event.get_sender_id()) in self.admins_id

    @staticmethod
    def _format_bytes(size: float | int) -> str:
        value = float(size)
        units = ("B", "KiB", "MiB", "GiB", "TiB")
        for unit in units:
            if value < 1024 or unit == units[-1]:
                return f"{value:.0f} {unit}" if unit == "B" else f"{value:.2f} {unit}"
            value /= 1024
        return f"{value:.2f} TiB"

    def _avatar_cache_stats(self) -> dict[str, int]:
        cache_dir = self.plugin_data_dir / "avatar_cache"
        files = (
            [path for path in cache_dir.rglob("*") if path.is_file()]
            if cache_dir.exists()
            else []
        )
        return {
            "file_count": len(files),
            "bytes": sum(path.stat().st_size for path in files),
        }

    def _purge_avatar_cache(self, days: int) -> dict[str, int]:
        cache_dir = self.plugin_data_dir / "avatar_cache"
        if not cache_dir.exists():
            return {"files_deleted": 0, "bytes_deleted": 0}
        cutoff_timestamp = time.time() - int(days) * 24 * 60 * 60
        files_deleted = 0
        bytes_deleted = 0
        resolved_cache = cache_dir.resolve()
        for path in cache_dir.rglob("*"):
            if not path.is_file() or path.stat().st_mtime >= cutoff_timestamp:
                continue
            try:
                path.resolve().relative_to(resolved_cache)
            except ValueError:
                continue
            size = path.stat().st_size
            path.unlink(missing_ok=True)
            files_deleted += 1
            bytes_deleted += size
        return {"files_deleted": files_deleted, "bytes_deleted": bytes_deleted}

    async def rp_storage(self, event: AstrMessageEvent):
        if not self._is_plugin_admin(event):
            await event.send(event.plain_result("无权限，请联系管理员。"))
            return
        stats, avatar_stats = await asyncio.gather(
            asyncio.to_thread(self.database.storage_stats),
            asyncio.to_thread(self._avatar_cache_stats),
        )
        versions = (
            "、".join(
                f"v{version}: {amount} 条"
                for version, amount in stats["schema_versions"].items()
            )
            or "无记录"
        )
        total_bytes = stats["database_files_bytes"] + avatar_stats["bytes"]
        text = (
            "【RP 存储占用】\n"
            f"持久层目录：{self.plugin_data_dir}\n"
            f"数据库文件：{self._format_bytes(stats['database_files_bytes'])}\n"
            f"可回收空页：{self._format_bytes(stats['reclaimable_bytes'])}\n"
            f"每日记录：{stats['record_count']} 条"
            f"（{stats['oldest_date'] or '无'} ～ {stats['newest_date'] or '无'}）\n"
            f"内容快照：{stats['snapshot_count']} 条 / "
            f"{self._format_bytes(stats['snapshot_bytes'])} / "
            f"平均 {self._format_bytes(stats['average_snapshot_bytes'])} 每条\n"
            f"旧版固定字段：{self._format_bytes(stats['legacy_content_bytes'])}\n"
            f"内容版本：{versions}\n"
            f"字段结构：{stats['schema_definition_count']} 个 / "
            f"{self._format_bytes(stats['schema_definition_bytes'])}\n"
            f"群成员索引：{stats['group_member_count']} 条\n"
            f"头像缓存：{avatar_stats['file_count']} 个 / "
            f"{self._format_bytes(avatar_stats['bytes'])}\n"
            f"合计占用：{self._format_bytes(total_bytes)}\n"
            "清理示例：/rp 清理 30（删除 30 天以前的数据）"
        )
        await event.send(event.plain_result(text))

    async def rp_cleanup(self, event: AstrMessageEvent, days_text: str):
        if not self._is_plugin_admin(event):
            await event.send(event.plain_result("无权限，请联系管理员。"))
            return
        try:
            days = int(days_text.strip())
        except ValueError:
            await event.send(
                event.plain_result("用法：/rp 清理 <保留天数>，例如 /rp 清理 30")
            )
            return
        if not 0 <= days <= 36500:
            await event.send(event.plain_result("保留天数必须位于 0~36500。"))
            return
        database_result, avatar_result = await asyncio.gather(
            asyncio.to_thread(self.database.purge_older_than, days),
            asyncio.to_thread(self._purge_avatar_cache, days),
        )
        total_reclaimed = (
            database_result["reclaimed_bytes"] + avatar_result["bytes_deleted"]
        )
        text = (
            "【RP 过期数据清理完成】\n"
            f"清理边界：早于 {database_result['cutoff_date']}\n"
            f"每日记录：{database_result['records_deleted']} 条\n"
            f"群成员索引：{database_result['members_deleted']} 条\n"
            f"旧操作记录：{database_result['steals_deleted']} 条\n"
            f"头像缓存：{avatar_result['files_deleted']} 个\n"
            f"实际释放：{self._format_bytes(total_reclaimed)}\n"
            f"数据库：{self._format_bytes(database_result['before_bytes'])} → "
            f"{self._format_bytes(database_result['after_bytes'])}"
        )
        await event.send(event.plain_result(text))

    @filter.permission_type(PermissionType.ADMIN)
    @filter.command("rp_init")
    async def rp_init(self, event: AstrMessageEvent):
        """兼容旧版初始化命令；新版加载插件时会自动初始化。"""
        user_id = str(event.get_sender_id())
        if user_id not in self.admins_id:
            await event.send(event.plain_result("无权限，请联系管理员。"))
            return
        try:
            self.database.init()
            # 重新加载内容库，便于管理员替换 JSON 后手动刷新。
            content_path = select_content_path(self.resource_dir)
            content_store = ContentStore.from_file(content_path)
            previous_store = self.database.content_store
            self.database.content_store = content_store
            try:
                self.database.register_content_schema()
            except Exception:
                self.database.content_store = previous_store
                raise
            self.content_path = content_path
            self.content_store = content_store
            await event.send(event.plain_result("数据库与内容库初始化成功！"))
        except Exception as exc:
            logger.exception("taiko_rp 初始化失败")
            await event.send(event.plain_result(f"初始化失败：{exc}"))

    def _theme_help(self) -> str:
        current = self.renderer.global_theme
        lines = [
            f"/rp {code}　{name}" + ("（当前全局主题）" if key == current else "")
            for code, (key, name) in RP_THEMES.items()
        ]
        for season in rp_themes.SEASON_SHORTCUTS:
            lines.append(f"/rp {season}　随机查看三套{season}季主题之一")
        lines.append("/rp 节日　查看春节限定日期和可用代号")
        config = getattr(self, "config", {})
        pool = rp_themes.current_pool(config, current)
        if pool[0] in rp_festivals.BY_KEY:
            festival = rp_festivals.BY_KEY[pool[0]]
            lines.append(
                f"今日限定「{festival.name}」，发送 /rp 或 /rp {festival.code} 查看。"
            )
        elif config.get("SEASON_MODE") is True:
            names = "、".join(rp_themes.THEME_NAMES[key] for key in pool)
            mode = "随机" if len(pool) > 1 else "固定"
            lines.append(f"季节模式已开启，当前 /rp {mode}显示「{names}」。")
        else:
            lines.append("发送 /rp 使用全局主题。")
        lines.append("指定代号只换本次图片，分数和签文不变。")
        return "\n".join(lines)

    def _festival_help(self, year: str) -> str:
        today = date.fromisoformat(LuckDatabase.today_string())
        if year and (
            len(year) != 4 or not year.isdecimal() or not 1900 <= int(year) <= 2100
        ):
            return "用法：/rp 节日 [年份]，年份范围为 1900 至 2100。"
        calendar = rp_festivals.schedule(
            int(year) if year else rp_festivals.upcoming_year(today)
        )
        selected = rp_themes.selected_festivals(getattr(self, "config", {}))
        lines = [f"{calendar.year} 年春节限定 · {calendar.zodiac}年 · 北京时间"]
        for f in rp_festivals.FESTIVALS:
            dates = calendar.dates[f.key]
            if not dates:
                lines.append(f"{f.name} · 仅{f.period}开放")
                continue
            days = "、".join(d.strftime("%m/%d") for d in dates)
            state = "已暂停" if f.key not in selected else f"/rp {f.code}"
            if f.key in selected and today in dates:
                state = "今日开放 " + state
            lines.append(f"{days}　{f.name} · {f.period} · {state}")
        lines.append("限定代号仅在对应日期开放。查询日历不会抽取 RP。")
        return "\n".join(lines)

    @filter.command("rp帮助", alias={"rphelp"})
    async def help(self, event: AstrMessageEvent):
        """发送普通用户帮助图，同时供 /rp 帮助、/rp help 入口复用。"""
        event.stop_event()
        poster = self.resource_dir / "help" / "rp-help-taiko-kekezi"
        try:
            # 优先发送预压缩的 JPEG，减少 OneBot 的 Base64 传输量。
            # 两份都是静态资源，不能交给会删除文件的临时图片发送器。
            for suffix in (".jpg", ".png"):
                image_path = poster.with_suffix(suffix)
                if not image_path.is_file():
                    continue
                result = event.image_result(str(image_path.absolute()))
                if hasattr(result, "message"):
                    result.message("\n/rp 主题 查看可用主题\n" + self._theme_help())
                await event.send(result)
                return
            logger.warning("RP 帮助图不存在，回退到文字帮助。")
        except Exception:  # noqa: BLE001 - platform image failures must fall back to text
            logger.exception("发送 RP 帮助图失败，回退到文字帮助。")

        help_text = (
            "【RP 命令帮助】\n"
            "/rp　　　　　　　　查看/生成今天的运势\n"
            "/rp 主题　　　　　 查看主题和代号\n"
            f"{self._theme_help()}\n"
            "/rp 统计　　　　　 查看近 30 次波动与全部等级统计\n"
            "/rp 历史 [条数/月份] 查看 RP 月历，默认 30 条，最多 365 条\n"
            "/rp 历史 详情 [条数/月份/日期] 查看每日签文和宜忌\n"
            "/rp 排行榜 [人数]　 查看本群今日排行，默认 50，最多 200\n"
            "/rp 帮助 或 /rp help 查看本帮助\n"
            "无空格也可：/rp帮助、/rphelp\n"
            "按北京时间换日；历史、统计、排行不会补抽。"
        )
        await event.send(event.plain_result(help_text))

    async def rp_points(self, event: AstrMessageEvent):
        """复用门禁的只读积分查询，不抽 RP、不领取积分、不缓存余额。"""
        try:
            gate = next(
                (
                    getattr(star, "star_cls", None)
                    for star in self.context.get_all_stars()
                    if getattr(star, "name", "") == "astrbot_plugin_access_gate"
                    and getattr(star, "activated", True)
                    and getattr(star, "star_cls", None) is not None
                    and not isinstance(getattr(star, "star_cls", None), type)
                ),
                None,
            )
            if gate is None:
                results = [
                    event.plain_result(
                        "积分系统尚未连接，请管理员安装并启用门禁积分插件。"
                    )
                ]
            else:
                query = getattr(gate, "points_command", None)
                if not callable(query):
                    results = [
                        event.plain_result(
                            "当前积分插件不支持余额查询，请管理员更新门禁积分插件。"
                        )
                    ]
                else:
                    # Forward the same sender/platform to the ledger owner;
                    # do not duplicate its account mapping or read RP receipts.
                    results = [result async for result in query(event)]
                    if not results:
                        raise RuntimeError("积分查询未返回结果")
        except Exception:  # noqa: BLE001 - optional plugin query boundary
            logger.exception("查询门禁积分余额失败")
            results = [event.plain_result("积分查询暂时不可用，请稍后重试。")]
        for result in results:
            await event.send(result)

    async def rp_statistics(self, event: AstrMessageEvent):
        """绘制近 30 次 RP 折线和全历史等级数量。"""
        user_id = str(event.get_sender_id())
        records, counts = await asyncio.to_thread(self._get_statistics_data, user_id)
        if not records:
            await event.send(
                event.plain_result("还没有 RP 记录，先发送 /rp 抽取今天的 RP 吧。")
            )
            return
        try:
            image_path = await asyncio.to_thread(
                self.renderer.render_statistics_image,
                event.get_sender_name(),
                records,
                counts,
            )
            sent = await self._send_generated_image(event, image_path, "RP 统计图")
            if not sent:
                await event.send(event.plain_result("RP 统计图发送失败，请稍后重试。"))
        except Exception:
            logger.exception("生成 RP 统计图失败")
            await event.send(event.plain_result("RP 统计图生成失败，请检查插件日志。"))

    async def rp_history(
        self, event: AstrMessageEvent, argument: str = "", detail_range: str = ""
    ):
        """默认发送一张月历长图，详情和原有单日查询返回完整快照。"""
        details = argument.strip().lower() in {"详情", "details"}
        query = (detail_range if details else argument).strip()
        if len(query) == 7 and query[4] == "-":
            try:
                first = date.fromisoformat(f"{query}-01")
                last_day = monthrange(first.year, first.month)[1]
            except ValueError:
                await event.send(
                    event.plain_result(
                        "历史 RP 查询参数无效，请使用 YYYY-MM 指定月份。"
                    )
                )
                return
            header, records = await self._query_history(
                event, first.isoformat(), f"{query}-{last_day}", limit=31
            )
        elif "-" in query:
            details = True
            header, records = await self._query_history(event, query, query, limit=1)
        else:
            header, records = await self._query_history(event, limit=query or 30)
        if not records:
            await event.send(event.plain_result(header))
            return

        if not details:
            try:
                image_path = await asyncio.to_thread(
                    self.renderer.render_history_image, event.get_sender_name(), records
                )
                if await self._send_generated_image(event, image_path, "RP 月历"):
                    return
            except Exception:  # noqa: BLE001 - 图片不可用时仍可查看已有记录
                logger.exception("生成 RP 月历失败")
            if event.get_platform_name() != "aiocqhttp":
                await event.send(
                    event.plain_result(
                        "RP 月历发送失败，可用 /rp 历史 详情 查看文字记录。"
                    )
                )
                return

        entries = [self._format_record_text(record) for record in records]
        await self._send_history_details(event, header, entries)

    async def _send_history_details(
        self, event: AstrMessageEvent, header: str, entries: list[str]
    ) -> None:
        if event.get_platform_name() != "aiocqhttp":
            await event.send(event.plain_result("\n\n".join([header, *entries])))
            return

        try:
            # 为查询说明预留一个节点，记录较多时按整天分组。
            per_node = math.ceil(len(entries) / (HISTORY_FORWARD_MAX_NODES - 1))
            sections = [header]
            sections.extend(
                "\n\n".join(entries[i : i + per_node])
                for i in range(0, len(entries), per_node)
            )
            bot_id = str(event.get_self_id())
            nodes = [
                Comp.Node(uin=bot_id, name="太鼓 RP", content=[Comp.Plain(section)])
                for section in sections
            ]
            # OneBot 会逐个发送消息链中的组件，所有节点必须放在同一个 Nodes 中。
            await event.send(event.chain_result([Comp.Nodes(nodes=nodes)]))
        except Exception:  # noqa: BLE001 - 平台转发失败时避免将整段历史发到聊天中
            logger.exception("发送 RP 历史合并转发失败")
            if len(entries) > 1:
                header = (
                    "RP 历史合并转发失败，仅显示最近一条。"
                    "可用 /rp 历史 YYYY-MM-DD 查询指定日期。"
                )
            await event.send(event.plain_result(f"{header}\n\n{entries[-1]}"))

    async def rp_leaderboard(self, event: AstrMessageEvent, limit_text: str = ""):
        """绘制本群今日排行榜，并同步已有今日 RP 的命令发起者。"""
        group_id = str(event.get_group_id() or "")
        if not group_id:
            await event.send(event.plain_result("RP 排行榜仅可在群聊中使用。"))
            return

        limit = 50
        if limit_text.strip():
            try:
                limit = int(limit_text.strip())
            except ValueError:
                await event.send(event.plain_result("排行榜人数必须是 1~200 的整数。"))
                return
            if not 1 <= limit <= 200:
                await event.send(event.plain_result("排行榜人数必须位于 1~200。"))
                return

        records = await self._get_leaderboard_records(event, limit)
        if not records:
            await event.send(
                event.plain_result("本群今天还没有上榜成员，先让大家发送 /rp 吧。")
            )
            return

        try:
            entries = await self._prepare_leaderboard_entries(records)
            image_path = await asyncio.to_thread(
                self.renderer.render_leaderboard_image,
                f"群 {group_id}",
                entries,
            )
            sent = await self._send_generated_image(event, image_path, "群 RP 排行榜")
            if not sent:
                await event.send(
                    event.plain_result("群 RP 排行榜发送失败，请稍后重试。")
                )
        except Exception:
            logger.exception("生成群 RP 排行榜失败")
            await event.send(
                event.plain_result("群 RP 排行榜生成失败，请检查插件日志。")
            )

    @filter.command("rp")
    async def rp(
        self,
        event: AstrMessageEvent,
        action: str = "",
        argument: str = "",
        detail_range: str = "",
    ):
        """查看今日 RP。用 /rp 主题 查看列表，用 /rp 节日 查看春节限定安排。"""
        event.stop_event()
        normalized_action = action.strip().lower()
        if normalized_action == "积分":
            if argument.strip():
                await event.send(
                    event.plain_result("用法：/rp 积分（查询本人当前积分余额）")
                )
                return
            await self.rp_points(event)
            return
        if normalized_action in {"统计", "stats"}:
            await self.rp_statistics(event)
            return
        if normalized_action in {"历史", "history"}:
            await self.rp_history(event, argument, detail_range)
            return
        if normalized_action in {"排行榜", "排行", "rank", "ranking"}:
            await self.rp_leaderboard(event, argument)
            return
        if normalized_action in {"存储", "空间", "storage"}:
            await self.rp_storage(event)
            return
        if normalized_action in {"清理", "cleanup", "purge"}:
            await self.rp_cleanup(event, argument)
            return
        if normalized_action in {"help", "帮助"}:
            await self.help(event)
            return
        if normalized_action == "主题":
            await event.send(event.plain_result(self._theme_help()))
            return
        if normalized_action in {"节日", "春节"}:
            reply = (
                self._festival_help(argument.strip())
                if not detail_range.strip()
                else "用法：/rp 节日 [年份]"
            )
            await event.send(event.plain_result(reply))
            return
        theme = rp_themes.manual_theme(normalized_action)
        festival = rp_festivals.BY_CODE.get(normalized_action)
        if festival:
            # 在抽签、积分和群成员登记之前拦截未开放的限定代号。
            today = date.fromisoformat(LuckDatabase.today_string())
            selected = rp_themes.selected_festivals(getattr(self, "config", {}))
            if rp_festivals.on_date(today, selected) != festival.key:
                await event.send(
                    event.plain_result(
                        f"「{festival.name}」为{festival.period}限定，当前未开放。发送 /rp 节日 查看安排。"
                    )
                )
                return
            theme = festival.key
        if normalized_action and theme is None:
            await event.send(
                event.plain_result(
                    "未知的 RP 子命令。发送 /rp 主题 查看主题代号，或 /rp help 查看帮助。"
                )
            )
            return
        if argument.strip() or detail_range.strip():
            await event.send(
                event.plain_result(f"一次只能指定一个主题。\n{self._theme_help()}")
            )
            return

        user_id = str(event.get_sender_id())
        logger.info(f"taiko_rp user_id: {user_id}")
        record = await self._get_today_rp_record(event)
        record = self._decorate_record(record, event.get_sender_name())
        await self.send_rendered_rp(event, record, user_id, theme=theme)

    @filter.permission_type(PermissionType.ADMIN)
    @filter.command("rp_test")
    async def rp_test(self, event: AstrMessageEvent, rp_score: int, theme: str = ""):
        """管理员指定分数和可选的主题代号预览，例如 /rp_test 100 夏。"""
        user_id = str(event.get_sender_id())
        if user_id not in self.admins_id:
            await event.send(event.plain_result("无权限，请联系管理员。"))
            return
        if not 0 <= rp_score <= 100:
            await event.send(event.plain_result("RP 测试值必须位于 0~100。"))
            return
        code = theme.strip()
        festival = rp_festivals.BY_CODE.get(code)
        selected = festival.key if festival else rp_themes.manual_theme(code)
        if code and selected is None:
            codes = "|".join(
                [
                    *RP_THEMES,
                    *rp_themes.SEASON_SHORTCUTS,
                    *(f.code for f in rp_festivals.FESTIVALS),
                ]
            )
            await event.send(event.plain_result(f"用法：/rp_test 0~100 [{codes}]"))
            return
        record = self.database.build_record(rp_value=rp_score)
        record = self._decorate_record(record, event.get_sender_name())
        await self.send_rendered_rp(event, record, user_id, theme=selected)

    async def _send_generated_image(
        self, event: AstrMessageEvent, image_path: Path | None, description: str
    ) -> bool:
        if not image_path or not image_path.exists():
            return False
        try:
            await event.send(event.image_result(str(image_path.absolute())))
            logger.info(f"{description}发送成功")
            return True
        except Exception:
            logger.exception(f"{description}发送失败")
            return False
        finally:
            try:
                image_path.unlink(missing_ok=True)
            except OSError as cleanup_error:
                logger.warning(f"清理临时图片失败：{cleanup_error}")

    async def send_rendered_rp(
        self,
        event: AstrMessageEvent,
        rp_data: dict,
        user_id: str,
        *,
        theme: str | None = None,
    ):
        """在线程池中合成并发送今日 RP 图片。"""
        image_path = None
        try:
            image_path = await asyncio.to_thread(
                self.renderer.render_rp_image, rp_data, theme=theme
            )
            intro_chain = [Comp.Plain(random.choice(INTRO_INFO))]
            if event.get_group_id():
                intro_chain.insert(0, Comp.At(qq=user_id))
            await event.send(event.chain_result(intro_chain))
            if await self._send_generated_image(event, image_path, "今日 RP 图片"):
                return
            image_path = None  # 已在发送函数中清理
        except Exception:
            logger.exception("生成今日 RP 图片失败")
            if image_path and image_path.exists():
                image_path.unlink(missing_ok=True)
        await self.send_fallback_msg(event, rp_data)

    async def send_fallback_msg(self, event: AstrMessageEvent, rp_data: dict):
        """图片生成失败时发送等级图标和纯文本。"""
        rank = self.rank_catalog.for_score(rp_data["luck_value"])
        fields = rp_data.get("content_fields")
        if not isinstance(fields, dict):
            fields = {
                key: rp_data[key]
                for key in ("fortune_text", "color", "advice_do", "advice_dont")
                if rp_data.get(key)
            }
        labels = (
            rp_data.get("content_labels")
            if isinstance(rp_data.get("content_labels"), dict)
            else {}
        )
        content_lines = [
            f"{labels.get(key, key)}：{value}" for key, value in fields.items()
        ]
        text_msg = (
            "【今日运势】\n"
            f"《{rank.name}》\n"
            f"Hi~ “{event.get_sender_name()}”\n"
            f"今日人品（RP）值：{rp_data['luck_value']}\n" + "\n".join(content_lines)
        )
        notice = RpImageRenderer.credit_notice_lines(rp_data)
        if notice:
            text_msg += "\n" + "\n".join(notice)
        message_chain = []
        image_path = None
        if int(rp_data["luck_value"]) >= 50:
            image_path = self.renderer.find_image_file(
                str(rp_data.get("rp_id", rank.icon))
            )
        if image_path and image_path.exists():
            try:
                message_chain.append(
                    Comp.Image.fromFileSystem(str(image_path.absolute()))
                )
            except Exception:
                logger.exception("发送原始等级图片失败")
        message_chain.append(Comp.Plain(text_msg))
        await event.send(event.chain_result(message_chain))

    async def terminate(self):
        logger.info("taiko_rp 插件已卸载")
