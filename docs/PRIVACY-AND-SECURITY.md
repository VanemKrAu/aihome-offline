# 隐私与安全说明

## 1. 扩展权限与隔离边界

`extension/manifest.json` 采用 Manifest V3，权限声明保持最小化：

```json
{
  "manifest_version": 3,
  "name": "AiHome 离线极简版",
  "version": "2.0.0",
  "chrome_url_overrides": {
    "newtab": "newtab.html"
  },
  "permissions": [],
  "content_security_policy": {
    "extension_pages": "script-src 'self'; object-src 'self';"
  }
}
```

- `permissions: []`：不申请任何浏览器权限。
- 无 `host_permissions`、无 `optional_permissions`、无 `background` / Service Worker、无 `content_scripts`、无 `update_url`、无 `externally_connectable`。
- CSP 仅允许加载扩展自身的脚本与对象：`script-src 'self'; object-src 'self';`，不允许内联脚本、`eval` 或远程脚本。
- 页面不加载远程字体、CDN 资源、统计脚本、远程图片或 iframe；所有 CSS、JS、图标与字体回退（系统字体）均来自 `extension/` 本地文件；默认背景为纯 CSS 深海渐变，仅当扩展包本地 `assets/` 目录中由用户自行放置了被忽略的 `default-wallpaper.mp4` 时才加载该本地视频，不请求任何网络资源。
- 不使用 `chrome.storage`、`chrome.cookies`、`chrome.identity`、`chrome.tabs` 等任何浏览器 API。

## 2. 数据存储位置

所有数据都保存在当前浏览器为扩展分配的本地存储中，不离开本机：

| 数据 | 存储位置 | 说明 |
| --- | --- | --- |
| 设置项（时钟、一言模式、搜索框外观、遮罩/模糊、当前壁纸 id 等） | `localStorage` 键 `aihome_offline_settings_v1` | 仅当前浏览器配置目录可见 |
| 自定义语录 | `localStorage` 键 `aihome_offline_custom_quotes_v1` | `{ hitokoto, from, creator }[]` |
| 本地搜索历史（最多 12 条） | `localStorage` 键 `aihome_offline_search_history_v1` | 可按设置关闭或手动清空 |
| 首帧渲染缓存 | `localStorage` 键 `aihome_offline_default_assets_v1`、`aihome_offline_quote_cache_v1`、`aihome_offline_next_quote_v1`、`aihome_offline_custom_preview_v1`、`aihome_offline_engine_ui_v1` | 仅缓存本地默认媒体是否存在、每日/随机预抽语录、当前自定义壁纸轻量缩略图与引擎图标 UI 信息，无网络请求 |
| 导入的本地壁纸文件与缩略图 | IndexedDB `AiHomeOfflineDB` → `wallpapers` | 以 Blob 形式保存于本地浏览器 |

- 无账号体系、无登录、无云同步、无遥测、无远程配置。
- 设置导出、语录导出通过本地 Blob 下载 JSON 文件；导入时通过本地文件选择器读取用户主动选择的 JSON，不会上传。
- 复制每日一言仅在用户点击「复制」按钮时调用 `navigator.clipboard.writeText()`（失败时回退到本地 textarea + `document.execCommand('copy')`）；扩展不会读取剪贴板。
- 移除扩展或在浏览器扩展管理页清除该扩展的站点数据，即可删除所有本地保存的设置、历史、自定义语录与 IndexedDB 壁纸（建议先导出备份）。

## 3. 网络请求边界

扩展**不会在后台或输入过程中发出网络请求**。代码中的网络相关边界如下：

1. **本地资源读取**：`js/app.js` 中唯一的 `fetch()` 为 `fetch('./data/quotes.json')`，读取扩展包内的本地语录文件；首帧同步使用的 `js/quotes-sync.js` 为内嵌同内容数据的本地经典脚本，不产生网络请求。
2. **搜索引擎跳转模板**：`js/engines-sync.js` 定义 8 个 `searchUrl`（必应、百度、Google、DuckDuckGo、知乎、小红书、GitHub、Bilibili）；`js/engines.js` 为其薄 ESM wrapper。它们只保存为字符串模板，仅当用户在搜索框主动按下回车或点击搜索按钮时，才拼接关键词并通过当前标签页跳转或 `window.open(..., '_blank', 'noopener,noreferrer')` 打开。
3. **用户输入直连网址**：`js/app.js` 中 `toNavigableUrl()` 对识别出的 `http(s)://`、`localhost`、IPv4 或域名补全 `http://` / `https://` 后打开；该地址完全来自用户本次输入，仅在主动提交时触发。
4. **SVG 命名空间**：本地图标 SVG 中的 `http://www.w3.org/2000/svg`、`http://www.w3.org/1999/xlink` 是 XML 命名空间标识符，不会触发网络请求。
5. **仓库链接**：设置抽屉底部的 `<a>` 链接 `https://github.com/VanemKrAu/aihome-offline` 仅在用户主动点击时于新标签页打开（`target="_blank" rel="noopener noreferrer"`），页面加载时不会发起任何请求。
6. **无其他网络接口**：不包含 `XMLHttpRequest`、`WebSocket`、`EventSource`、`sendBeacon`、`importScripts()`，不加载远程图片/字体/脚本。

用户主动提交搜索或输入网址后，浏览器将跳转到第三方站点；第三方站点的数据处理遵循其自身隐私政策，与本扩展无关。

## 4. 离线与安全自查

### 4.1 静态审计

```bash
node tests/audit-offline.mjs
```

脚本会递归扫描 `extension/` 下 `.html/.css/.js/.json/.svg/.txt/.md` 文本文件（当前为 19 个，含同步首帧脚本 `boot.js`、`prepaint.js`、同步引擎脚本 `engines-sync.js`、同步语录脚本 `quotes-sync.js` 与同步农历脚本 `lunar-data.js`、`lunar-sync.js`），检查：

- 所有 `http(s)://` 命中是否属于白名单（8 个搜索模板、用户输入 URL 归一化、设置页 GitHub 仓库跳转链接、SVG/XML 命名空间）；其他一律判定为 violation。
- 所有 JS 文件中的网络 API：`fetch(`、`XMLHttpRequest`、`WebSocket`、`sendBeacon`、`EventSource`、`importScripts(`。
- Manifest 的 `manifest_version`、`permissions`、`host_permissions`、`background`、`update_url`、newtab 覆盖与 CSP。

当前结果：扫描 19 个文本文件，18 处 URL 命中全部为白名单，0 违规，网络 API 仅 `fetch('./data/quotes.json')`，Manifest 检查符合零权限/零后台/CSP 约束，状态 `PASS`。结果同时写入 `tests/offline-audit.json`（已被 `.gitignore` 忽略）。

### 4.2 真实浏览器离线测试

```bash
python tests/test_extension.py
```

端到端测试会在无头浏览器中加载扩展并操作页面，监听所有请求与错误，断言：

- 0 条 `console.error`、0 条 `pageerror`；
- 0 个 `http(s)://` 外部请求、0 个失败请求（包括输入关键词、切换引擎、导入壁纸、调整设置等操作过程）；
- 新标签页覆盖、日期/农历、首帧防闪烁抓帧（时钟全程不出现 `00 : 00 : 00`；日期行与每日/随机语录首帧即完整且后续零改写；`.clock-wrap`/`#quote-section` 从首帧到稳定零像素位移；本地视频模式首帧即显示 `#bg-cover` 封面、`#bg-video` 首帧不挂载 `src` 且 `opacity:0`；空闲后才挂载，连续 3 帧 `requestVideoFrameCallback` 推进后以 0.35s 淡入到 `opacity:1`，封面全程托底且持续播放；随机模式预抽下一句不被覆盖；自定义壁纸预览缓存首帧托底；`.svg` 搜索引擎首帧直接加载 `.svg` 且无 `.png` 404；多设置组合与自定义语录刷新首帧 100% 还原；一言悬停胶囊在文字正下方居中且经过间隙仍可交互；`is-booting` 首帧过渡为 0、加载后恢复；`prefers-reduced-motion` 动效减弱）、默认背景双模式（本地存在默认 MP4 时自动播放全屏静音循环视频并显示封面卡片；临时无媒体扩展副本回退纯 CSS 渐变且 0 错误/0 请求）、自定义壁纸导入切换/IndexedDB 读写删除与回退默认背景、设置 JSON 导出/重置相关功能正常。

报告写入 `tests/browser-test-report.json`（已被忽略，仅保留相对路径与脱敏结果）。

### 4.3 发布前密钥扫描

仓库本地准备阶段使用 `gitleaks` 对 Git 历史与已追踪文件进行扫描，确认无密钥、令牌、Cookie 或个人路径泄露。若你在此基础上继续开发，建议提交前运行：

```bash
gitleaks git --verbose
```

并保持 `raw-backup/`、`extracted-assets/`、`analysis/`、`scripts/`、`tests/lunar-oracle.json` 等私有/中间目录始终被 `.gitignore` 排除。
