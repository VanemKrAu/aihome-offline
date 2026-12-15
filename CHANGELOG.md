# 变更日志

本项目遵循语义化版本号；版本号与 `extension/manifest.json` 保持一致。

## v2.0.0 - 2026-12-15

### 新增

- 纯本地离线重构版浏览器新标签页扩展（Manifest V3、原生 HTML/CSS/ES Modules、无构建步骤）。
- 1:1 极简界面：时钟、日期/农历副标题、每日一言、居中搜索框与右上角设置齿轮。
- 默认静谧背景：纯 CSS 深海蓝黑渐变（`radial-gradient` / `linear-gradient`，不依赖图片或视频文件，零请求、零 404）；设置抽屉保留同款渐变缩略图「默认静谧背景」卡片。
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
  - 每日一言默认态仅显示纯白正文，无 `「」` 引号、无出处占位行；悬停时在右下角浮现 `rgba(255,255,255,0.5)` + `blur(20px)` + 31px 圆角的半透明胶囊，含出处标签（如有）与 32×32 的复制/换一句按钮。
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
- 离线审计：扫描扩展 14 个文本文件，17 处 URL 命中全部为白名单（SVG 命名空间、搜索模板、用户输入 URL 归一化），0 违规。
- 端到端浏览器测试：22 项检查通过，0 console error、0 page error、0 外部请求、0 失败请求。
