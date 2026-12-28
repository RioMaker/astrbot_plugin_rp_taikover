# 本地图片预览

本目录不依赖 AstrBot。Windows 可双击 `run_preview.bat`，或在项目根目录运行：

```powershell
python local_test/preview.py
```

默认生成：

- `rp_000.png`：RP=0 的粗颗粒灰黑雪花屏背景；
- `rp_025.png`：低分不使用灰色评价 Logo，中心区域留空；
- `rp_050.png`：普通背景示例；
- `rp_100.png`：RP=100 的全画布彩虹背景；
- 每张默认 RP 图都会展示 content2 的 8 个字段，并按内容高度自动增长；
- `rp_history.jpg`：最近 30 条模拟记录的 RP 月历，含四季背景、节气插画和每日评价，跨月时纵向拼成一张长图；
- `rp_statistics.png`：30 次折线与所有等级的累计数量卡片；
- `rp_leaderboard_50.png`：50 人群 RP 排行榜长图，包含圆形模拟头像和前三王冠。

自定义分数示例：

```powershell
python local_test/preview.py --score 0 25 88 100 --user-name 小咚 --leaderboard-count 100
```

`--theme` 支持常驻主题与节日限定，预览时忽略当前日期。省略时使用 `default`，预览可可子宇宙的六个场景可运行

```powershell
python local_test/preview.py --theme kekezi_cosmos --score 0 15 35 65 88 100 --output-dir local_test/output/cosmos
```

聊天中 `/rp 冬` 会从三套主题中随机选择。下面的命令分别预览冬季雪球（冬雪）、姜饼工坊（冬饼）和极光鲸航（冬鲸）的十个场景。

```powershell
python local_test/preview.py --theme kekezi_winter --score 0 15 49 50 60 70 80 90 95 100 --user-name 小咚 --output-dir local_test/output/winter
python local_test/preview.py --theme kekezi_winter_gingerbread --score 0 16 42 50 66 77 88 93 99 100 --user-name 小咚 --output-dir local_test/output/winter_gingerbread
python local_test/preview.py --theme kekezi_winter_whale --score 0 16 42 50 66 77 88 93 99 100 --user-name 小咚 --output-dir local_test/output/winter_whale
```

预览 `/rp 夏` 的十个花火大会场景可运行

```powershell
python local_test/preview.py --theme kekezi_summer --score 0 16 42 50 66 77 88 93 99 100 --user-name 小咚 --output-dir local_test/output/summer
```

预览春季三套主题可运行以下命令。将 `kekezi_spring_train` 换成 `kekezi_spring_garden` 或 `kekezi_spring_rabbit` 分别查看花园和樱饼兔，输出目录也要相应修改。

```powershell
python local_test/preview.py --theme kekezi_spring_train --score 0 16 42 50 66 77 88 93 99 100 --user-name 小咚 --output-dir local_test/output/train
```

预览秋季三套主题可选用 `kekezi_autumn_maple`（秋枫）、`kekezi_autumn_chestnut`（秋栗）和 `kekezi_autumn_moon`（秋月）。下面的命令覆盖全部十个分档。

```powershell
python local_test/preview.py --theme kekezi_autumn_maple --score 0 16 42 50 66 77 88 93 99 100 --user-name 小咚 --output-dir local_test/output/autumn_maple
```

预览春节八景时，可使用 `kekezi_cny_` 加上 `candy`（小年）、`market`（年货）、`eve`（除夕）、`lion`（醒狮）、`sheep`（开泰）、`wealth`（财神）、`stars`（星灯）或 `lantern`（元宵）。例如

```bash
python local_test/preview.py --theme kekezi_cny_sheep --score 0 16 42 50 66 77 88 93 99 100 --user-name 小咚 --output-dir local_test/output/sheep
```

节日限定的日期与代号在 `rp_festivals.py`，原画排版在 `rp_newyear.py`。测试节日是否开放时，使用管理页的北京时间预览。

新增常驻主题时，在 `RpImageRenderer.THEME_RENDERERS` 注册绘制方法，在 `rp_themes.py` 的 `RP_THEMES` 中添加聊天代号和显示名称，并在 `_conf_schema.json` 的 `GLOBAL_THEME` 中按相同顺序补充选项、名称和说明。预览脚本自动读取已注册的主题。管理页缩略图放在 `pages/themes/art/`，在同级的 `style.css` 中按主题键登记背景图。

生成文件都放在 `local_test/output/`，该目录已设置为不纳入 Git。

雪花参数可在 AstrBot 插件配置中修改：`STATIC_BLOCK_SIZE` 越大颗粒越粗，
`STATIC_GLITCH_BANDS` 越大横向撕裂带越密。代码默认值位于
`rp_renderer_effects.py` 的 `RpImageRenderer.__init__()`。

## 布局试验场

正式布局定稿前，可以一次生成多个带代号的候选方案：

    python local_test/layout_lab.py --score 88 --variants D3A D3B D3C

输出位于 `local_test/layout_lab_output/`。D3A/D3B/D3C 分别是三种横向矩形比例：短字段环绕中心大 Logo，可能超长的太鼓建议和今日事件放在底部双栏。所有候选方案使用同一组抽取内容，便于只比较布局；该目录已被 Git 忽略，不会混入插件发布包。
