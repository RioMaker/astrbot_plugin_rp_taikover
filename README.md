# astrbot_plugin_taiko_rp

为 AstrBot 提供每日 Taiko RP 运势、历史波动统计、群排行榜和可维护内容库。

## 今日 RP 主题（v0.17.0）

单独发送 `/rp 主题` 会收到一张汇总图。每张卡片展示预览图、主题名称和绿色的指令代号，黄色角标标出当前默认主题或候选。图中只给一个可直接使用的指令示例。

查询主题不会抽取 RP。没有开放主题时只回复提示，图片生成或发送失败时改发同一批开放主题的文字清单。直接发送 `/rp` 按排期出图，指定代号只换本次图片，当天的分数、签文和日期保持不变。

### 返回主题表

1. 打开 AstrBot 侧栏 **RP 主题 → 返回主题表**，勾选允许普通用户点选的常规主题和春节限定。
2. 在「四季主题」选择当季默认套图，在「节日管理」启用对应节日，或在「限时活动」设置起止日期和时间。四季和活动需要打开「季节模式」，节日由「节日模式」单独控制。
3. 修改页面上方的北京时间，在「返回主题表」点「预览汇总图」，查看当前草稿在该时刻生成的聊天图片。点「此刻」恢复当前时间，点「保存设置」应用修改。

**手动点选** 只允许使用返回表中已勾选且当前开放的主题。常规主题可以跨季点选。加入限时活动的主题只在相应活动生效期间开放，节日限定只在启用的对应日期开放。季节简称和节日全名也受此限制。拒绝时不会抽签、记积分或登记群成员。

**默认出图** 按 **限时活动 → 节日限定 → 四季主题 → 全局主题** 的顺序取第一个生效的安排，多套时等概率选一套。返回表只控制手动点选。例如清空返回表后，用户无法指定代号，节日当天直接发送 `/rp` 仍会使用节日主题，除非有优先级更高的限时活动。

升级时保留已保存的开关和排期。旧配置没有返回表时初始全选。管理员可用 `/rp_test` 随时预览，不写入记录。

### 常规主题目录

| 代号 | 全局主题 | `GLOBAL_THEME` 保存值 | 效果 |
| --- | --- | --- | --- |
| `默认` | 默认主题（初始选中） | `default` | 原始横版布局，0 分为雪花屏，100 分为彩虹 |
| `星` | 可可子宇宙 | `kekezi_cosmos` | 六个宇宙场景，手中的星体在 50 分及以上显示评价图标，低分显示 RP 分数 |
| `冬雪` | 冬季雪球 | `kekezi_winter` | 雪球随评级变大、举高，满分时雪人肚子上显示「极」 |
| `冬饼` | 姜饼工坊 | `kekezi_winter_gingerbread` | 从烤焦的姜饼屋到[云上钟楼](resource/background/winter/B100.jpg)，评级落在雪花姜饼的糖霜上 |
| `冬鲸` | 极光鲸航 | `kekezi_winter_whale` | 从掌心幼鲸到[骑鲸飞越银河](resource/background/winter/W100.jpg)，评级落在鲸鱼的白色肚皮上 |
| `夏` | 可可子夏季花火大会 | `kekezi_summer` | 十个夏祭场景，可可子穿粉色金鱼浴衣，50 分起鼓面显示评级，满分时绽放彩虹花火 |
| `春车` | 樱花号列车 | `kekezi_spring_train` | [列车](resource/background/spring/T90.jpg)驶过樱花与月夜，评级在车头牌上 |
| `春花` | 秘密花园 | `kekezi_spring_garden` | 从枯苗到[云端花海](resource/background/spring/G100.jpg)，评级在花心 |
| `春兔` | 樱饼兔的成长日记 | `kekezi_spring_rabbit` | 从掌心初遇到[飞往彩虹神社](resource/background/spring/R100.jpg)，评级在兔子肚皮上 |
| `秋枫` | 枫川放灯夜 | `kekezi_autumn_maple` | 水灯从秋雨中亮起，评级落在和纸上，满分时[锦鲤跃过朱桥](resource/background/autumn/A100.jpg) |
| `秋栗` | 栗鼠烘焙屋 | `kekezi_autumn_chestnut` | 和花栗鼠一起做甜点，评级落在[栗形饼干的糖霜](resource/background/autumn/B90.jpg)上 |
| `秋月` | 月见原的笛声 | `kekezi_autumn_moon` | 月亮随笛声渐圆，评级映在月面上，满分登上[月宫太鼓舞台](resource/background/autumn/C100.jpg) |

春、秋、冬各有三套主题，每套十档，低于 50 分不显示评级。「春」「秋」「冬」只在清单含对应套图时可用，随机范围也仅限清单内的对应主题。

管理员可在 AstrBot 的 **插件管理 → taiko_今日人品 → 配置 → 全局主题** 中选择并保存。群聊、私聊、未指定主题的 `/rp_test` 和 AI 生成的今日 RP 图片共用同一套自动选图规则。节日模式默认开启，季节模式默认关闭。

v0.8.0 引入的全局主题和旧开关迁移规则继续生效。之前开启过 `USE_KEKEZI_BACKGROUND` 的预览版配置会自动迁移到「可可子宇宙」。全局配置值无效或缺少对应场景图片时，本次出图自动使用默认主题。输入未知代号或一次给出多个代号时会提示用法，不会抽取 RP。

### 新春八景与节日管理

**从 v0.13.0 升级**　原有全局主题、四季勾选和限时活动都会保留。新增的八套春节限定默认全部勾选，每套十档，50 分起显示评级。非羊年自动跳过「三阳开泰」。节日按北京时间全天生效，跨年自动换算公历日期。

在 **RP 主题 → 节日管理** 中切换春节年份，查看每项习俗的实际日期。点击日期可按当前草稿预览当天中午的选图结果。年份与模拟时间仅供预览。逐套开关或点「全部启用」，再点右上角「保存设置」。关闭「节日模式」可暂停全部限定，并保留各套选择。

| 主题 | 农历 | 2027 年 | 当日代号 | 习俗与评级位置 |
| --- | --- | --- | --- | --- |
| [小年糖瓜甜](resource/background/cny/A90.jpg) | 腊月廿三、廿四 | 1 月 30–31 日 | `小年` | 祭灶，评级落在糖瓜上 |
| [年货大街](resource/background/cny/B90.jpg) | 腊月廿七、廿八 | 2 月 3–4 日 | `年货` | 赶年集，看店铺圆招牌 |
| [除夕守岁夜](resource/background/cny/C90.jpg) | 正月初一前一天 | 2 月 5 日 | `除夕` | 吃年夜饭，评级盖在红包金印上 |
| [瑞狮贺新春](resource/background/cny/D90.jpg) | 正月初一 | 2 月 6 日 | `醒狮` | 舞狮拜年，看醒狮额镜 |
| [三阳开泰](resource/background/cny/E100.jpg) | **仅羊年正月初四** | **2 月 9 日** | `开泰` | 迎神贺岁，评级落在小羊肚皮上 |
| [财神可可子](resource/background/cny/F90.jpg) | 正月初五 | 2 月 10 日 | `财神` | 迎财神，评级落在元宝上 |
| [星灯祈愿](resource/background/cny/G90.jpg) | 正月初八 | 2 月 13 日 | `星灯` | 顺星祈福，看掌心星盘 |
| [上元万灯会](resource/background/cny/H90.jpg) | 正月十五 | 2 月 20 日 | `元宵` | 赏花灯，评级映在宫灯上 |

- 发送 `/rp 节日` 或 `/rp 春节` 查询本季春节日期与习俗。日历不列出主题和代号。元宵过后默认显示下一年，也可用 `/rp 节日 2039` 指定 1900 至 2100 年内的年份。
- 限定主题出现在当前清单中时，可用限定代号或全名点选。未开放或已暂停时只回复提示。查日历和查看未开放的代号不会抽签、修改记录或发积分。
- 管理员全年可用 `/rp_test 93 开泰`、`/rp_test 100 元宵` 等指令预览。限定插画只在节日管理中排期，无法通过全局主题、四季或自定义活动绕过日期和生肖限制。

### 季节模式与限时活动

在 **插件配置 → 季节模式** 开启自动选图，或在 WebUI 侧栏 **RP 主题** 打开同一个开关。修改后点右上角 **保存设置**。关闭季节模式会停用四季和活动规则，节日模式独立生效。

- **四季主题** 可为每季勾选默认使用的常规主题。某季留空时沿用全局主题。
- **限时活动** 支持指定名称、起止日期和时间、一套或多套主题。点「确定」回到列表，再点「保存设置」生效。可编辑、暂停、删除或上下调整顺序。
- **预览** 可在页面上方修改北京时间。预览按当前编辑内容展示候选主题，点击「此刻」返回当前时间。预览不会修改 RP 记录或线上安排。

多个活动重叠时，默认使用列表中首个已启用且时间匹配的活动。所有生效活动、当天节日以及其他已开放的常规主题都可以按返回表点选。例如 2027 年立春在年货大街开放期内，当天优先使用年货大街。如果中午安排了一小时的活动，就在这一小时使用活动主题，结束后恢复年货大街。交节时刻由 `lunar_python` 按年计算，按北京时间切换，跨年后至立春前仍为冬季。

| 季节 | 有效区间 | 初始主题 |
| --- | --- | --- |
| 春 | 立春起至立夏前 | 樱花号列车、秘密花园、樱饼兔的成长日记 |
| 夏 | 立夏起至立秋前 | 可可子夏季花火大会 |
| 秋 | 立秋起至立冬前 | 枫川放灯夜、栗鼠烘焙屋、月见原的笛声 |
| 冬 | 立冬起至次年立春前 | 冬季雪球、姜饼工坊、极光鲸航 |

**从 v0.14.0 升级**　`/rp 冬` 改为随机选图，原来的雪球可用 `/rp 冬雪` 指定。已保存的 `kekezi_winter` 仍指向雪球。未保存过安排时，冬季默认勾选三套。已有安排保持原样，想让 `/rp` 在冬季自动抽到新图，可在 **RP 主题 → 四季主题 → 冬季** 勾选新主题，开启季节模式并保存。

**从 v0.12.0 升级**　未保存过安排时，开启季节模式即可使用新的秋季初始主题。已保存的四季勾选、空列表和活动保持原样。若原先秋季沿用全局主题，可在 **RP 主题 → 四季主题 → 秋季** 中勾选喜欢的套图并保存。

活动使用公历和北京时间，包含开始与结束的整分钟。全天活动保持 00:00 到 23:59 即可。

| 活动示例 | 重复方式 | 设置方法 |
| --- | --- | --- |
| 线下比赛 | 仅本次 | 选 2027-03-27 09:30 至 2027-03-28 18:00，次年不会重复 |
| 圣诞节 | 每年重复 | 选 12 月 25 日 00:00 至 23:59，每年当天生效 |
| 跨年 | 每年重复 | 选 12 月 31 日至 1 月 2 日，结束月日在开始月日之前时自动跨年 |

年度活动按月日匹配，单独指定 2 月 29 日只在闰年生效。活动示例不会自动添加到配置。备份插件配置时，请保留 `SEASON_MODE`、`FESTIVAL_MODE` 和 `THEME_SCHEDULE`。

### 秋季三套主题

管理员可用 `/rp_test 0 秋枫`、`/rp_test 50 秋栗` 和 `/rp_test 100 秋月` 预览，也可以用 `/rp_test 93 秋` 随机查看秋季样卡。

| RP | 评级 | 枫川放灯夜 | 栗鼠烘焙屋 | 月见原的笛声 |
| --- | --- | --- | --- | --- |
| 0 | 未评级 | [雨打残灯](resource/background/autumn/A00.jpg) | [最后一颗也焦了](resource/background/autumn/B00.jpg) | [无月之夜](resource/background/autumn/C00.jpg) |
| 1–24 | 未评级 | [逆风](resource/background/autumn/A01.jpg) | [栗子失踪案](resource/background/autumn/B01.jpg) | [漏掉的拍子](resource/background/autumn/C01.jpg) |
| 25–49 | 未评级 | [一叶小舟](resource/background/autumn/A25.jpg) | [分你一半](resource/background/autumn/B25.jpg) | [芒草在听](resource/background/autumn/C25.jpg) |
| 50–59 | 白粋 | [借一星火](resource/background/autumn/A50.jpg) | [第一块饼干](resource/background/autumn/B50.jpg) | [月初生](resource/background/autumn/C50.jpg) |
| 60–69 | 铜粋 | [水底第二盏](resource/background/autumn/A60.jpg) | [栗子小挞](resource/background/autumn/B60.jpg) | [弦月小调](resource/background/autumn/C60.jpg) |
| 70–79 | 银粋 | [桥那头的回信](resource/background/autumn/A70.jpg) | [奶油打雪仗](resource/background/autumn/B70.jpg) | [银浪和声](resource/background/autumn/C70.jpg) |
| 80–89 | 金雅 | [红叶引路](resource/background/autumn/A80.jpg) | [银杏窗开张](resource/background/autumn/B80.jpg) | [风送金辉](resource/background/autumn/C80.jpg) |
| 90–94 | 粉雅 | [一河枫灯](resource/background/autumn/A90.jpg) | [栗子山出炉](resource/background/autumn/B90.jpg) | [一曲月圆](resource/background/autumn/C90.jpg) |
| 95–99 | 紫雅 | [紫夜锦鲤](resource/background/autumn/A95.jpg) | [月光试吃会](resource/background/autumn/B95.jpg) | [紫霄月阶](resource/background/autumn/C95.jpg) |
| 100 | 极 | [鲤跃天河](resource/background/autumn/A100.jpg) | [银杏树上的总店](resource/background/autumn/B100.jpg) | [月宫开演](resource/background/autumn/C100.jpg) |

### 可可子夏季花火大会

| RP | 场景 | 鼓面评级 |
| --- | --- | --- |
| 0 | [祭典中止](resource/background/summer/H00.jpg) | 无鼓、无评级 |
| 1–24 | [酷暑难耐](resource/background/summer/H01.jpg) | 无鼓、无评级 |
| 25–49 | [草莓刨冰](resource/background/summer/H25.jpg) | 无鼓、无评级 |
| 50–59 | [初次鼓响](resource/background/summer/H50.jpg) | 白粋 |
| 60–69 | [暮色鼓声](resource/background/summer/H60.jpg) | 铜粋 |
| 70–79 | [银色花火](resource/background/summer/H70.jpg) | 银粋 |
| 80–89 | [黄金祭典](resource/background/summer/H80.jpg) | 金雅 |
| 90–94 | [绯色狂欢](resource/background/summer/H90.jpg) | 粉雅 |
| 95–99 | [紫电雷鸣](resource/background/summer/H95.jpg) | 紫雅 |
| 100 | [盛夏大祭典](resource/background/summer/H100.jpg) | 极 |

管理员可以发送 `/rp_test 0 夏`、`/rp_test 50 夏` 和 `/rp_test 100 夏` 预览台风停祭、第一面太鼓和彩虹花火。预览不写入当天记录。

### 冬季三套主题

管理员可用 `/rp_test 0 冬雪`、`/rp_test 50 冬饼`、`/rp_test 100 冬鲸` 分别预览，也可用 `/rp_test 93 冬` 随机查看一套。预览不写入当天记录。

| RP | 评级 | 冬季雪球 | 姜饼工坊 | 极光鲸航 |
| --- | --- | --- | --- | --- |
| 0 | 未评级 | [永夜雷暴](resource/background/winter/S00.jpg) | [焦黑的姜饼屋](resource/background/winter/B00.jpg) | [熄灯的海岬](resource/background/winter/W00.jpg) |
| 1–24 | 未评级 | [风雪独行](resource/background/winter/S01.jpg) | [面粉大作战](resource/background/winter/B01.jpg) | [雾中等候](resource/background/winter/W01.jpg) |
| 25–49 | 未评级 | [掌心初雪](resource/background/winter/S25.jpg) | [揉进一场雪](resource/background/winter/B25.jpg) | [冰下的星光](resource/background/winter/W25.jpg) |
| 50–59 | 白粋 | [初雪成团](resource/background/winter/S50.jpg) | [第一片糖霜](resource/background/winter/B50.jpg) | [掌心初啼](resource/background/winter/W50.jpg) |
| 60–69 | 铜粋 | [晨光暖雪](resource/background/winter/S60.jpg) | [肉桂出炉](resource/background/winter/B60.jpg) | [迎着晨曦](resource/background/winter/W60.jpg) |
| 70–79 | 银粋 | [银霜满林](resource/background/winter/S70.jpg) | [冰糖银花](resource/background/winter/B70.jpg) | [银月伴游](resource/background/winter/W70.jpg) |
| 80–89 | 金雅 | [雪映金霞](resource/background/winter/S80.jpg) | [蜂蜜流金](resource/background/winter/B80.jpg) | [追逐日光](resource/background/winter/W80.jpg) |
| 90–94 | 粉雅 | [绯霞飞雪](resource/background/winter/S90.jpg) | [莓果旋舞](resource/background/winter/B90.jpg) | [玫色跃浪](resource/background/winter/W90.jpg) |
| 95–99 | 紫雅 | [极光托雪](resource/background/winter/S95.jpg) | [午夜糖果橱窗](resource/background/winter/B95.jpg) | [穿过紫夜](resource/background/winter/W95.jpg) |
| 100 | 极 | [虹光冰城](resource/background/winter/S100.jpg) | [云上姜饼钟楼](resource/background/winter/B100.jpg) | [鲸背上的银河](resource/background/winter/W100.jpg) |

### 可可子宇宙

| RP | 场景 |
| --- | --- |
| 0 | [宇宙寂灭](resource/background/cosmos/zero.jpg) |
| 1–24 | [黑洞](resource/background/cosmos/abyss.jpg) |
| 25–49 | [原恒星](resource/background/cosmos/ember.jpg) |
| 50–79 | [恒星](resource/background/cosmos/sun.jpg) |
| 80–99 | [中子星](resource/background/cosmos/neutron.jpg) |
| 100 | [宇宙大爆炸](resource/background/cosmos/bang.jpg) |

每个场景有独立的动作、表情和星体位置。1–99 分之间，曝光、色温和饱和度还会逐分变化。表格里的链接可查看无字插画。

本地预览可运行 `python local_test/preview.py --theme kekezi_cosmos --score 0 15 35 65 88 100 --user-name 小咚 --output-dir local_test/output/cosmos`。

## 帮助图片

发送 `/rp 帮助`、`/rp help`、`/rp帮助` 或 `/rphelp` 只返回一张静态帮助图。v0.16.0 移除了旧图的主题介绍和随图附送的主题清单。查询帮助不会抽取 RP。

优先发送 1024 × 1536 的预压缩 JPEG，文件缺失时使用同版 PNG。两份图片都缺失或发送失败时只提示图片暂时无法发送。

- [发送版 JPEG](resource/help/rp-help-taiko-v2.jpg) · [原图 PNG](resource/help/rp-help-taiko-v2.png)
- [查看图片编辑提示词](resource/help/rp-help-taiko-v2-prompt.txt)

## 门禁积分联动（当前已关闭）

v0.7.3 加入了本人余额查询，与门禁插件共用账本。积分功能已关闭，v0.8.1 起帮助图、文字帮助和插件简介均不再列出该指令。

### 积分到账提醒（v0.7.2）

与 `astrbot_plugin_access_gate` 的积分功能关联后，今日 RP 图在中下方用户名正下方，仅显示“当前余额⁺本次增加积分”，例如 `39.5⁺20.5积分`；`+20.5` 使用小字号放在余额右上角，整组居中，不再显示底部积分栏。当天重复获取显示当前余额及上标 `+0`。奖励及余额读取门禁积分账本，支持小数和负余额，不在 RP 插件中重新计算或发放积分。

积分登记失败或没有可靠余额时，图片不显示积分数字；文字回复仍可提示“积分登记暂未确认，请再次 /rp 重试”。没有安装/开启积分功能时不显示积分。RP=0 的雪花、RP=100 的彩虹及既有排版继续保留。AI 工具图片使用相同数字排版，图片失败后的文字回复仍显示明确领取状态；历史、排行榜和 `/rp_test` 不产生到账回执。

到账回执只附在本次渲染数据中，不写入历史 RP 数据库，重复领取不会重新加分。需同时更新门禁插件的积分回执支持版本（2.0.1 或以上）与 RP 插件。

## 命令

- `/rp` 生成或查看当天 RP，同一用户同一天始终返回同一条数据库记录。
- `/rp 主题` 返回一张汇总图，包含全部开放主题的预览、名称、代号和一个指令示例。
- `/rp 节日 [年份]` 查看春节日期与习俗。
- `/rp 统计`：绘制最近 30 条 RP 折线图，并统计该用户全部历史记录中各等级的数量；
- `/rp 历史 [条数/月份]`：查看 RP 月历，默认最近 30 条，最多 365 条。可用 `/rp 历史 7` 查看最近 7 条，或用 `/rp 历史 2026-08` 查看整个 8 月；
- `/rp 历史 详情 [条数/月份/日期]`：查看完整签文、幸运色、宜忌等内容。例如 `/rp 历史 详情 7`。查单日也可沿用 `/rp 历史 2026-08-01`；
- `/rp 排行榜 [人数]`：绘制本群今日 RP 排行榜，默认 50 人、最多 200 人；
- `/rp 存储`：管理员查看数据库、内容快照与头像缓存的实际占用；
- `/rp 清理 <天数>`：管理员删除指定天数以前的数据并压缩数据库；
- `/rp 帮助` 或 `/rp help`：显示帮助图，兼容 `/rp帮助`、`/rphelp`；
- `/rp_test 0~100 [主题代号]` 供管理员预览指定分数和主题，不修改真实记录。
- `/rp_init`：管理员重新初始化数据库并重载内容库。插件启动时也会自动初始化。

### RP 月历与历史详情（v0.9.0）

`/rp 历史` 直接发送一张 JPEG 长图，每个有记录的月份一张月历，从旧到新纵向排列。日期格中显示当天的等级图标和 RP 值。低于 50 分显示“未评级”和分数，满分用金色底突出。每月的天数、平均分和最高分只统计本次查到的记录。

从立春、立夏、立秋、立冬所在的月份起，月历顶部的小景分别换成春兰飞燕、夏竹荷塘、秋菊落枫、冬梅映雪。两侧沿用天空的浅色，日期格保持白底。插件用 `lunar_python` 在本地按对应年份的北京时间计算节气。节气名和小图标固定在日期数字旁，如春分的燕子、白露的露珠、冬至的汤圆。当天没有 RP 记录时，下面的评级和分数区域留空。

- [四季背景](resource/calendar/seasons.png) · [背景生成提示词](resource/calendar/seasons-prompt.txt)
- [二十四节气插画](resource/calendar/solar-terms.png) · [插画生成提示词](resource/calendar/solar-terms-prompt.txt)

`/rp 历史 详情` 默认查看最近 30 条。QQ（OneBot v11）群聊和私聊会收到一条合并转发，其他平台使用文字回复。QQ 月历发送失败时会改发合并转发，转发也失败时仅显示最近一条，可按日期查询其他记录。

### 今日 RP 图片

默认样式下，RP=100 使用全画布彩虹背景，RP=0 使用粗颗粒灰黑雪花屏背景。RP<50 不显示灰色评价 Logo，中心区域留空。统计图中的等级名称旁直接使用对应等级小图标。

雪花颗粒可在 AstrBot 插件配置中调整：`STATIC_BLOCK_SIZE` 越大颗粒越粗，`STATIC_GLITCH_BANDS` 控制横向故障带数量。

## LLM 工具调用（v0.7.0）

插件通过 [AstrBot 官方 LLM 工具接口](https://docs.astrbot.app/dev/star/guides/ai.html) 注册以下工具。加载或重载插件后，在 AstrBot 的工具管理中确认它们已启用，并允许当前会话使用的人格调用这些工具；当前聊天模型也需要支持工具调用。

| 工具 | 功能与参数 |
| --- | --- |
| `get_today_rp` | 生成或复用当前发送者的今日 RP，返回完整文本数据。`show_image` 默认 `true`，按当前主题安排发送图片，需要仅文字解读时传 `false`。 |
| `get_rp_history` | 查询当前发送者的历史完整快照；`start_date`、`end_date` 使用 `YYYY-MM-DD`，留空不限该侧日期，边界包含当天；`limit` 默认 30，范围 1–365。查单日时两个日期传相同值。 |
| `get_rp_statistics` | 返回当前发送者最近 30 条分数及全部已保存历史的等级计数，与 `/rp 统计` 的数据范围一致。 |
| `get_rp_leaderboard` | 返回当前群的今日排行榜；`limit` 默认 50，范围 1–200。沿用 `/rp 排行榜` 的群成员筛选与跨群登记规则。 |

可以直接对机器人说：“帮我测一下今天的人品”“查一下我 2026 年 8 月 1 日的 RP 和宜忌”“比较我 8 月 1 日到 8 月 7 日的 RP”“看看我最近的人品统计”或“本群今天 RP 谁最高”。模型会根据请求选择工具，再利用返回的真实记录回答。

日期按北京时间（UTC+8）理解；“最近 N 条”表示抽取记录数，并不保证连续 N 个日历日。历史、统计、排行榜查询不会补抽缺失日期。今日工具与 `/rp` 共用每日记录和群成员登记流程，同一天不会因 LLM 调用而重新抽取。历史查询自动使用消息发送者身份；排行榜仅包含插件已确认且有今日 RP 的本群成员。工具调用会保留 LLM 后续回复流程。

## 跨群排行榜

今日 RP 按平台用户 ID 全局保存，不因群聊不同而重新抽取。用户已在 A 群执行 `/rp` 后，在 B 群直接执行 `/rp 排行榜`，插件会先把该用户登记到 B 群排行榜，再复用 A 群的今日 RP；无需在 B 群重复 `/rp`。

排行榜仍然是“本群排行榜”。插件只会同步已经确认过群成员身份的用户，不会把其他群的全部 RP 用户直接暴露到当前群。

## 持久化数据与升级

数据库和头像缓存遵循 [AstrBot 官方插件存储规范](https://docs.astrbot.app/dev/star/guides/storage.html)，位于：

```text
data/plugin_data/astrbot_plugin_taiko_rp/
├─ luck_records_advanced.db
└─ avatar_cache/
```

该目录独立于 `data/plugins/<插件源码目录>`，普通插件更新、卸载后重新安装不会删除 RP 数据。卸载时如果管理员明确选择“同时删除插件数据”，AstrBot 仍会按用户意图清理持久层；重要数据建议另行备份。

从 v0.6.1 或更早版本首次升级时，旧数据库仍位于插件源码目录。AstrBot 的标准更新流程会先删除旧源码目录，因此请在首次更新前停止 AstrBot，并把：

```text
data/plugins/<旧插件目录>/luck_records_advanced.db
```

复制到：

```text
data/plugin_data/astrbot_plugin_taiko_rp/luck_records_advanced.db
```

也可以先原位覆盖新版源码并重载一次插件；新版启动时会使用 SQLite backup API 自动迁移旧库并执行完整性检查。目标持久库已经存在时绝不会被旧库覆盖。完成这次迁移后，后续即可正常使用 AstrBot 的插件更新功能。

## 本地预览（无需 AstrBot）

Windows 双击 `local_test/run_preview.bat`，或在项目根目录运行：

```powershell
python local_test/preview.py
```

图片输出到 `local_test/output/`。默认生成 RP=0、25、50、100、统计图和 50 人排行榜长图；也可以指定任意测试值与排行榜人数：

```powershell
python local_test/preview.py --score 0 25 88 100 --user-name 小咚 --leaderboard-count 100
```

## 宜忌、今日签与幸运色内容库

运行时会选择 `resource/content.json` 与 `resource/content2.json` 中 `schema_version` 最高的版本；当前默认使用 `content2.json`。每一项均支持：

```json
{
  "text": "彩虹色",
  "min_rp": 100,
  "max_rp": 100,
  "note": "仅在 RP=100 时出现"
}
```

`min_rp` 或 `max_rp` 为 `null` 时代表该方向不限制；上下限均包含边界值。当前 v2 还包含推荐 BPM、推荐星级、太鼓建议和今日事件。每日抽中的全部字段以“结构版本 + 紧凑 JSON 快照”保存；字段名称等结构信息按版本只保存一次，因此后续增删字段不会改变历史结果，也不会在每条记录中重复占用空间。

完整 Excel 模板位于 `outputs/content_template/content_template.xlsx`。编辑后先校验：

```powershell
python tools/content_manager/import_content.py outputs/content_template/content_template.xlsx --dry-run
```

确认后导入：

```powershell
python tools/content_manager/import_content.py outputs/content_template/content_template.xlsx
```

导入器也支持 UTF-8 CSV；正式覆盖前会校验字段、RP 范围和 0–100 内容覆盖，并自动备份旧 JSON。详细规则见 `tools/content_manager/README.md`。

## 依赖与测试

```powershell
pip install -r requirements.txt pytest docstring-parser
python -m pytest -q
```

测试覆盖数据库每日复用、旧库持久层迁移与防覆盖、跨群排行榜登记、群排行榜筛选与排序、近 30 条查询、等级总数、RP 范围筛选、表格校验、0/100 特殊背景、低分无 Logo、统计图和排行榜长图输出。

`pytest` 和 `docstring-parser` 是测试依赖，后者用于核对 AstrBot 工具参数注释。新增测试覆盖工具参数解析约定、命令和工具共用今日记录、并发每日复用、日期范围与数量校验、历史内容快照、当前用户隔离和本群排行榜范围。这里的测试使用真实 SQLite 数据库与模拟 AstrBot 消息事件；实际模型选用工具和平台发送仍需在 AstrBot 环境中验证。
