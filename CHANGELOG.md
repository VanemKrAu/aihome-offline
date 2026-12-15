# 变更日志

本项目遵循语义化版本号；版本号与 `extension/manifest.json` 保持一致。

## v2.0.0 - 2026-12-15

### 新增

- 纯本地离线重构版浏览器新标签页扩展（Manifest V3、原生 HTML/CSS/ES Modules、无构建步骤）。
- 1:1 极简界面：时钟、日期/农历副标题、每日一言、居中搜索框与右上角设置齿轮。
- 双模式默认背景：无本地媒体时使用纯 CSS 深海蓝黑渐变（`radial-gradient` / `linear-gradient`，不依赖图片或视频文件，零请求、零 404）；若本地 `extension/assets/` 存在 `default-wallpaper.mp4`（及可选封面 `default-wallpaper-cover.png`，均已 `.gitignore` 忽略），通过 `chrome.runtime.getPackageDirectoryEntry` 静默检测并自动全屏静音循环播放视频，设置卡片优先展示封面；缺失时无控制台错误回退渐变卡片。
- 首帧防闪烁与布局稳定：新增同步 `js/boot.js`（`<head>`）、`js/prepaint.js`（主内容 DOM 后）、同步经典引擎脚本 `js/engines-sync.js`（`engines.js` 薄 ESM wrapper，修正非必应 `.svg` 引擎首帧误用 `.png` 的问题）、同步语录数据脚本 `js/quotes-sync.js`（`prepaint.js` 首次无缓存时按日期哈希直接算出每日句并写缓存，消除首次打开先兜底再异步改字）与同步经典农历脚本 `js/lunar-data.js` / `js/lunar-sync.js`（`lunar.js` 保留薄 ESM wrapper），在 First Paint 前完成真实时钟、完整公历+农历日期行、每日/随机预抽/兜底语录、正确引擎图标/placeholder、搜索框外观与背景状态；默认底色改为深暗 `#050911`，`<meta name="color-scheme" content="dark">` + CSS `color-scheme: dark` 防止系统浅色白闪；`html.is-booting` 在首帧禁用全部过渡/动画并通过双 rAF 恢复；移除 `00 : 00 : 00` 占位；`.minimalism` 固定为 `width: min(1040px, 90vw); align-items: center; pointer-events: none`，`.clock`/`.date-line` 设固定 `min-height`，消除内容异步插入导致的整体重排跳动；`prefers-reduced-motion: reduce` 下降低动效；移除 HTML 硬编码引擎图标/placeholder，引擎浮层图标仅在打开时加载。
- 每日一言悬停浮窗定位修复：`#quote-section` 内增加紧贴文字宽度的 `.quote-box`（`position: relative; display: inline-block; max-width: 100%`）作为定位上下文，浮窗改为 `top: calc(100% + 8px); left: 50%; transform: translateX(-50%); width: max-content; white-space: nowrap`，不再相对 1040px 容器右对齐跑偏；增加 `::after` 透明悬停桥接区，鼠标从文字滑向胶囊不中断；实测胶囊中心与文字中心偏差 0px、距文字底部 8px。
- 每日/随机一言首帧缓存：新增 `aihome_offline_quote_cache_v1`（每日同一天缓存）与 `aihome_offline_next_quote_v1`（随机模式预抽下一句）；`prepaint.js` 首帧直接填入 `#quote-text` 与 `#quote-from`，`app.js` 加载语录后每日模式同缓存跳过 DOM 写入、随机模式保持当前句并后台预抽下一次使用。修复 `startClock()` 初始 tick 提前用空语录库覆盖缓存、以及手动换句后重新打开被日期目标覆盖的问题。
- 背景封面垫底、视频冷启动平滑接管与自定义预览：`#bg-stage` 内新增独立 `<img id="bg-cover">` 垫底层，本地视频不再使用 `<video poster>`；首帧只渲染封面，双 rAF + 空闲回调后才挂载视频 `src` 并静默起播；利用 `requestVideoFrameCallback` 连续 3 帧 `mediaTime` 推进（降级 `timeupdate` 且 `currentTime > 0.12`）确认无卡死后再以 `.bg-media` 的 `opacity 0.35s ease-out` 淡入覆盖封面，封面全程托底；自定义壁纸缩略图 DataURL 缓存到 `aihome_offline_custom_preview_v1`，新开标签页在 IndexedDB 读取完成前先用轻量预览图铺底；自定义图片额外等待 `img.decode()`（失败回退 `load`）完全解码后显示，自定义视频与默认视频走同一套平滑接管流程；本机默认视频资产同步优化为 1080p30、无音轨、2s 关键帧、`moov` 前置的 faststart MP4，封面取自优化视频第 0 帧（本地忽略文件，不随仓库分发）。
- 本地壁纸库：支持通过「导入本地壁纸」选择本地 JPG / PNG / WebP / GIF / MP4 / WebM 图片或视频，自动生成缩略图并存储于 IndexedDB `AiHomeOfflineDB -> wallpapers`，支持点击切换与删除。
- 本地视频缩略图生成（截取 0.2 秒处帧）与图片缩略图生成，最大边长 560px。
- 背景遮罩暗度（0–80%）、背景模糊度（0–20px）、搜索框宽度/高度/圆角/透明度/垂直位置微调。
- 1900–2100 年本地农历、干支、生肖、二十四节气与公历/农历节日计算。
- `extension/data/quotes.json` 内置 437 条去重并校对出处的每日一言，支持每日一句 / 每次随机、自定义语录管理与 JSON 导入导出。
- 8 个内置本地图标搜索引擎（必应、百度、Google、DuckDuckGo、知乎、小红书、GitHub、Bilibili），支持本地搜索历史（最多 12 条）、URL/localhost/IP 直连识别与当前标签/新标签打开方式。
- 设置 JSON 导入/导出与一键重置。
- 测试脚本：离线外联审计、语录校验、农历固定关键日期断言，以及 Python Playwright 端到端浏览器测试。

### 视觉对齐（1:1 复刻）

- 通过 Playwright 运行原版 v1.3.7 并读取 1600×900 下的真实 DOM 计算样式与坐标，据此校准：
  - 全局无衬线字体栈 `"Segoe UI", Arial, "Microsoft Yahei", sans-serif`；时钟 80px/700、日期 16px/400、一言 28px/400，均无文字阴影。
  - `.minimalism` 位于 `top: 15%`、水平居中、`gap: 180px`；时钟与日期间距 10px；一言 `padding: 20px`、`margin-top: -20px`。
  - 日期副标题格式：`2026 年 12 月 15 日 星期二 初七 · 今天无日程`。
  - 每日一言默认态仅显示纯白正文，无 `「」` 引号、无出处占位行；悬停时在文字正下方居中浮现 `rgba(255,255,255,0.5)` + `blur(20px)` + 31px 圆角的半透明胶囊，含出处标签（如有）与 32×32 的复制/换一句按钮。
  - 搜索框外层宽度 38vw、高 64px、`top: 36vh`、`padding: 6px 8px`；内层胶囊圆角 30px、`rgba(255,255,255,0.8)`、默认无阴影无模糊；输入框 `Arial 14px`。
  - 右上角设置按钮 46×46、`right/top: 10px`、无边框无底色无阴影、22px 白色图标。

### 安全与隐私

- `manifest_version: 3`、`permissions: []`、无 `host_permissions`、无 `background`、无 `update_url`。
- CSP：`script-src 'self'; object-src 'self';`。
- 移除在线公告、AI 对话、在线壁纸、远程每日一言、远程搜索列表、登录校验、统计上报等所有联网能力。
- 所有设置、自定义语录与搜索历史保存在 `localStorage`；本地壁纸保存在 IndexedDB；仅 `fetch('./data/quotes.json')` 读取扩展内置本地资源。

### 测试与校验

- 语录校验：437 条、437 个唯一正文，出处格式与黑名单配对检查 0 失败。
- 农历校验：`tests/verify-lunar.mjs` 固定关键日期断言 0 失败；开发阶段另以 73,414 天全量 oracle 核对通过（该 6.2MB oracle 源自原版闭源扩展包，不随仓库分发，已列入 `.gitignore`）。
- 离线审计：扫描扩展 19 个文本文件，17 处 URL 命中全部为白名单（SVG 命名空间、搜索模板、用户输入 URL 归一化），0 违规。
- 端到端浏览器测试：主流程检查、每日/随机首帧零跳变抓帧、布局坐标零位移、SVG 引擎首帧、多设置组合与自定义语录首帧、自定义预览首帧托底、一言悬停胶囊居中与桥接、视频平滑接管（首帧封面托底/延迟挂载/3 帧推进淡入/持续播放）、`is-booting`/减弱动效、本地视频封面托底与“无本地默认媒体回退渐变”场景全部通过，0 console error、0 page error、0 外部请求、0 失败请求。
