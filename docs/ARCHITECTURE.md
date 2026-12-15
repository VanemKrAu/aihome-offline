# 架构说明

## 1. 总览

`AiHome Offline` 是一个无需构建步骤的 Manifest V3 新标签页扩展：浏览器直接加载 `extension/` 目录，`newtab.html` 通过原生 ES Module 加载 `js/app.js`，所有计算、存储与展示都在本地浏览器完成，没有后台脚本、内容脚本、远程 API 或第三方运行时依赖。

## 2. 模块职责

| 文件 | 职责 |
| --- | --- |
| `extension/manifest.json` | MV3 清单：声明 `chrome_url_overrides.newtab = newtab.html`、版本 `2.0.0`、`permissions: []`、扩展页 CSP `script-src 'self'; object-src 'self';`，无 `host_permissions` / `background` / `update_url`。 |
| `extension/newtab.html` | 页面结构：纯 CSS 渐变背景层（预置隐藏的本地图片/视频元素用于导入壁纸）与遮罩层、`.minimalism` 内的时钟/日期/每日一言、居中搜索框与引擎/历史浮层、设置齿轮、四组设置抽屉（壁纸与外观、时钟与一言、搜索设置、数据备份与关于）、隐藏文件选择器与 toast。 |
| `extension/css/style.css` | 全部样式：CSS 变量（`--default-bg` 深海渐变、`--search-*`、`--font-sans`、背景相关变量）、1:1 极简排版、默认渐变缩略图卡片、搜索框/浮层/设置抽屉/响应式规则。 |
| `extension/js/app.js` | 应用主逻辑：设置与其他 localStorage 数据的读取/校验/持久化、时钟与日期渲染、每日一言选择与自定义语录、搜索引擎与本地历史、URL 识别与跳转、默认渐变/本地壁纸切换与导入删除、设置 JSON 导入导出/重置、事件绑定与初始化。 |
| `extension/js/db.js` | IndexedDB 封装：打开/升级 `AiHomeOfflineDB`，读写删除 `wallpapers` 对象仓库，生成图片与视频缩略图。 |
| `extension/js/engines.js` | 8 个引擎定义（`key`、`label`、`shortLabel`、本地图标路径、`searchUrl` 模板），默认引擎为 `bing`，`getEngine()` 对未知 key 兜底返回第一个引擎。 |
| `extension/js/lunar.js` | 1900–2100 公历转农历：依据 `lunar-data.js` 的年表、节气表与锚点计算农历年月日、闰月、干支、生肖、节气与节日。 |
| `extension/js/lunar-data.js` | 由原版农历计算结果派生的离线数据表：`LUNAR_BASE_YEAR`、`LUNAR_END_YEAR`、`LUNAR_YEAR_HEX`、`SOLAR_TERMS`、`SOLAR_TERM_ORDER`、`DAY_GZ_ANCHOR`、`LUNAR_ANCHOR`。 |
| `extension/data/quotes.json` | 437 条本地校对语录，JSON 数组，字段为 `hitokoto`、`from`、`creator`。 |
| `extension/assets/` | 本地静态资源：扩展图标（16/48/128 PNG）与 8 个引擎图标（PNG/SVG）；不包含内置壁纸图片或视频文件。 |

## 3. 启动与数据流

`app.js` 的 `init()` 顺序：

1. 把 `ENGINES` 写入设置面板的 `<select id="engine-select">`。
2. `syncSettingsUI()`：把设置同步到所有开关、滑块、下拉框、显示/隐藏区域，并调用 `applyAppearanceVars()` 写入 CSS 变量，渲染时钟与日期。
3. `updateEngineUI()`：更新引擎图标、输入框 placeholder、渲染引擎浮层。
4. `renderCustomQuotes()`、`bindEvents()`、`applyAppearanceVars()`、`applyWallpaper()`、`renderWallpapers()`。
5. `startClock()`：每秒对齐当前毫秒调度 `renderClock()`；跨日期时刷新日期并重选每日一句。
6. `await loadQuotes()` 读取本地 `./data/quotes.json`，按 `quoteMode` 选择每日一句或随机一句。

搜索提交 `submitSearch()`：

- 若输入被 `isProbablyUrl()` 识别为 URL / localhost / IPv4 / 域名，则通过 `toNavigableUrl()` 补全协议后直接打开，不写入搜索历史。
- 否则拼接当前引擎的 `searchUrl + encodeURIComponent(query)`，并按设置写入本地历史（最多 12 条）。
- 根据 `searchOpenMode` 在当前标签页（`window.location.href`）或新标签页（`window.open(url, '_blank', 'noopener,noreferrer')`）打开。

每日一言选择：

- 每日一句模式用 `hashString(YYYY-MM-DD)` 对内置语录 + 自定义语录总数取模，保证同一天稳定。
- 随机模式使用 `Math.random()`，`refreshQuote()` 时避免连续重复。
- 加载失败时回退到 `app.js` 中的 3 条兜底语录。

## 4. 本地存储 Schema

### 4.1 localStorage

| Key | 类型 | 说明 |
| --- | --- | --- |
| `aihome_offline_settings_v1` | JSON 对象 | 设置项，读取时经 `sanitizeSettings()` 做类型与边界校验。 |
| `aihome_offline_custom_quotes_v1` | JSON 数组 | 自定义语录列表，每项 `{ hitokoto, from, creator }`；读取时 trim 并按 `hitokoto` 去重。 |
| `aihome_offline_search_history_v1` | JSON 数组 | 搜索历史，每项 `{ query, time }`，按最近优先保存，最多 12 条（`MAX_HISTORY = 12`）。 |

`aihome_offline_settings_v1` 字段（与 `DEFAULT_SETTINGS` / `sanitizeSettings()` 一致）：

| 字段 | 默认值 | 范围/取值 | 说明 |
| --- | --- | --- | --- |
| `showSeconds` | `true` | boolean | 时钟是否显示秒 |
| `use24Hour` | `true` | boolean | 24 小时制；关闭时显示上午/下午 |
| `showLunar` | `true` | boolean | 是否显示农历/节气与日程状态文字 |
| `showQuote` | `true` | boolean | 是否显示每日一言 |
| `quoteMode` | `'daily'` | `'daily' \| 'random'` | 每日一句 / 每次随机 |
| `showSearch` | `true` | boolean | 是否显示搜索框 |
| `searchWidth` | `38` | 18–70 | 搜索框外层宽度（vw） |
| `searchHeight` | `64` | 48–90 | 搜索框外层高度（px，含上下各 6px padding） |
| `searchRadius` | `30` | 0–45 | 搜索框圆角（px） |
| `searchOpacity` | `80` | 20–100 | 搜索框背景不透明度（%） |
| `searchTop` | `36` | 10–80 | 搜索框垂直位置（vh） |
| `engine` | `'bing'` | 8 个引擎 key 之一 | 默认搜索引擎 |
| `searchOpenMode` | `'self'` | `'self' \| 'new'` | 当前标签页 / 新标签页打开 |
| `showSearchHistory` | `true` | boolean | 是否记录并展示本地搜索历史 |
| `mask` | `0` | 0–80 | 背景遮罩暗度（%），映射为 `--bg-mask-alpha = mask / 100` |
| `blur` | `0` | 0–20 | 背景模糊度（px），映射为 `--bg-blur`，并联动 `--bg-scale = 1 + blur * 0.009` |
| `wallpaperId` | `'default'` | `'default'` 或壁纸记录 id | 当前壁纸；`'default'` 表示纯 CSS 默认静谧渐变背景，不占用 IndexedDB 记录 |

设置导入/导出：

- `exportSettings()` 生成 `aihome-offline-settings.json`，结构为 `{ app: 'AiHome 离线极简版', version: 2, exportedAt, settings, customQuotes }`。
- `importSettingsFile()` 接受带 `settings` 的对象或扁平设置对象，`sanitizeSettings({ ...DEFAULT_SETTINGS, ...rawSettings })` 归一化；自定义语录支持 `customQuotes` 或 `quotes` 数组。
- 单独导出自定义语录时文件名为 `aihome-custom-quotes.json`，内容为语录数组。

### 4.2 IndexedDB

- 数据库：`AiHomeOfflineDB`，版本 `1`。
- 对象仓库：`wallpapers`，`keyPath: 'id'`。
- 记录字段（`addWallpaperFromFile()` 创建）：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | string | `wp_<时间戳36进制>_<16位十六进制随机数>` |
| `name` | string | 原文件名，缺失时使用中文占位名 |
| `mime` | string | MIME 类型 |
| `kind` | string | `'video'` 或 `'image'` |
| `blob` | Blob/File | 原始壁纸文件 |
| `thumbBlob` | Blob \| null | JPEG 缩略图（质量 0.84，最大边长 560px）；失败时为 `null` |
| `size` | number | 文件字节数 |
| `createdAt` | number | 创建时间戳（列表按降序排列） |

允许的壁纸 MIME：图片 `image/jpeg`、`image/png`、`image/webp`、`image/gif`；视频 `video/mp4`、`video/webm`。视频缩略图在 `min(0.2s, duration / 2)` 处截帧。

## 5. 本地农历算法设计

- 支持范围：公历 `1900–2100`；超出范围或早于农历锚点时 `solarToLunar()` 抛出 `RangeError`。
- 数据常量（`lunar-data.js`）：
  - `LUNAR_BASE_YEAR = 1899`、`LUNAR_END_YEAR = 2100`，`LUNAR_YEAR_HEX` 共 202 项（1899–2100 农历年）。
  - 每年十六进制编码：低 4 位为闰月月份（0 表示无闰月），`0x10000 >> m`（m=1..12）表示该农历月为大月（30 天，否则 29 天），`0x10000` 位表示闰月天数（30 天或 29 天）。
  - `LUNAR_ANCHOR = { year: 1899, month: 1, day: 1, date: '1899-02-10' }`：1899 年正月初一对应公历 1899-02-10。
  - `SOLAR_TERMS` 为 201 个年份（索引 `year - 1900`，覆盖 1900–2100）的节气日表，每年 24 个日号，按月顺序排列，每月两个节气；名称顺序由 `SOLAR_TERM_ORDER` 给出（小寒、大寒、立春……冬至）。
  - `DAY_GZ_ANCHOR = { date: '1899-01-01', index: 5 }`：日干支纪日锚点。
- 换算流程：以 UTC 天序号计算目标日期相对锚点的偏移；逐年减去农历年总天数定位农历年；逐月扣减大小月与闰月天数定位农历月/日；由农历日索引映射中文日名（初一…三十）与月名（正月…腊月，闰月加“闰”）；节气通过 `getJieQi()` 按公历月匹配节气日表；节日由 `LUNAR_FESTIVALS`、`SOLAR_FESTIVALS` 与“腊月最后一天为除夕”生成。
- 干支：
  - 年干支：`((lunarYear - 4) % 60 + 60) % 60` 查 60 甲子。
  - 月干支：以立春节气划分干支年，按十二“节”对应的月支与五虎遁公式计算。
  - 日干支：相对 `DAY_GZ_ANCHOR` 的 UTC 天数差取模 60。
  - 生肖：`ZODIAC[((lunarYear - 4) % 60 + 60) % 12]`。
- `getDateInfo()` 返回 `{ year, month, day, weekday, lunar, jieQi, festivals, highlight, ganZhiLine }`；`lunar` 含 `year/month/signedMonth/day/isLeap/monthName/dayName/lunarText/yearGanZhi/monthGanZhi/dayGanZhi/zodiac/jieQi/lunarFestivals/solarFestivals/festivals/monthDays/isBigMonth`。

## 6. 1:1 极简排版规范

以下数值为原版实机在 1600×900 下的计算样式/坐标，也即当前 `style.css` 的默认值：

- 默认背景：`#bg-stage` 使用 `--default-bg` 纯 CSS 深海渐变（两层 `radial-gradient` 微光 + 一层 `linear-gradient` 深蓝黑底），不加载任何图片或视频；设置抽屉的「默认静谧背景」卡片以 `.wp-default-preview` 复用同一渐变。仅当用户导入并选中本地壁纸时，才通过 Blob URL 显示 `#bg-image` 或 `#bg-video`；切回默认时隐藏并清空媒体元素。
- 全局字体：`--font-sans: "Segoe UI", Arial, "Microsoft Yahei", sans-serif`；`body` 字号 14px、字重 400。
- 主内容容器 `.minimalism`：`position: absolute; top: 15%; left: 50%; transform: translateX(-50%); display: flex; flex-direction: column; gap: 180px; width: max-content; max-width: 90vw; color: #fff; text-align: center`。宽度随最宽子元素（一言文本）收缩，时钟与日期随容器水平居中。
- `.clock-wrap`：flex 纵列，`gap: 10px`。
  - `.clock`：80px / 700 / `line-height: normal` / `letter-spacing: normal` / 居中对齐 / 无文字阴影；文本为 `HH : mm : ss`（关闭秒数时为 `HH : mm`），12 小时制追加 16px 的上午/下午标记。
  - `.date-line`：16px / 400 / 居中 / 无阴影；开启农历时显示 `YYYY 年 M 月 D 日 星期X <desc> · <state>`，`desc` 依次取节气、初一月份（十一月显示“冬月”）、长度小于 4 的节日或农历日名，`state` 为最后一个节日或“今天无日程”；关闭农历时只显示公历与星期。
- 每日一言 `.quote-section`：相对定位，`padding: 20px`，`margin-top: -20px`，28px / 400 / 居中 / 无阴影；默认仅显示正文，无引号与出处行。
  - 悬停胶囊 `.quote-hover-pill`：`position: absolute; bottom: -20px; right: 40px; padding: 4px 16px; border-radius: 31px; background: rgba(255,255,255,0.5); backdrop-filter: blur(20px); gap: 4px`，默认 `opacity: 0`，悬停或获得焦点时显示；出处标签仅在非空时显示；复制/换一句按钮 32×32、颜色 `#333`、悬停底色 `rgba(43,42,42,0.12)`。
- 搜索框外层 `.search-section`：`position: absolute; top: var(--search-top, 36vh); left: 50%; transform: translateX(-50%); width: var(--search-width, 38vw); height: var(--search-height, 64px); padding: 6px 8px; max-width: 85vw; min-width: 240px`。
  - 内层 `.search-box`：宽高 100%（默认 1600×900 下为 592×52）、圆角 `var(--search-radius, 30px)`、背景 `rgba(255,255,255,var(--search-opacity, 0.8))`、默认无边框无阴影无 `backdrop-filter`；聚焦时背景纯白并显示阴影 `0 6px 8px -2px rgba(0,0,0,0.35)`。
  - 左侧引擎按钮：高 100%、`padding: 0 16px`、`gap: 4px`、圆角 9999px、图标 24×24 `object-fit: contain`、箭头 10×10 `opacity: 0.5` 颜色 `rgb(120,120,120)`。
  - 输入框：`flex: 1`、`padding-left: 4px`、`font-family: Arial`、14px / 400、placeholder 颜色 `rgb(117,117,117)`。
  - 右侧搜索按钮：高 100%、宽 47px（padding 0 16 + 15px 图标）、`margin-right: 3px`、透明背景、图标颜色 `rgb(120,120,120)`。
- 设置齿轮 `.settings-btn`：`position: fixed; top: 10px; right: 10px; width: 46px; height: 46px; padding: 12px; border-radius: 46px; background: transparent; border: 0; box-shadow: none`，图标 22×22 白色；悬停背景 `rgba(4,37,25,0.72)`。
- 响应式：`max-width: 720px` 时对时钟与一言字号使用 `clamp()`；`max-width: 640px` 时收窄 `.minimalism` 与搜索框上限。
