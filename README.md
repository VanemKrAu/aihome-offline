# AiHome Offline · AiHome 离线极简版

纯本地、零权限、零外联的浏览器新标签页扩展（Manifest V3）。界面与交互使用原生 HTML5 / CSS3 / ES Modules 从零实现，**不包含任何原版服务的联网能力**：在线公告、AI 对话、在线壁纸、远程每日一言、远程搜索列表、登录校验、统计上报等均已移除。

![首页预览](preview/preview-home.png)

![设置面板](preview/preview-settings.png)

## 特性

- **1:1 极简界面复刻**：在 1600×900 下对齐原版极简模式的字体、字号、字重、位置与尺寸；时钟使用无衬线粗体，搜索框、齿轮按钮、每日一言与悬停操作胶囊均按实机测量值实现。
- **纯 CSS 默认静谧背景 + 本地壁纸库**：默认背景为纯 CSS 深海蓝黑渐变（`radial-gradient` / `linear-gradient`，不依赖任何图片或视频文件，零请求、零 404）；设置面板提供「默认静谧背景」渐变缩略图卡片，并可通过「导入本地壁纸」选择本地 JPG / PNG / WebP / GIF / MP4 / WebM 图片或视频，自动生成缩略图并保存到 IndexedDB（`AiHomeOfflineDB -> wallpapers`），支持点击切换与删除（默认渐变卡片不可删除）。
- **外观微调**：背景遮罩暗度 0–80%、背景模糊度 0–20px；搜索框宽度 18–70vw、高度 48–90px、圆角 0–45px、透明度 20–100%、垂直位置 10–80vh（默认值与原版一致）。
- **1900–2100 本地农历**：完全离线计算农历、天干地支、生肖、二十四节气与传统节日；日期副标题按原版格式展示公历日期、星期、农历日/节气/节日与日程状态文字。
- **437 条本地校对每日一言**：`extension/data/quotes.json` 共 437 条唯一正文，含 `hitokoto / from / creator` 字段；支持每日一句、每次随机、自定义语录新增/导入/导出；鼠标悬停即可查看出处（如有）、复制或换一句。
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

- **壁纸与外观**：点击右上角齿轮打开设置抽屉 →「壁纸与外观」。默认显示「默认静谧背景」渐变卡片；点击「导入本地壁纸」可选择本地图片或 MP4/WebM 视频（支持 JPG / PNG / WebP / GIF / MP4 / WebM），导入后点击壁纸卡片切换，悬停自定义壁纸卡片可删除；可调节背景遮罩暗度与模糊度。
- **时钟与一言**：可开关秒数、24 小时制、农历/节气、每日一言；切换「每日一句 / 每次随机」；点击「自定义语录」添加个人语录，或导出自定义语录 JSON。首页鼠标悬停到一言文字上会浮现出处标签与复制、换一句按钮。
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
│  │  ├─ app.js                  # 主逻辑：时钟/日期/一言/搜索/壁纸/设置
│  │  ├─ db.js                   # IndexedDB 壁纸库与缩略图生成
│  │  ├─ engines.js              # 8 个本地搜索引擎与 URL 模板
│  │  ├─ lunar.js                # 1900–2100 农历/节气/干支计算
│  │  └─ lunar-data.js           # 农历年表与节气数据表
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
├─ LICENSE                       # MIT License (2026)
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

- `audit-offline.mjs`：扫描 `extension/` 下 14 个文本文件，检查所有 `http(s)://` 字符串、网络 API 使用与 Manifest 权限；仅允许 8 个搜索引擎跳转模板、用户输入 URL 归一化与 SVG 命名空间标识；结果写入 `tests/offline-audit.json`（已被忽略）。
- `verify-quotes.mjs`：校验 `extension/data/quotes.json` 的条目数量（≥300）、唯一性、字段格式、出处格式与关键配对黑名单；结果写入 `tests/quotes-audit.json`（已被忽略）。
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

脚本会以项目根目录为基准解析路径，在 `.agent_tmp/` 下创建临时浏览器配置并加载 `extension/`，通过 `edge://newtab/` 验证新标签页覆盖、农历日期、时钟、默认纯 CSS 渐变背景、字体/布局 Ground Truth、一言、本地图片壁纸导入/切换/删除、搜索引擎、遮罩与搜索框外观微调、离线零外联等 22 项检查，并更新 `preview/preview-home.png` 与 `preview/preview-settings.png`。报告写入 `tests/browser-test-report.json`（已被忽略，且只记录相对路径）。如果浏览器不在默认安装路径，可设置环境变量 `BROWSER_PATH` 指向可执行文件。

## 开源协议与致谢

- 项目代码以 [MIT License](LICENSE)（Copyright © 2026 AiHome Offline contributors）开源。
- 本项目是面向浏览器新标签页的**纯本地离线重构**，不包含原 AiHome 服务的任何联网功能、接口或账号体系；`AiHome` 名称及相关原素材的权利归原权利人所有。
- 默认背景由纯 CSS 渐变绘制；扩展图标与搜索引擎图标用于本地离线演示，如需公开再分发或商用，请自行确认相关图标素材的授权与商标合规。
- 感谢原版 AiHome 极简模式提供的设计参考，以及开源社区中农历数据与表情/图标资源的贡献者。
