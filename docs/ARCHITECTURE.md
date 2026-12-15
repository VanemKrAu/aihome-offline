# 架构说明

## 1. 总览

`AiHome Offline` 是一个无需构建步骤的 Manifest V3 新标签页扩展：浏览器直接加载 `extension/` 目录；`newtab.html` 先以同步普通脚本加载 `js/engines-sync.js`、`js/quotes-sync.js`、`js/boot.js`、`js/lunar-data.js`、`js/lunar-sync.js` 与 `js/prepaint.js` 完成首帧前初始化，再通过原生 ES Module 加载 `js/app.js`；所有计算、存储与展示都在本地浏览器完成，没有后台脚本、内容脚本、远程 API 或第三方运行时依赖。

## 2. 模块职责

| 文件 | 职责 |
| --- | --- |
| `extension/manifest.json` | MV3 清单：声明 `chrome_url_overrides.newtab = newtab.html`、版本 `2.0.0`、`permissions: []`、扩展页 CSP `script-src 'self'; object-src 'self';`，无 `host_permissions` / `background` / `update_url`。 |
| `extension/newtab.html` | 页面结构：`<meta name="color-scheme" content="dark">`；深暗底色 `#050911` 背景层（`#bg-cover` 垫底、`#bg-image` 自定义图、`#bg-video` 视频三层，默认隐藏）与遮罩层、`.minimalism` 内的时钟/日期/每日一言（`#quote-section > .quote-box > #quote-text + #quote-hover-pill`，`quote-box` 紧贴文字宽度作为胶囊定位上下文）、居中搜索框与引擎/历史浮层、设置齿轮、四组设置抽屉（壁纸与外观、时钟与一言、搜索设置、数据备份与关于）、隐藏文件选择器与 toast；`#engine-icon` 不写死 `src`、输入框初始 placeholder 为空，避免预加载错误图标；`<head>` 同步引入 `js/engines-sync.js`、`js/quotes-sync.js`、`js/boot.js`、`js/lunar-data.js`、`js/lunar-sync.js`，主内容 DOM 后同步引入 `js/prepaint.js`。时钟/日期/一言初始节点留空，不写死占位文本。 |
| `extension/css/style.css` | 全部样式：`color-scheme: dark`；CSS 变量（`--default-bg` 深海渐变、`--search-*`、`--font-sans`、背景相关变量）、`html.is-booting` 首帧禁用全部 `transition/animation`、`prefers-reduced-motion` 降低动效、`#bg-stage` 默认深暗底色与 `.bg-stage--gradient` 门控渐变、固定宽度 `min(1040px, 90vw)` 的 `.minimalism` 防跳动布局、固定最小高度、默认渐变缩略图卡片、搜索框/浮层/设置抽屉/响应式规则；`.bg-media` 使用 `opacity 0.35s ease-out` 淡入（同时保留 filter/transform 过渡）；`.quote-box` 紧贴文字并带 `::after` 透明悬停桥接区，`.quote-hover-pill` 相对 `.quote-box` 正下方居中（`left: 50%; top: calc(100% + 8px); transform: translateX(-50%); width: max-content; white-space: nowrap`）。 |
| `extension/js/boot.js` | 同步首帧前脚本（普通脚本，无 `defer/module`）：给 `html` 加 `is-booting` 禁用首帧过渡；读取 `localStorage` 中的设置、默认媒体探测缓存、自定义壁纸轻量预览缓存与当前壁纸类型，设置遮罩/模糊/搜索框外观 CSS 变量与深暗底色，并设置 `html[data-bg-mode]`（`video` / `gradient` / `custom` / `pending`）。 |
| `extension/js/prepaint.js` | DOM 解析后、首次绘制前同步执行：写入真实时钟；调用同步农历计算 `window.AiHomeLunar.getDateInfo` + `formatDateLine` 写入完整日期/农历/节气/日程行；每日模式按 `aihome_offline_quote_cache_v1`、否则用同步 `quotes-sync.js` + 自定义语录按日期哈希直接选出当日句并写回缓存，随机模式读取 `aihome_offline_next_quote_v1`，写入 `#quote-text` 与 `#quote-from`；从同步 `window.AiHomeEngines` 取当前引擎元数据，首帧前写入正确 `.png/.svg` 图标与 placeholder（不依赖缓存、不写死 `.png`）；同步设置搜索框/一言显隐；按 `data-bg-mode` 只立即显示 `#bg-cover` 封面（默认封面或自定义预览 DataURL），`#bg-video` 保持 `is-hidden`/`opacity:0` 且首帧不挂载 `src`；通过 `showVideo()` 在双 rAF + 空闲回调后挂载视频并静默起播，用 `requestVideoFrameCallback` 连续 3 帧推进（降级 `timeupdate` 且 `currentTime > 0.12`）才移除 `is-hidden` 触发 0.35s 淡入，封面持续托底；在已确认渐变模式时添加 `.bg-stage--gradient`；其他情况保持 `#050911` 深暗静默底色；双 `requestAnimationFrame` 后移除 `is-booting` 恢复交互过渡。 |
| `extension/js/app.js` | 应用主逻辑：设置与其他 localStorage 数据的读取/校验/持久化、本地默认媒体检测（`detectDefaultAssets()`）与缓存复核、时钟与日期渲染（相等时跳过 DOM 写入）、每日/随机语录缓存与预抽、自定义语录、搜索引擎与本地历史（引擎浮层仅在打开时渲染图标，避免隐藏请求全部图标）、URL 识别与跳转、默认双模式背景/本地壁纸切换、统一调用 `showVideoElement()`（委托 `prepaint.js` 的视频延迟挂载/帧推进/淡入接管）或 `hideVideoElement()`，自定义图片 `img.decode()` 解码完成后才显示覆盖、自定义视频走同一套接管流程、自定义预览缓存与导入删除、设置 JSON 导入导出/重置、事件绑定与初始化。同步初始化在任何 `await` 之前完成。 |
| `extension/js/db.js` | IndexedDB 封装：打开/升级 `AiHomeOfflineDB`，读写删除 `wallpapers` 对象仓库，生成图片与视频缩略图。 |
| `extension/js/engines-sync.js` | 同步经典脚本，挂载 `globalThis.AiHomeEngines`：8 个引擎定义（`key`、`label`、`shortLabel`、本地图标路径 `.png/.svg`、`searchUrl` 模板），默认 `bing`，`getEngine()` 对未知 key 兜底返回第一个引擎。 |
| `extension/js/engines.js` | 薄 ES Module wrapper：副作用导入 `engines-sync.js` 后重新导出 `globalThis.AiHomeEngines` 的 API，供 `app.js` 复用。 |
| `extension/js/quotes-sync.js` | 同步经典脚本，挂载 `globalThis.AiHomeQuotesData`：与 `quotes.json` 完全一致的 437 条本地语录数组；供 `prepaint.js` 首帧前按日期哈希直接选出每日句并写入缓存，避免首次无缓存时先兜底再异步改字。`verify-quotes.mjs` 会校验两者严格一致。 |
| `extension/js/lunar-data.js` | 同步经典数据脚本（无 ESM 语法），挂载 `globalThis.AiHomeLunarData`：`LUNAR_BASE_YEAR`、`LUNAR_END_YEAR`、`LUNAR_YEAR_HEX`、`SOLAR_TERMS`、`SOLAR_TERM_ORDER`、`DAY_GZ_ANCHOR`、`LUNAR_ANCHOR`。 |
| `extension/js/lunar-sync.js` | 同步经典算法脚本，挂载 `globalThis.AiHomeLunar`：1900–2100 公历转农历、闰月、干支、生肖、二十四节气、节日与 `formatDateLine()`；浏览器首帧可直接调用。 |
| `extension/js/lunar.js` | 薄 ES Module wrapper：通过副作用导入 `lunar-data.js` / `lunar-sync.js` 后重新导出 `globalThis.AiHomeLunar` 的 API，供 `app.js` 与 Node 的 `verify-lunar.mjs` 复用。 |
| `extension/data/quotes.json` | 437 条本地校对语录，JSON 数组，字段为 `hitokoto`、`from`、`creator`。 |
| `extension/assets/` | 仓库内静态资源：扩展图标（16/48/128 PNG）与 8 个引擎图标（PNG/SVG）；可选的本地默认媒体 `default-wallpaper.mp4` 与 `default-wallpaper-cover.png` 不纳入 Git（已被 `.gitignore` 忽略），由用户按需放置并自动检测启用。 |

## 3. 启动与数据流

首帧关键路径：

1. `<head>` 中同步加载 `engines-sync.js`、`quotes-sync.js`、`boot.js`、`lunar-data.js`、`lunar-sync.js`：给 `html` 加 `is-booting` 禁用首帧过渡；读取 `aihome_offline_settings_v1`、`aihome_offline_default_assets_v1`、`aihome_offline_custom_preview_v1` 缓存并设置 CSS 变量/背景模式；若当前自定义壁纸或缓存缺失，背景保持 `#050911`，不提前显示渐变。
2. 主内容 DOM 后同步 `prepaint.js`：写入真实时钟；用同步 `AiHomeLunar` 直接算出完整公历+农历+节气+节日行；每日模式优先读当日缓存，缺失时用同步 `AiHomeQuotesData`（+ 自定义语录）按日期哈希选出当日句并写缓存，随机模式读预抽下一句；用同步 `AiHomeEngines` 写入正确的 `.png/.svg` 引擎图标与 placeholder；缓存命中本地视频时只立即显示 `#bg-cover` 封面，视频保持 `opacity:0` 且不挂载 `src`，由 `showVideo()` 在双 rAF + 空闲回调后挂载并静默起播；缓存命中无视频且默认壁纸时才添加 `.bg-stage--gradient`；自定义壁纸先显示轻量预览 DataURL `#bg-cover`；双 rAF 后移除 `is-booting`。
3. ES Module `app.js` 的 `init()` 在任何 `await` 之前同步完成：`syncSettingsUI()`、`updateEngineUI()`（写入引擎 UI 缓存）、`renderCustomQuotes()`、`bindEvents()`、`applyAppearanceVars()`、`currentQuote = getInitialQuote()`、`startClock()`；缓存已知或自定义壁纸时立即调用 `applyWallpaper()`（视频接管复用 `prepaint.js` 状态，不会重复挂载）。
4. 随后才异步执行 `loadQuotes()` 与 `detectDefaultAssets()`；每日模式若存在同日有效缓存且与当前显示一致则直接保留不写 DOM，否则按日期哈希选取；随机模式保留当前显示句并用后台预抽下一句写入 `aihome_offline_next_quote_v1`；默认媒体探测结果写入 `aihome_offline_default_assets_v1` 缓存（含 `hasVideo`、`hasCover`、`activeWallpaperId`）并复核本地文件是否存在。
5. `startClock()`：初始化时先记录当日 `lastDateKey` 防止无意义重写；每秒对齐当前毫秒调度 `renderClock()`（文字相等时不写 DOM）；跨日期时刷新日期并重选每日一句。

搜索提交 `submitSearch()`：

- 若输入被 `isProbablyUrl()` 识别为 URL / localhost / IPv4 / 域名，则通过 `toNavigableUrl()` 补全协议后直接打开，不写入搜索历史。
- 否则拼接当前引擎的 `searchUrl + encodeURIComponent(query)`，并按设置写入本地历史（最多 12 条）。
- 根据 `searchOpenMode` 在当前标签页（`window.location.href`）或新标签页（`window.open(url, '_blank', 'noopener,noreferrer')`）打开。

每日一言选择与首帧预抽：

- 每日一句模式：`prepaint.js` 读取 `aihome_offline_quote_cache_v1`（`{ mode: 'daily', date, hitokoto, from, creator }`）直接填入首帧；若首次无缓存，则用同步 `quotes-sync.js`（`window.AiHomeQuotesData`）与本地自定义语录按 `hashString(YYYY-MM-DD)` 取模选出当日句并写回缓存，首帧即显示正确当日句；`app.js` 加载 437 条语录后，若存在同日有效缓存且与当前显示一致则保持 DOM 不变。手动刷新或跨日时同步更新缓存。
- 随机模式：切换/刷新时在后台预抽下一句写入 `aihome_offline_next_quote_v1`；下次新开标签页 `prepaint.js` 消费该预抽句并首帧显示；`app.js` 加载语录后**不改当前显示句**，只在后台再随机抽一条（避开当前句）覆盖 `aihome_offline_next_quote_v1` 留给下一次打开。
- 仅在同步语录数据不可用或语录库加载失败时才回退兜底句（`长风破浪会有时，直挂云帆济沧海。` / `《行路难·其一》 · 李白` 等 3 条）。`verify-quotes.mjs` 强制校验 `quotes-sync.js` 与 `quotes.json` 数据一致。

## 4. 本地存储 Schema

### 4.1 localStorage

| Key | 类型 | 说明 |
| --- | --- | --- |
| `aihome_offline_settings_v1` | JSON 对象 | 设置项，读取时经 `sanitizeSettings()` 做类型与边界校验。 |
| `aihome_offline_custom_quotes_v1` | JSON 数组 | 自定义语录列表，每项 `{ hitokoto, from, creator }`；读取时 trim 并按 `hitokoto` 去重。 |
| `aihome_offline_search_history_v1` | JSON 数组 | 搜索历史，每项 `{ query, time }`，按最近优先保存，最多 12 条（`MAX_HISTORY = 12`）。 |
| `aihome_offline_default_assets_v1` | JSON 对象 | 本地默认媒体探测缓存：`{ hasVideo, hasCover, activeWallpaperId }`，供 `boot.js`/`prepaint.js` 首帧前判断背景模式。 |
| `aihome_offline_quote_cache_v1` | JSON 对象 | 每日一句缓存 `{ mode: 'daily', date: 'YYYY-MM-DD', hitokoto, from, creator }`，首帧直接显示并避免二次改写。 |
| `aihome_offline_next_quote_v1` | JSON 对象 | 随机模式预抽下一句 `{ hitokoto, from, creator }`，首帧显示当前句，加载后后台预抽下下次。 |
| `aihome_offline_custom_preview_v1` | JSON 对象 | 当前自定义壁纸的轻量缩略图缓存 `{ id, kind, dataUrl }`（DataURL 上限约 360KB），用于 IndexedDB 读取前首帧托底。 |
| `aihome_offline_engine_ui_v1` | JSON 对象 | 搜索引擎 UI 缓存 `{ key, label, shortLabel, icon }`，供 `prepaint.js` 首帧前同步引擎图标与 placeholder。 |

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
| `wallpaperId` | `'default'` | `'default'` 或壁纸记录 id | 当前壁纸；`'default'` 表示内置默认背景（检测到本地 `assets/default-wallpaper.mp4` 时为视频，否则为纯 CSS 渐变），不占用 IndexedDB 记录 |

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

- 默认背景三层与双模式：`#bg-stage` 默认深暗 `#050911`，仅确认无本地视频的默认模式时才加 `.bg-stage--gradient` 使用 `--default-bg` 深海渐变（两层 `radial-gradient` 微光 + 一层 `linear-gradient` 深蓝黑底）。`#bg-stage` 内按 DOM 顺序放置 `#bg-cover`（独立封面/自定义预览垫底层）、`#bg-image`（自定义图片）、`#bg-video`（视频层，不使用 `poster` 属性）：
  - 检测到默认 MP4：`prepaint.js` 首帧前立即显示 `#bg-cover`（`assets/default-wallpaper-cover.png`），`#bg-video` 保持 `is-hidden`（`opacity: 0`）且首帧不设置 `src`；`showVideo()` 在双 `requestAnimationFrame` + `requestIdleCallback`（无则 `setTimeout`）后才挂载 `src` 并静默 `play()`；安装 `requestVideoFrameCallback`，要求 `readyState >= 2 && videoWidth > 0 && !paused` 且 `mediaTime` 连续 3 帧递增（回调间隔 ≤500ms、无卡死）才移除 `is-hidden`，通过 `.bg-media` 的 `opacity 0.35s ease-out` 平滑淡入到 1；不支持 `requestVideoFrameCallback` 或 1.6s 看门狗超时则降级监听 `timeupdate/playing/canplay/loadeddata` 且 `currentTime > 0.12`；`#bg-cover` 全程保持显示托底；设置抽屉默认卡片显示封面图、徽标「内置视频」与名称「默认动态壁纸」。
  - 未检测到 MP4：隐藏 `#bg-cover`/`#bg-image`/`#bg-video`，显示 CSS 渐变；设置抽屉默认卡片使用 `.wp-default-preview` 渐变缩略图，显示「内置渐变」与「默认静谧背景」。
  - 用户导入并选中本地壁纸时：若存在匹配的 `aihome_offline_custom_preview_v1` 缩略图则首帧先铺在 `#bg-cover`；图片等待新 Blob URL 经 `img.decode()`（失败回退 `load`）完全解码后才移除 `#bg-image` 的 `is-hidden` 淡入覆盖显示；自定义视频同样调用 `showVideo()`，走与默认视频完全相同的延迟挂载、连续帧推进与封面托底淡入流程；`#bg-cover` 持续托底，切回默认时按双模式重新渲染。
  - 本地默认检测由 `detectDefaultAssets()` 通过 `chrome.runtime.getPackageDirectoryEntry` + `root.getFile(path, { create: false })` 完成（`NotFoundError` 仅回调返回 `false`，不产生 console/page error，也不请求缺失文件）。
- 全局字体：`--font-sans: "Segoe UI", Arial, "Microsoft Yahei", sans-serif`；`body` 字号 14px、字重 400。
- 主内容容器 `.minimalism`：`position: absolute; top: 15%; left: 50%; transform: translateX(-50%); display: flex; flex-direction: column; gap: 180px; width: min(1040px, 90vw); align-items: center; pointer-events: none; color: #fff; text-align: center`。固定宽度确保时钟、日期、每日一言各自独立水平居中，不因任意文本长度变化影响时钟或容器 X/Y 坐标；`.clock-wrap` 与 `.quote-section` 设 `pointer-events: auto`。
- `.clock-wrap`：flex 纵列，`align-items: center`，`gap: 10px`。
  - `.clock`：80px / 700 / `line-height: normal` / `letter-spacing: normal` / 居中对齐 / 无文字阴影 / `min-height: 1.325em`（1600×900 下高度 106px）；文本为 `HH : mm : ss`（关闭秒数时为 `HH : mm`），12 小时制追加 16px 的上午/下午标记。
  - `.date-line`：16px / 400 / 居中 / 无阴影 / `min-height: 1.3125em`（高度 21px）；开启农历时显示 `YYYY 年 M 月 D 日 星期X <desc> · <state>`，`desc` 依次取节气、初一月份（十一月显示“冬月”）、长度小于 4 的节日或农历日名，`state` 为最后一个节日或“今天无日程”；关闭农历时只显示公历与星期。由于 `prepaint.js` 同步计算完整日期，首帧即占满固定高度。
- 每日一言 `.quote-section`：`display: flex; justify-content: center; align-items: flex-start; width: 100%`，`padding: 20px`，`margin-top: -20px`，`min-height: 77px`，28px / 400 / 居中 / 无阴影；内部 `.quote-box` 为 `position: relative; display: inline-block; max-width: 100%` 紧贴文字宽度，`::after` 在文字下方提供 12px 透明悬停桥接区；默认仅显示正文，无引号与出处行。首帧文本由 `prepaint.js` 从每日缓存/同步按日哈希/随机预抽/兜底句同步写入，后续加载完成不改写 DOM。
  - 悬停胶囊 `.quote-hover-pill`：相对 `.quote-box` 定位 `position: absolute; top: calc(100% + 8px); left: 50%; transform: translateX(-50%); width: max-content; white-space: nowrap; padding: 4px 16px; border-radius: 31px; background: rgba(255,255,255,0.5); backdrop-filter: blur(20px); gap: 4px`，默认 `opacity: 0`，悬停或获得焦点时显示，紧贴文字正下方居中（实测胶囊中心与文字中心 `centerDeltaX = 0`、`topGap = 8px`）；出处标签仅在非空时显示；复制/换一句按钮 32×32、颜色 `#333`、悬停底色 `rgba(43,42,42,0.12)`。
- 搜索框外层 `.search-section`：`position: absolute; top: var(--search-top, 36vh); left: 50%; transform: translateX(-50%); width: var(--search-width, 38vw); height: var(--search-height, 64px); padding: 6px 8px; max-width: 85vw; min-width: 240px`。
  - 内层 `.search-box`：宽高 100%（默认 1600×900 下为 592×52）、圆角 `var(--search-radius, 30px)`、背景 `rgba(255,255,255,var(--search-opacity, 0.8))`、默认无边框无阴影无 `backdrop-filter`；聚焦时背景纯白并显示阴影 `0 6px 8px -2px rgba(0,0,0,0.35)`。
  - 左侧引擎按钮：高 100%、`padding: 0 16px`、`gap: 4px`、圆角 9999px、图标 24×24 `object-fit: contain`、箭头 10×10 `opacity: 0.5` 颜色 `rgb(120,120,120)`。
  - 输入框：`flex: 1`、`padding-left: 4px`、`font-family: Arial`、14px / 400、placeholder 颜色 `rgb(117,117,117)`。
  - 右侧搜索按钮：高 100%、宽 47px（padding 0 16 + 15px 图标）、`margin-right: 3px`、透明背景、图标颜色 `rgb(120,120,120)`。
- 设置齿轮 `.settings-btn`：`position: fixed; top: 10px; right: 10px; width: 46px; height: 46px; padding: 12px; border-radius: 46px; background: transparent; border: 0; box-shadow: none`，图标 22×22 白色；悬停背景 `rgba(4,37,25,0.72)`。
- 响应式：`max-width: 720px` 时对时钟与一言字号使用 `clamp()`；`max-width: 640px` 时收窄 `.minimalism` 与搜索框上限。
