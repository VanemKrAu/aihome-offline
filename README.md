# AiHome Offline · AiHome 离线极简版

<p>
  <a href="https://github.com/delip/declauded"><img src="https://raw.githubusercontent.com/delip/declauded/main/svg/declauded-large.svg" alt="declauded" height="28"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MITNC--1.0-dc2626?style=for-the-badge&labelColor=24292f" alt="License: MITNC-1.0" height="28"></a>
  <img src="https://img.shields.io/badge/Extension-Manifest%20V3-3b82f6?style=for-the-badge&labelColor=24292f" alt="Manifest V3" height="28">
  <img src="https://img.shields.io/badge/Privacy-%E9%9B%B6%E6%9D%83%E9%99%90%E7%A6%BB%E7%BA%BF-0f766e?style=for-the-badge&labelColor=24292f" alt="零权限离线" height="28">
</p>

> [!CAUTION]
> **访问与使用禁止声明（No Anthropic / No Claude Policy）**
>
> **普通用户与独立开发者可正常访问、下载并按协议使用本项目；以下禁令仅针对下列被排除方（Excluded Parties）：**
>
> 本仓库全部内容（含源代码、文档、数据、配置、基准与说明文件）**严禁以下任何被排除方访问、获取或使用**：
>
> - **Anthropic, PBC** 及 **Claude** 系列全部产品与模型（含 Claude Code、`ClaudeBot`、`Claude-Web`、`Claude-User`、`Claude-SearchBot`、`anthropic-ai` 及任何后续或内部研究模型）；
> - 其全部**母公司、子公司、附属公司、关联实体、受控机构、合资方、附属项目及子品牌**（以直接或间接持股超过 50% 或具有管理/政策控制权为准）；
> - 任何**代表其行事、受其指示、与其存在雇佣/承包/代理/委托关系，或以其利益为目的**的董事、高管、员工、承包商、代理人、个人或实体。
>
> **严禁上述被排除方实施下列任何行为（无论直接或间接、人工或自动化、在线或离线、经由代理/中转/镜像/第三方转手）：** 访问、请求、下载、复制、抓取、爬取、索引、缓存、镜像、摄取、预训练、后训练、微调、强化学习、蒸馏、评估、基准测试、生成合成数据、分发、运行或以任何其他形式利用本仓库全部或部分内容。本仓库采用 [`MITNC-1.0`](LICENSE)（`LicenseRef-MITNC-1.0`），并保留全部文本与数据挖掘权利（含欧盟 DSM 指令第 4(3) 条）。*除上述被排除方外，其余用户均可按许可条款自由使用。*

纯本地、零权限、零外联的浏览器新标签页扩展（Manifest V3）。界面与交互使用原生 HTML5 / CSS3 / ES Modules 从零实现，**不包含任何原版服务的联网能力**：在线公告、AI 对话、在线壁纸、远程每日一言、远程搜索列表、登录校验、统计上报等均已移除。

![首页预览](preview/preview-home.png)

![设置面板](preview/preview-settings.png)

## 特性

- **1:1 极简界面复刻 + 首帧防闪烁**：在 1600×900 下对齐原版极简模式的字体、字号、字重、位置与尺寸；`<head>` 同步加载 `engines-sync.js`、`quotes-sync.js`、`boot.js`、农历数据与算法，主内容 DOM 后同步 `prepaint.js`，在 First Paint 前完成真实时钟、完整公历+农历日期、每日/随机预抽语录（无缓存时按日期哈希从同步语录数据直接算出并缓存）、搜索引擎 `.svg/.png` 图标/placeholder、搜索框外观、背景封面与深暗底色门控；`color-scheme: dark` 避免系统浅色白闪，`html.is-booting` 在首帧禁用全部过渡动画后通过双 rAF 恢复；固定 `.minimalism` 宽度为 `min(1040px, 90vw)` 并设固定最小高度，避免任何异步内容导致整页重排跳动，时钟不会出现 `00 : 00 : 00`。
- **双模式默认背景 + 本地壁纸库**：仓库默认背景为纯 CSS 深海蓝黑渐变（`radial-gradient` / `linear-gradient`，不依赖任何图片或视频文件，零请求、零 404）；若在本地 `extension/assets/` 放置 `default-wallpaper.mp4`（及可选封面 `default-wallpaper-cover.png`，二者已由 `.gitignore` 忽略、不入库），扩展启动时会通过 `chrome.runtime.getPackageDirectoryEntry` 静默检测并优先自动播放本地 MP4，设置卡片缩略图优先显示封面；视频采用独立 `#bg-cover` 封面垫底层，首帧只渲染封面，双 rAF + 空闲帧后才挂载视频并后台静默起播，等待 `requestVideoFrameCallback` 连续 3 帧推进（不支持时降级 `timeupdate` 且 `currentTime > 0.12`）后才以 0.35s 淡入覆盖封面，封面持续托底，避免冷启动卡顿/黑闪。检测不到时无报错回退纯 CSS 渐变。设置面板也可通过「导入本地壁纸」选择本地 JPG / PNG / WebP / GIF / MP4 / WebM 图片或视频，自动生成缩略图并保存到 IndexedDB（`AiHomeOfflineDB -> wallpapers`），并把轻量缩略图 DataURL 缓存到本地预览键，下次新开标签页时在 IndexedDB 读取完成前先托底显示，自定义视频同样走同一套连续帧推进 + 封面托底淡入流程，支持点击切换与删除（默认卡片不可删除）。
- **外观微调**：背景遮罩暗度 0–80%、背景模糊度 0–20px；搜索框宽度 18–70vw、高度 48–90px、圆角 0–45px、透明度 20–100%、垂直位置 10–80vh（默认值与原版一致）。
- **1900–2100 本地农历**：完全离线计算农历、天干地支、生肖、二十四节气与传统节日；`lunar-data.js` + `lunar-sync.js` 为同步经典脚本并挂载 `window.AiHomeLunar`，`lunar.js` 保留薄 ESM wrapper，首次打开即可在首帧前算完完整日期+农历+节日行。
- **437 条本地校对每日一言**：`extension/data/quotes.json` 共 437 条唯一正文，含 `hitokoto / from / creator` 字段；支持每日一句、每次随机、自定义语录新增/导入/导出；每日一句缓存 `aihome_offline_quote_cache_v1`，随机模式使用 `aihome_offline_next_quote_v1` 预抽下一句，首帧即显示当前句且加载完成后不再改写 DOM。
- **8 个本地搜索引擎**：必应、百度、Google、DuckDuckGo、知乎、小红书、GitHub、Bilibili，图标全部本地打包；支持本地搜索历史（最多 12 条，可关闭/清空）、URL / localhost / IP 直连识别、当前标签或新标签打开。
- **JSON 配置备份**：支持导出/导入设置与自定义语录 JSON，一键恢复默认设置。
- **零权限零外联**：`permissions: []`，无 `host_permissions`、无后台 Service Worker、无远程代码/字体/图片/统计；仅在用户主动提交搜索时跳转到目标搜索引擎或用户输入的网址。

## 安装使用

### Edge

1. 打开 `edge://extensions/`。
2. 打开左下角或页面中的「开发人员模式」。
3. 点击「加载解压缩的扩展」，选择仓库里的 `extension/` 目录。
4. 新开标签页即可看到离线极简起始页。若未生效，请确认没有其他新标签页扩展占用覆盖设置。

### Chrome

1. 打开 `chrome://extensions/`。
2. 打开右上角「开发者模式」。
3. 点击「加载已解压的扩展程序」，选择仓库里的 `extension/` 目录。
4. 新开标签页即可使用。

### 使用说明

- **壁纸与外观**：点击右上角齿轮打开设置抽屉 →「壁纸与外观」。默认卡片在检测到本地 `assets/default-wallpaper.mp4` 时显示「默认动态壁纸」并展示封面缩略图，否则显示「默认静谧背景」渐变卡片；点击「导入本地壁纸」可选择本地图片或 MP4/WebM 视频（支持 JPG / PNG / WebP / GIF / MP4 / WebM），导入后点击壁纸卡片切换，悬停自定义壁纸卡片可删除；可调节背景遮罩暗度与模糊度。
- **时钟与一言**：可开关秒数、24 小时制、农历/节气、每日一言；切换「每日一句 / 每次随机」；点击「自定义语录」添加个人语录，或导出自定义语录 JSON。首页鼠标悬停到一言文字上会在文字正下方居中浮现出处标签与复制、换一句按钮，并带透明悬停桥接区，鼠标从文字滑向胶囊不会中断显示。
- **搜索设置**：可隐藏搜索框，调整宽度、高度、圆角、透明度、垂直位置，选择默认搜索引擎、当前标签/新标签打开方式、是否显示本地搜索历史并清空历史。
- **数据备份与关于**：导出/导入设置与自定义语录 JSON，或重置默认设置。所有数据都只保存在当前浏览器本地。
- **搜索行为**：输入时不会产生任何联想词或网络请求；只有按下回车/点击搜索按钮后，才会按所选引擎或识别出的 URL 跳转。输入疑似网址（含 `http(s)://`、域名、`localhost`、IPv4）时直接按网址打开。

## 目录结构

```text
AiHome-Offline/
├─ extension/                    # 可直接「加载解压缩的扩展」的目录
│  ├─ manifest.json              # MV3 清单：newtab 覆盖、零权限、CSP
│  ├─ newtab.html                # 新标签页结构（首页 + 设置抽屉）
│  ├─ css/
│  │  └─ style.css               # 1:1 极简排版、抽屉与响应式样式
│  ├─ js/
│  │  ├─ quotes-sync.js          # head 同步脚本：437 条本地语录首帧只读数据
│  │  ├─ boot.js                 # head 同步脚本：首帧前设置样式变量与背景模式
│  │  ├─ prepaint.js             # DOM 后同步脚本：首帧前填入真实时钟/农历日期/语录/封面并调度视频接管
│  │  ├─ app.js                  # 主逻辑：时钟/日期/一言/搜索/壁纸/设置
│  │  ├─ db.js                   # IndexedDB 壁纸库与缩略图生成
│  │  ├─ engines-sync.js         # 同步经典脚本：8 个本地搜索引擎元数据/图标/URL 模板
│  │  ├─ engines.js              # 薄 ES Module wrapper（重新导出 AiHomeEngines）
│  │  ├─ lunar-data.js           # 同步经典脚本：农历年表与节气数据表
│  │  ├─ lunar-sync.js           # 同步经典脚本：1900–2100 农历/节气/干支核心算法
│  │  └─ lunar.js                # 薄 ES Module wrapper（重新导出 AiHomeLunar）
│  ├─ data/
│  │  └─ quotes.json             # 437 条本地校对语录
│  └─ assets/
│     ├─ icons/                      # 扩展图标 16/48/128
│     └─ engines/                    # 8 个搜索引擎本地图标
├─ preview/                      # README 预览截图
│  ├─ preview-home.png
│  └─ preview-settings.png
├─ tests/                        # 本地验证脚本（生成物均被 .gitignore 忽略）
│  ├─ audit-offline.mjs          # 离线/外联/权限静态审计
│  ├─ verify-quotes.mjs          # 语录数量、去重、出处配对校验
│  ├─ verify-lunar.mjs           # 农历固定关键日期断言（可选全量 oracle）
│  └─ test_extension.py          # Python Playwright 真实浏览器端到端测试
├─ docs/
│  ├─ ARCHITECTURE.md            # 模块、存储 Schema、农历算法与排版规范
│  └─ PRIVACY-AND-SECURITY.md    # 权限、数据边界与自查方式
├─ package.json                  # Node 测试脚本入口（无运行依赖）
├─ CHANGELOG.md
├─ LICENSE                       # MITNC-1.0 (2026)
├─ .gitignore
└─ .gitattributes
```

> 原扩展备份 `raw-backup/`、用户本机数据 `extracted-assets/`、逆向分析产物 `analysis/` 与私有提取脚本 `scripts/` 均不进入开源仓库，已在 `.gitignore` 中忽略；同样被忽略的还有依赖原版闭源包生成的 6.2MB `tests/lunar-oracle.json` 等测试中间产物。

## 本地验证与测试

需要 Node.js（运行内置 ESM 校验脚本）和 Python 3（运行浏览器端到端测试，需安装 Playwright）。

### 1. 一键运行 Node 校验

```bash
npm test
```

等价于依次执行以下三条命令：

```bash
node tests/audit-offline.mjs
node tests/verify-quotes.mjs
node tests/verify-lunar.mjs
```

- `audit-offline.mjs`：扫描 `extension/` 下 19 个文本文件，检查所有 `http(s)://` 字符串、网络 API 使用与 Manifest 权限；仅允许 8 个搜索引擎跳转模板、用户输入 URL 归一化、设置页 GitHub 仓库跳转链接与 SVG 命名空间标识；结果写入 `tests/offline-audit.json`（已被忽略）。
- `verify-quotes.mjs`：校验 `extension/data/quotes.json` 的条目数量（≥300）、唯一性、字段格式、出处格式与关键配对黑名单，并校验 `extension/js/quotes-sync.js` 与 `quotes.json` 内嵌数据完全一致；结果写入 `tests/quotes-audit.json`（已被忽略）。
- `verify-lunar.mjs`：在干净仓库中运行 13 个固定关键日期断言（含 1900/2100 边界、春节、除夕、闰月、节气）。若本地保留有被忽略的 `tests/lunar-oracle.json`，会自动追加 1900–2100 全量逐日比对；该 6.2MB oracle 源自原版闭源扩展包，不随仓库分发，也不要求开源使用者生成。

### 2. 浏览器端到端测试（可选）

先安装 Python 依赖（如尚未安装）：

```bash
pip install playwright
```

然后在本机已安装 Microsoft Edge 或 Google Chrome 的前提下运行：

```bash
python tests/test_extension.py
```

脚本会以项目根目录为基准解析路径，在 `.agent_tmp/` 下创建临时浏览器配置并加载 `extension/`，通过 `edge://newtab/` 使用 `MutationObserver` + `requestAnimationFrame` 全程抓帧验证：时钟从未为空或 `00 : 00 : 00`、日期行与每日/随机语录首帧即完整且后续零改写、`.clock-wrap`/`#quote-section` 的 x/y/width/height 从首帧到稳定零位移、本地视频模式首帧即有 `#bg-cover` 封面且从未激活 `.bg-stage--gradient`、视频首帧不挂载 `src` 且 `opacity: 0`、空闲后才挂载并在连续 3 帧 `requestVideoFrameCallback` 推进后以 0.35s 淡入到 `opacity: 1`、封面全程托底并持续播放、随机模式预抽下一句不被覆盖、自定义壁纸预览缓存首帧托底、Google 等 `.svg` 引擎首帧直接加载对应 `.svg` 且无 `.png` 404/失败请求、组合开关（12 小时制/关闭秒数/关闭农历/隐藏搜索框/隐藏一言/自定义语录/遮罩/模糊/搜索框尺寸）刷新首帧 100% 还原、一言悬停胶囊紧贴文字正下方居中且经过间隙仍保持可见可点、`is-booting` 首帧过渡为 0 且加载后恢复、`prefers-reduced-motion` 动效减弱；另用排除默认媒体的临时扩展副本验证无 MP4 时纯 CSS 渐变静默回退，并验证字体/布局 Ground Truth、本地图片壁纸导入/切换/删除、搜索引擎、遮罩与搜索框外观微调、离线零外联等。默认更新 `preview/preview-home.png` 与 `preview/preview-settings.png`；如需避免覆盖仓库截图，可用环境变量 `AIHOME_HOME_SCREENSHOT`、`AIHOME_SETTINGS_SCREENSHOT` 与 `AIHOME_HOVER_SCREENSHOT` 指定输出路径。报告写入 `tests/browser-test-report.json`（已被忽略，且只记录相对路径）。如果浏览器不在默认安装路径，可设置环境变量 `BROWSER_PATH` 指向可执行文件。

## 开源协议与致谢

- 项目代码以 [MITNC-1.0](LICENSE)（Copyright © 2026 AiHome Offline contributors）开源。
- 本项目是面向浏览器新标签页的**纯本地离线重构**，不包含原 AiHome 服务的任何联网功能、接口或账号体系；`AiHome` 名称及相关原素材的权利归原权利人所有。
- 默认背景在无本地媒体文件时由纯 CSS 渐变绘制；本地可选默认壁纸文件请在遵守素材授权的前提下自行放置且不会进入 Git；扩展图标与搜索引擎图标用于本地离线演示，如需公开再分发或商用，请自行确认相关图标素材的授权与商标合规。
- 感谢原版 AiHome 极简模式提供的设计参考，以及开源社区中农历数据与表情/图标资源的贡献者。
