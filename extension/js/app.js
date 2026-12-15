import { getDateInfo, formatDateLine } from './lunar.js';
import { ENGINES, DEFAULT_ENGINE_KEY, getEngine } from './engines.js';
import {
  getAllWallpapers,
  getWallpaper,
  addWallpaperFromFile,
  deleteWallpaper,
} from './db.js';

const SETTINGS_KEY = 'aihome_offline_settings_v1';
const CUSTOM_QUOTES_KEY = 'aihome_offline_custom_quotes_v1';
const HISTORY_KEY = 'aihome_offline_search_history_v1';
const MAX_HISTORY = 12;
const DEFAULT_VIDEO_SRC = 'assets/default-wallpaper.mp4';
const DEFAULT_COVER_SRC = 'assets/default-wallpaper-cover.png';
const DEFAULT_ASSET_CACHE_KEY = 'aihome_offline_default_assets_v1';
const QUOTE_CACHE_KEY = 'aihome_offline_quote_cache_v1';
const NEXT_QUOTE_KEY = 'aihome_offline_next_quote_v1';
const CUSTOM_PREVIEW_CACHE_KEY = 'aihome_offline_custom_preview_v1';
const ENGINE_UI_CACHE_KEY = 'aihome_offline_engine_ui_v1';

const DEFAULT_SETTINGS = Object.freeze({
  showSeconds: true,
  use24Hour: true,
  showLunar: true,
  showQuote: true,
  quoteMode: 'daily', // daily | random
  showSearch: true,
  searchWidth: 38, // 18 - 70 (vw)
  searchHeight: 64, // 48 - 90 (px，外层容器高度，含上下各 6px 内边距)
  searchRadius: 30, // 0 - 45 (px)
  searchOpacity: 80, // 20 - 100 (%)
  searchTop: 36, // 10 - 80 (vh)
  engine: DEFAULT_ENGINE_KEY,
  searchOpenMode: 'self', // self | new
  showSearchHistory: true,
  mask: 0, // 0 - 80 (%)
  blur: 0, // 0 - 20 (px)
  wallpaperId: 'default',
});

const FALLBACK_QUOTES = [
  { hitokoto: '长风破浪会有时，直挂云帆济沧海。', from: '《行路难·其一》', creator: '李白' },
  { hitokoto: '生活明朗，万物可爱；人间值得，未来可期。', from: '', creator: '' },
  { hitokoto: '愿你历尽千帆，归来仍是少年。', from: '', creator: '' },
];

const $ = (id) => document.getElementById(id);

function clamp(value, min, max) {
  const n = Number(value);
  if (!Number.isFinite(n)) return min;
  return Math.min(max, Math.max(min, n));
}

function normalizeQuote(item) {
  if (!item || typeof item.hitokoto !== 'string') return null;
  const hitokoto = item.hitokoto.trim();
  if (!hitokoto) return null;
  return {
    hitokoto,
    from: typeof item.from === 'string' ? item.from.trim() : '',
    creator: typeof item.creator === 'string' ? item.creator.trim() : '',
  };
}

function normalizeQuotes(list) {
  if (!Array.isArray(list)) return [];
  const seen = new Set();
  const out = [];
  for (const item of list) {
    const quote = normalizeQuote(item);
    if (!quote || seen.has(quote.hitokoto)) continue;
    seen.add(quote.hitokoto);
    out.push(quote);
  }
  return out;
}

function sanitizeSettings(raw) {
  const source = raw && typeof raw === 'object' ? raw : {};
  const engineKey = ENGINES.some((engine) => engine.key === source.engine) ? source.engine : DEFAULT_ENGINE_KEY;
  return {
    showSeconds: typeof source.showSeconds === 'boolean' ? source.showSeconds : DEFAULT_SETTINGS.showSeconds,
    use24Hour: typeof source.use24Hour === 'boolean' ? source.use24Hour : DEFAULT_SETTINGS.use24Hour,
    showLunar: typeof source.showLunar === 'boolean' ? source.showLunar : DEFAULT_SETTINGS.showLunar,
    showQuote: typeof source.showQuote === 'boolean' ? source.showQuote : DEFAULT_SETTINGS.showQuote,
    quoteMode: source.quoteMode === 'random' ? 'random' : 'daily',
    showSearch: typeof source.showSearch === 'boolean' ? source.showSearch : DEFAULT_SETTINGS.showSearch,
    searchWidth: clamp(source.searchWidth ?? DEFAULT_SETTINGS.searchWidth, 18, 70),
    searchHeight: clamp(source.searchHeight ?? DEFAULT_SETTINGS.searchHeight, 48, 90),
    searchRadius: clamp(source.searchRadius ?? DEFAULT_SETTINGS.searchRadius, 0, 45),
    searchOpacity: clamp(source.searchOpacity ?? DEFAULT_SETTINGS.searchOpacity, 20, 100),
    searchTop: clamp(source.searchTop ?? DEFAULT_SETTINGS.searchTop, 10, 80),
    engine: engineKey,
    searchOpenMode: source.searchOpenMode === 'new' ? 'new' : 'self',
    showSearchHistory: typeof source.showSearchHistory === 'boolean' ? source.showSearchHistory : DEFAULT_SETTINGS.showSearchHistory,
    mask: clamp(source.mask ?? DEFAULT_SETTINGS.mask, 0, 80),
    blur: clamp(source.blur ?? DEFAULT_SETTINGS.blur, 0, 20),
    wallpaperId: typeof source.wallpaperId === 'string' && source.wallpaperId ? source.wallpaperId : 'default',
  };
}

function loadSettings() {
  try {
    const raw = localStorage.getItem(SETTINGS_KEY);
    return raw ? sanitizeSettings(JSON.parse(raw)) : { ...DEFAULT_SETTINGS };
  } catch (error) {
    console.warn('读取本地设置失败，使用默认值：', error);
    return { ...DEFAULT_SETTINGS };
  }
}

function readCachedDefaultAssets() {
  try {
    const raw = localStorage.getItem(DEFAULT_ASSET_CACHE_KEY);
    const cached = raw ? JSON.parse(raw) : null;
    if (cached && typeof cached === 'object' && typeof cached.hasVideo === 'boolean') {
      return { video: cached.hasVideo, cover: Boolean(cached.hasCover) };
    }
  } catch (error) {
    // 缓存无效时视为未知，等待重新探测
  }
  return null;
}

function writeCachedDefaultAssets(assets) {
  try {
    localStorage.setItem(DEFAULT_ASSET_CACHE_KEY, JSON.stringify({
      hasVideo: Boolean(assets.video),
      hasCover: Boolean(assets.cover),
      activeWallpaperId: settings.wallpaperId,
    }));
  } catch (error) {
    // 忽略本地存储异常
  }
}

function syncActiveWallpaperCache() {
  try {
    const raw = localStorage.getItem(DEFAULT_ASSET_CACHE_KEY);
    if (!raw) return;
    const cached = JSON.parse(raw);
    if (cached && typeof cached === 'object') {
      cached.activeWallpaperId = settings.wallpaperId;
      localStorage.setItem(DEFAULT_ASSET_CACHE_KEY, JSON.stringify(cached));
    }
  } catch (error) {
    // 忽略本地存储异常
  }
}

function readQuoteCache() {
  try {
    const raw = localStorage.getItem(QUOTE_CACHE_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch (error) {
    return null;
  }
}

function persistDailyQuote(quote, date = new Date()) {
  try {
    localStorage.setItem(QUOTE_CACHE_KEY, JSON.stringify({
      mode: 'daily',
      date: dateKeyOf(date),
      hitokoto: quote.hitokoto,
      from: quote.from || '',
      creator: quote.creator || '',
    }));
  } catch (error) {
    // 忽略本地存储异常
  }
}

function readNextQuoteCache() {
  try {
    const raw = localStorage.getItem(NEXT_QUOTE_KEY);
    return raw ? JSON.parse(raw) : null;
  } catch (error) {
    return null;
  }
}

function saveNextRandomQuote() {
  const list = allQuotes();
  if (!list.length) return;
  let index = Math.floor(Math.random() * list.length);
  if (list.length > 1 && currentQuote) {
    let guard = 0;
    while (list[index].hitokoto === currentQuote.hitokoto && guard < 8) {
      index = (index + 1) % list.length;
      guard++;
    }
  }
  const next = list[index];
  try {
    localStorage.setItem(NEXT_QUOTE_KEY, JSON.stringify({
      hitokoto: next.hitokoto,
      from: next.from || '',
      creator: next.creator || '',
    }));
  } catch (error) {
    // 忽略本地存储异常
  }
}

function getInitialQuote() {
  const now = new Date();
  if (settings.quoteMode === 'random') {
    const next = normalizeQuote(readNextQuoteCache());
    if (next) return next;
  } else {
    const cached = readQuoteCache();
    if (cached && cached.mode === 'daily' && cached.date === dateKeyOf(now)) {
      const quote = normalizeQuote(cached);
      if (quote) return quote;
    }
  }
  return FALLBACK_QUOTES[0];
}

function readCustomPreviewCache() {
  try {
    const raw = localStorage.getItem(CUSTOM_PREVIEW_CACHE_KEY);
    const cached = raw ? JSON.parse(raw) : null;
    if (cached && typeof cached === 'object' && typeof cached.id === 'string' && typeof cached.dataUrl === 'string' && cached.dataUrl.startsWith('data:image/')) {
      return cached;
    }
  } catch (error) {
    // 忽略本地存储异常
  }
  return null;
}

function clearCustomPreviewCache(id) {
  try {
    const raw = localStorage.getItem(CUSTOM_PREVIEW_CACHE_KEY);
    if (!raw) return;
    const cached = JSON.parse(raw);
    if (!id || (cached && cached.id === id)) {
      localStorage.removeItem(CUSTOM_PREVIEW_CACHE_KEY);
    }
  } catch (error) {
    // 忽略本地存储异常
  }
}

function blobToDataUrl(blob) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(typeof reader.result === 'string' ? reader.result : '');
    reader.onerror = () => reject(reader.error || new Error('读取缩略图失败'));
    reader.readAsDataURL(blob);
  });
}

async function saveCustomPreviewCache(record) {
  try {
    if (!record || !record.id || !record.thumbBlob) return;
    const dataUrl = await blobToDataUrl(record.thumbBlob);
    if (!dataUrl.startsWith('data:image/') || dataUrl.length > 360000) return;
    localStorage.setItem(CUSTOM_PREVIEW_CACHE_KEY, JSON.stringify({
      id: record.id,
      kind: record.kind,
      dataUrl,
    }));
  } catch (error) {
    // 忽略缩略图缓存失败
  }
}

function setBackgroundCover(src) {
  const cover = $('bg-cover');
  if (!cover) return;
  if (src) {
    if (cover.getAttribute('src') !== src) cover.src = src;
    cover.classList.remove('is-hidden');
  } else {
    cover.classList.add('is-hidden');
    cover.removeAttribute('src');
  }
}

function revealVideoWhenReady(video, expectedSrc) {
  if (window.AiHomePrepaint && typeof window.AiHomePrepaint.revealVideoWhenReady === 'function') {
    window.AiHomePrepaint.revealVideoWhenReady(video, expectedSrc);
    return;
  }
  const reveal = () => {
    if (video.getAttribute('src') === expectedSrc && video.readyState >= 2 && video.videoWidth > 0 && !video.paused) {
      video.classList.remove('is-hidden');
      video.removeEventListener('playing', reveal);
      video.removeEventListener('canplay', reveal);
      video.removeEventListener('loadeddata', reveal);
    }
  };
  video.addEventListener('playing', reveal);
  video.addEventListener('canplay', reveal);
  video.addEventListener('loadeddata', reveal);
  reveal();
}

async function revealImageWhenDecoded(img, expectedSrc) {
  if (typeof img.decode === 'function') {
    try {
      await img.decode();
    } catch (error) {
      // 解码失败时走 load 兜底，不输出控制台错误
    }
  }
  if (img.getAttribute('src') !== expectedSrc) return;
  if (img.naturalWidth > 0) {
    img.classList.remove('is-hidden');
    return;
  }
  await new Promise((resolve) => {
    const finish = () => {
      if (img.getAttribute('src') === expectedSrc && img.naturalWidth > 0) {
        img.classList.remove('is-hidden');
      }
      resolve();
    };
    img.addEventListener('load', finish, { once: true });
    img.addEventListener('error', () => resolve(), { once: true });
    if (img.complete) finish();
  });
}

function saveSettings() {
  try {
    localStorage.setItem(SETTINGS_KEY, JSON.stringify(settings));
  } catch (error) {
    console.warn('保存本地设置失败：', error);
  }
  syncActiveWallpaperCache();
}

function loadCustomQuotes() {
  try {
    const raw = localStorage.getItem(CUSTOM_QUOTES_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    return normalizeQuotes(parsed);
  } catch (error) {
    console.warn('读取自定义语录失败：', error);
    return [];
  }
}

function saveCustomQuotes() {
  try {
    localStorage.setItem(CUSTOM_QUOTES_KEY, JSON.stringify(customQuotes));
  } catch (error) {
    console.warn('保存自定义语录失败：', error);
  }
}

function loadHistory() {
  try {
    const raw = localStorage.getItem(HISTORY_KEY);
    const parsed = raw ? JSON.parse(raw) : [];
    if (!Array.isArray(parsed)) return [];
    const seen = new Set();
    const out = [];
    for (const item of parsed) {
      const query = typeof item === 'string' ? item : item && typeof item.query === 'string' ? item.query : '';
      const trimmed = query.trim();
      if (!trimmed || seen.has(trimmed)) continue;
      seen.add(trimmed);
      out.push({ query: trimmed, time: item && typeof item.time === 'number' ? item.time : Date.now() });
      if (out.length >= MAX_HISTORY) break;
    }
    return out;
  } catch (error) {
    console.warn('读取搜索历史失败：', error);
    return [];
  }
}

function saveHistoryStore() {
  try {
    localStorage.setItem(HISTORY_KEY, JSON.stringify(searchHistory));
  } catch (error) {
    console.warn('保存搜索历史失败：', error);
  }
}

let settings = loadSettings();
let customQuotes = loadCustomQuotes();
let searchHistory = loadHistory();
let builtinQuotes = [];
let currentQuote = null;
let lastDateKey = '';
let clockTimer = null;
let toastTimer = null;
let wallpaperObjectUrl = null;
let customPreviewObjectUrl = null;
let thumbObjectUrls = [];
let wallpaperRecords = [];
let defaultAssets = { video: false, cover: false };

function toast(message, duration = 2200) {
  const el = $('toast');
  if (!el) return;
  el.textContent = message;
  el.classList.add('show');
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove('show'), duration);
}

/* ---------------- 背景与外观 ---------------- */
function applyAppearanceVars() {
  const root = document.documentElement;
  root.style.setProperty('--bg-mask-alpha', String(settings.mask / 100));
  root.style.setProperty('--bg-blur', `${settings.blur}px`);
  root.style.setProperty('--bg-scale', String(1 + settings.blur * 0.009));
  root.style.setProperty('--search-width', `${settings.searchWidth}vw`);
  root.style.setProperty('--search-height', `${settings.searchHeight}px`);
  root.style.setProperty('--search-radius', `${settings.searchRadius}px`);
  root.style.setProperty('--search-opacity', String(settings.searchOpacity / 100));
  root.style.setProperty('--search-top', `${settings.searchTop}vh`);
}

function detectDefaultAssets() {
  return new Promise((resolve) => {
    const result = { video: false, cover: false };
    const runtime = typeof chrome !== 'undefined' && chrome.runtime ? chrome.runtime : null;
    if (!runtime || typeof runtime.getPackageDirectoryEntry !== 'function') {
      resolve(result);
      return;
    }
    const finish = () => resolve(result);
    try {
      runtime.getPackageDirectoryEntry((root) => {
        if (runtime.lastError || !root || typeof root.getFile !== 'function') {
          resolve(result);
          return;
        }
        const hasFile = (path) => new Promise((res) => {
          try {
            root.getFile(path, { create: false }, (entry) => res(Boolean(entry && entry.isFile)), () => res(false));
          } catch (error) {
            res(false);
          }
        });
        Promise.all([hasFile(DEFAULT_VIDEO_SRC), hasFile(DEFAULT_COVER_SRC)])
          .then(([video, cover]) => {
            result.video = video;
            result.cover = cover;
            resolve(result);
          })
          .catch(finish);
      });
    } catch (error) {
      resolve(result);
    }
  });
}

async function applyWallpaper() {
  applyAppearanceVars();
  const stage = $('bg-stage');
  const video = $('bg-video');
  const img = $('bg-image');

  if (wallpaperObjectUrl) {
    URL.revokeObjectURL(wallpaperObjectUrl);
    wallpaperObjectUrl = null;
  }
  if (customPreviewObjectUrl) {
    URL.revokeObjectURL(customPreviewObjectUrl);
    customPreviewObjectUrl = null;
  }

  const showDefault = async () => {
    img.classList.add('is-hidden');
    img.removeAttribute('src');
    if (!defaultAssets.video) {
      stage.classList.add('bg-stage--gradient');
      setBackgroundCover('');
      video.pause();
      video.classList.add('is-hidden');
      video.removeAttribute('poster');
      if (video.hasAttribute('src')) {
        video.removeAttribute('src');
        video.load();
      }
      return;
    }
    stage.classList.remove('bg-stage--gradient');
    setBackgroundCover(defaultAssets.cover ? DEFAULT_COVER_SRC : '');
    video.removeAttribute('poster');
    video.muted = true;
    video.loop = true;
    video.playsInline = true;
    video.classList.add('is-hidden');
    if (video.getAttribute('src') !== DEFAULT_VIDEO_SRC) {
      video.src = DEFAULT_VIDEO_SRC;
    }
    revealVideoWhenReady(video, DEFAULT_VIDEO_SRC);
    try {
      await video.play();
    } catch (error) {
      // 浏览器自动播放策略限制时保持静默，不输出控制台错误
    }
  };

  if (!settings.wallpaperId || settings.wallpaperId === 'default') {
    await showDefault();
    return;
  }

  let record = null;
  try {
    record = await getWallpaper(settings.wallpaperId);
  } catch (error) {
    console.error('读取本地壁纸失败：', error);
  }
  if (!record || !record.blob) {
    settings.wallpaperId = 'default';
    saveSettings();
    await showDefault();
    return;
  }

  stage.classList.remove('bg-stage--gradient');
  const cachedPreview = readCustomPreviewCache();
  if (cachedPreview && cachedPreview.id === record.id) {
    setBackgroundCover(cachedPreview.dataUrl);
  } else if (record.thumbBlob) {
    customPreviewObjectUrl = URL.createObjectURL(record.thumbBlob);
    setBackgroundCover(customPreviewObjectUrl);
  } else {
    setBackgroundCover('');
  }
  saveCustomPreviewCache(record).catch(() => {});

  wallpaperObjectUrl = URL.createObjectURL(record.blob);
  if (record.kind === 'video') {
    img.classList.add('is-hidden');
    img.removeAttribute('src');
    video.removeAttribute('poster');
    video.classList.add('is-hidden');
    video.pause();
    video.src = wallpaperObjectUrl;
    video.muted = true;
    video.loop = true;
    video.playsInline = true;
    revealVideoWhenReady(video, wallpaperObjectUrl);
    video.play().catch(() => {});
  } else {
    video.pause();
    video.classList.add('is-hidden');
    video.removeAttribute('poster');
    if (video.hasAttribute('src')) {
      video.removeAttribute('src');
      video.load();
    }
    img.classList.add('is-hidden');
    img.src = wallpaperObjectUrl;
    img.alt = record.name || '本地壁纸';
    await revealImageWhenDecoded(img, wallpaperObjectUrl);
  }
}

/* ---------------- 时钟与日期 ---------------- */
function renderClock(now = new Date()) {
  let hour = now.getHours();
  const minute = now.getMinutes();
  const second = now.getSeconds();
  let ampmText = '';
  if (!settings.use24Hour) {
    ampmText = hour >= 12 ? '下午' : '上午';
    hour = hour % 12 || 12;
  }
  const parts = [
    String(hour).padStart(2, '0'),
    String(minute).padStart(2, '0'),
  ];
  if (settings.showSeconds) parts.push(String(second).padStart(2, '0'));
  const clockText = parts.join(' : ');
  const clockEl = $('clock-time');
  if (clockEl.textContent !== clockText) clockEl.textContent = clockText;
  const ampmEl = $('clock-ampm');
  if (ampmEl.textContent !== ampmText) ampmEl.textContent = ampmText;
}

function renderDate(now = new Date()) {
  const info = getDateInfo(now.getFullYear(), now.getMonth() + 1, now.getDate());
  const text = formatDateLine(info, settings.showLunar);
  const dateEl = $('date-line');
  if (dateEl.textContent !== text) dateEl.textContent = text;
}

function startClock() {
  lastDateKey = dateKeyOf(new Date());
  const tick = () => {
    const now = new Date();
    renderClock(now);
    const dateKey = dateKeyOf(now);
    if (dateKey !== lastDateKey) {
      lastDateKey = dateKey;
      renderDate(now);
      if (settings.quoteMode === 'daily') setDailyQuote(now);
    }
    const delay = Math.max(200, 1000 - now.getMilliseconds() + 8);
    clockTimer = setTimeout(tick, delay);
  };
  if (clockTimer) clearTimeout(clockTimer);
  tick();
}

/* ---------------- 每日一言 ---------------- */
async function loadQuotes() {
  try {
    const response = await fetch('./data/quotes.json');
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();
    builtinQuotes = normalizeQuotes(data);
  } catch (error) {
    console.warn('本地语录库加载失败，使用兜底语录：', error);
    builtinQuotes = [];
  }
  if (!builtinQuotes.length) builtinQuotes = normalizeQuotes(FALLBACK_QUOTES);
}

function allQuotes() {
  return [...builtinQuotes, ...normalizeQuotes(customQuotes)];
}

function hashString(text) {
  let hash = 2166136261;
  for (let i = 0; i < text.length; i++) {
    hash ^= text.charCodeAt(i);
    hash = Math.imul(hash, 16777619);
  }
  return hash >>> 0;
}

function dateKeyOf(date) {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
}

function renderQuote(quote) {
  const safeQuote = quote || FALLBACK_QUOTES[0];
  currentQuote = safeQuote;
  const textEl = $('quote-text');
  if (textEl.textContent !== safeQuote.hitokoto) textEl.textContent = safeQuote.hitokoto;
  const parts = [];
  if (safeQuote.from) parts.push(safeQuote.from);
  if (safeQuote.creator) parts.push(safeQuote.creator);
  const fromText = parts.join(' · ');
  const fromEl = $('quote-from');
  if (fromEl.textContent !== fromText) fromEl.textContent = fromText;
}

function setDailyQuote(date = new Date(), preserveIfSame = false) {
  const list = allQuotes();
  let target = FALLBACK_QUOTES[0];
  if (list.length) {
    const index = hashString(dateKeyOf(date)) % list.length;
    target = list[index];
  }
  if (preserveIfSame && currentQuote &&
      currentQuote.hitokoto === target.hitokoto &&
      (currentQuote.from || '') === (target.from || '') &&
      (currentQuote.creator || '') === (target.creator || '')) {
    currentQuote = target;
    persistDailyQuote(target, date);
    return;
  }
  renderQuote(target);
  persistDailyQuote(target, date);
}

function setRandomQuote(avoidCurrent = false) {
  const list = allQuotes();
  if (!list.length) {
    renderQuote(FALLBACK_QUOTES[0]);
    saveNextRandomQuote();
    return;
  }
  if (list.length === 1) {
    renderQuote(list[0]);
    saveNextRandomQuote();
    return;
  }
  let index = Math.floor(Math.random() * list.length);
  if (avoidCurrent && currentQuote) {
    let guard = 0;
    while (list[index].hitokoto === currentQuote.hitokoto && guard < 8) {
      index = (index + 1) % list.length;
      guard++;
    }
  }
  renderQuote(list[index]);
  saveNextRandomQuote();
}

function refreshQuote() {
  const list = allQuotes();
  if (!list.length) {
    renderQuote(FALLBACK_QUOTES[0]);
    if (settings.quoteMode === 'daily') persistDailyQuote(FALLBACK_QUOTES[0]);
    else saveNextRandomQuote();
    return;
  }
  if (settings.quoteMode === 'daily' && currentQuote) {
    const idx = list.findIndex((q) => q.hitokoto === currentQuote.hitokoto);
    const next = list[(idx + 1 + list.length) % list.length];
    renderQuote(next);
    persistDailyQuote(next);
  } else {
    setRandomQuote(true);
  }
}

async function copyCurrentQuote() {
  if (!currentQuote) return;
  const text = currentQuote.hitokoto;
  try {
    await navigator.clipboard.writeText(text);
    toast('已复制到剪贴板');
    return;
  } catch (error) {
    // 某些环境可能禁止剪贴板 API，回退到本地复制方案
  }
  try {
    const textarea = document.createElement('textarea');
    textarea.value = text;
    textarea.style.position = 'fixed';
    textarea.style.opacity = '0';
    document.body.appendChild(textarea);
    textarea.select();
    const ok = document.execCommand('copy');
    textarea.remove();
    toast(ok ? '已复制到剪贴板' : '复制失败，请手动复制');
  } catch (error) {
    toast('复制失败，请手动复制');
  }
}

/* ---------------- 搜索 ---------------- */
function updateEngineUI() {
  const engine = getEngine(settings.engine);
  const icon = $('engine-icon');
  icon.src = engine.icon;
  icon.alt = engine.label;
  $('engine-btn').title = `当前搜索引擎：${engine.label}`;
  $('search-input').placeholder = `使用 ${engine.shortLabel} 搜索，或输入网址`;
  try {
    localStorage.setItem(ENGINE_UI_CACHE_KEY, JSON.stringify({
      key: engine.key,
      label: engine.label,
      shortLabel: engine.shortLabel,
      icon: engine.icon,
    }));
  } catch (error) {
    // 忽略本地存储异常
  }
  const select = $('engine-select');
  if (select) select.value = engine.key;
  const popover = $('engine-popover');
  if (popover && !popover.classList.contains('hidden')) renderEnginePopover();
}

function renderEnginePopover() {
  const popover = $('engine-popover');
  popover.innerHTML = '';
  for (const engine of ENGINES) {
    const button = document.createElement('button');
    button.type = 'button';
    button.className = 'engine-option' + (engine.key === settings.engine ? ' active' : '');
    button.setAttribute('role', 'option');
    button.setAttribute('aria-selected', engine.key === settings.engine ? 'true' : 'false');
    button.dataset.engine = engine.key;

    const img = document.createElement('img');
    img.src = engine.icon;
    img.alt = '';
    const label = document.createElement('span');
    label.className = 'engine-option-label';
    label.textContent = engine.label;
    button.appendChild(img);
    button.appendChild(label);

    if (engine.key === settings.engine) {
      const check = document.createElement('span');
      check.className = 'engine-check';
      check.innerHTML = '<svg viewBox="0 0 16 16" width="15" height="15" aria-hidden="true"><path d="m3.2 8.3 3.1 3.1 6.5-6.7" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/></svg>';
      button.appendChild(check);
    }
    button.addEventListener('click', (event) => {
      event.stopPropagation();
      selectEngine(engine.key);
    });
    popover.appendChild(button);
  }
}

function selectEngine(key) {
  if (!ENGINES.some((engine) => engine.key === key)) return;
  settings.engine = key;
  saveSettings();
  updateEngineUI();
  hidePopovers();
  toast(`已切换为 ${getEngine(key).label}`);
}

function hidePopovers() {
  $('engine-popover').classList.add('hidden');
  $('engine-btn').setAttribute('aria-expanded', 'false');
  $('history-popover').classList.add('hidden');
}

function toggleEnginePopover() {
  const popover = $('engine-popover');
  const willOpen = popover.classList.contains('hidden');
  hidePopovers();
  if (willOpen) {
    renderEnginePopover();
    popover.classList.remove('hidden');
    $('engine-btn').setAttribute('aria-expanded', 'true');
  }
}

function renderHistoryPopover() {
  const listEl = $('history-list');
  listEl.innerHTML = '';
  if (!searchHistory.length) {
    const empty = document.createElement('div');
    empty.className = 'history-empty';
    empty.textContent = '暂无本地搜索记录';
    listEl.appendChild(empty);
    return;
  }
  searchHistory.forEach((item, index) => {
    const row = document.createElement('div');
    row.className = 'history-item';

    const queryBtn = document.createElement('button');
    queryBtn.type = 'button';
    queryBtn.className = 'history-query';
    queryBtn.textContent = item.query;
    queryBtn.title = item.query;
    queryBtn.addEventListener('mousedown', (event) => event.preventDefault());
    queryBtn.addEventListener('click', () => {
      $('search-input').value = item.query;
      submitSearch(item.query, true);
    });

    const delBtn = document.createElement('button');
    delBtn.type = 'button';
    delBtn.className = 'history-delete';
    delBtn.title = '删除';
    delBtn.setAttribute('aria-label', '删除这条搜索记录');
    delBtn.innerHTML = '<svg viewBox="0 0 16 16" width="12" height="12" aria-hidden="true"><path d="M4 4l8 8M12 4l-8 8" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/></svg>';
    delBtn.addEventListener('mousedown', (event) => event.preventDefault());
    delBtn.addEventListener('click', (event) => {
      event.stopPropagation();
      searchHistory.splice(index, 1);
      saveHistoryStore();
      renderHistoryPopover();
      if (!searchHistory.length) $('history-popover').classList.add('hidden');
    });

    row.appendChild(queryBtn);
    row.appendChild(delBtn);
    listEl.appendChild(row);
  });
}

function showHistoryPopoverIfAllowed() {
  if (!settings.showSearchHistory || !searchHistory.length) {
    $('history-popover').classList.add('hidden');
    return;
  }
  if ($('engine-popover').classList.contains('hidden') === false) return;
  renderHistoryPopover();
  $('history-popover').classList.remove('hidden');
}

function addHistory(query) {
  if (!settings.showSearchHistory) return;
  const value = query.trim();
  if (!value) return;
  searchHistory = [{ query: value, time: Date.now() }, ...searchHistory.filter((item) => item.query !== value)].slice(0, MAX_HISTORY);
  saveHistoryStore();
}

function clearHistory() {
  searchHistory = [];
  saveHistoryStore();
  $('history-popover').classList.add('hidden');
  toast('搜索历史已清空');
}

function isProbablyUrl(value) {
  const v = value.trim();
  if (!v || /\s/.test(v)) return false;
  if (/^[a-zA-Z][a-zA-Z0-9+.-]*:\/\/\S+$/.test(v)) return true;
  if (/^localhost(?::\d+)?(?:[/?#]\S*)?$/i.test(v)) return true;
  if (/^(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?::\d+)?(?:[/?#]\S*)?$/.test(v)) return true;
  if (/^[\w-]+(?:\.[\w-]+)+(?::\d+)?(?:[/?#]\S*)?$/.test(v)) return true;
  return false;
}

function toNavigableUrl(value) {
  const v = value.trim();
  if (/^localhost(?::\d+)?(?:[/?#]\S*)?$/i.test(v)) return `http://${v}`;
  if (/^[a-zA-Z][a-zA-Z0-9+.-]*:\/\//.test(v)) return v;
  return `https://${v}`;
}

function submitSearch(rawValue, recordHistory = true) {
  const value = String(rawValue ?? $('search-input').value).trim();
  if (!value) {
    $('search-input').focus();
    return;
  }
  let targetUrl;
  const direct = isProbablyUrl(value);
  if (direct) {
    targetUrl = toNavigableUrl(value);
  } else {
    const engine = getEngine(settings.engine);
    targetUrl = engine.searchUrl + encodeURIComponent(value);
    if (recordHistory) addHistory(value);
  }
  hidePopovers();
  $('search-input').blur();
  if (settings.searchOpenMode === 'new') {
    window.open(targetUrl, '_blank', 'noopener,noreferrer');
  } else {
    window.location.href = targetUrl;
  }
}

/* ---------------- 壁纸列表管理 ---------------- */
async function selectWallpaper(id) {
  settings.wallpaperId = id;
  saveSettings();
  await applyWallpaper();
  await renderWallpapers();
}

async function handleDeleteWallpaper(record) {
  try {
    clearCustomPreviewCache(record.id);
    await deleteWallpaper(record.id);
    if (settings.wallpaperId === record.id) {
      settings.wallpaperId = 'default';
      saveSettings();
      await applyWallpaper();
    }
    await renderWallpapers();
    toast('已删除本地壁纸');
  } catch (error) {
    console.error('删除壁纸失败：', error);
    toast('删除壁纸失败');
  }
}

async function renderWallpapers() {
  const grid = $('wallpaper-grid');
  if (!grid) return;

  try {
    wallpaperRecords = await getAllWallpapers();
  } catch (error) {
    console.error('读取壁纸列表失败：', error);
    wallpaperRecords = [];
  }

  for (const url of thumbObjectUrls) URL.revokeObjectURL(url);
  thumbObjectUrls = [];
  grid.innerHTML = '';

  // 内置默认壁纸：本地 assets 存在时优先视频/封面，否则回退纯 CSS 渐变
  const defaultCard = document.createElement('div');
  defaultCard.className = 'wp-card is-default' + (settings.wallpaperId === 'default' ? ' active' : '');
  defaultCard.dataset.id = 'default';
  const defaultHasVideo = defaultAssets.video;
  defaultCard.title = defaultHasVideo
    ? '默认动态壁纸（本地 assets，内置，不可删除）'
    : '默认静谧背景（内置渐变，不可删除）';
  const defaultPreviewHtml = defaultHasVideo && defaultAssets.cover
    ? `<img src="${DEFAULT_COVER_SRC}" alt="默认动态壁纸">`
    : '<div class="wp-default-preview" aria-hidden="true"></div>';
  defaultCard.innerHTML = `
    ${defaultPreviewHtml}
    <span class="wp-badge">${defaultHasVideo ? '内置视频' : '内置渐变'}</span>
    <span class="wp-check"><svg viewBox="0 0 16 16" width="12" height="12" aria-hidden="true"><path d="m3.2 8.3 3.1 3.1 6.5-6.7" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"/></svg></span>
    <span class="wp-name">${defaultHasVideo ? '默认动态壁纸' : '默认静谧背景'}</span>
  `;
  defaultCard.addEventListener('click', () => selectWallpaper('default'));
  grid.appendChild(defaultCard);

  for (const record of wallpaperRecords) {
    const card = document.createElement('div');
    card.className = 'wp-card' + (settings.wallpaperId === record.id ? ' active' : '');
    card.dataset.id = record.id;
    card.title = record.name || '本地壁纸';

    let thumbUrl = '';
    if (record.thumbBlob) {
      thumbUrl = URL.createObjectURL(record.thumbBlob);
      thumbObjectUrls.push(thumbUrl);
    }
    if (thumbUrl) {
      const img = document.createElement('img');
      img.src = thumbUrl;
      img.alt = record.name || '本地壁纸';
      card.appendChild(img);
    } else {
      const placeholder = document.createElement('div');
      placeholder.className = 'wp-placeholder';
      placeholder.textContent = record.kind === 'video' ? '本地视频' : '本地图片';
      card.appendChild(placeholder);
    }

    const badge = document.createElement('span');
    badge.className = 'wp-badge';
    badge.textContent = record.kind === 'video' ? '本地视频' : '本地图片';
    card.appendChild(badge);

    const name = document.createElement('span');
    name.className = 'wp-name';
    name.textContent = record.name || '本地壁纸';
    card.appendChild(name);

    const check = document.createElement('span');
    check.className = 'wp-check';
    check.innerHTML = '<svg viewBox="0 0 16 16" width="12" height="12" aria-hidden="true"><path d="m3.2 8.3 3.1 3.1 6.5-6.7" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round"/></svg>';
    card.appendChild(check);

    const delBtn = document.createElement('button');
    delBtn.type = 'button';
    delBtn.className = 'wp-delete';
    delBtn.title = '删除壁纸';
    delBtn.setAttribute('aria-label', `删除壁纸 ${record.name || ''}`);
    delBtn.innerHTML = '<svg viewBox="0 0 16 16" width="11" height="11" aria-hidden="true"><path d="M4 4l8 8M12 4l-8 8" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"/></svg>';
    delBtn.addEventListener('click', (event) => {
      event.stopPropagation();
      handleDeleteWallpaper(record);
    });
    card.appendChild(delBtn);

    card.addEventListener('click', () => selectWallpaper(record.id));
    grid.appendChild(card);
  }
}

async function handleWallpaperFile(file) {
  if (!file) return;
  if (file.size > 200 * 1024 * 1024) {
    toast('壁纸文件过大，单文件上限为 200MB');
    return;
  }
  toast('正在处理本地壁纸…', 4000);
  try {
    const record = await addWallpaperFromFile(file);
    settings.wallpaperId = record.id;
    saveSettings();
    await applyWallpaper();
    await renderWallpapers();
    toast('壁纸已导入并设为当前壁纸');
  } catch (error) {
    console.error('导入壁纸失败：', error);
    toast(error && error.message ? error.message : '导入壁纸失败');
  }
}

/* ---------------- 设置界面同步 ---------------- */
function syncSettingsUI() {
  $('opt-show-seconds').checked = settings.showSeconds;
  $('opt-24h').checked = settings.use24Hour;
  $('opt-show-lunar').checked = settings.showLunar;
  $('opt-show-quote').checked = settings.showQuote;
  $('opt-show-search').checked = settings.showSearch;
  $('opt-search-history').checked = settings.showSearchHistory;

  $('mask-range').value = String(settings.mask);
  $('mask-value').textContent = `${settings.mask}%`;
  $('blur-range').value = String(settings.blur);
  $('blur-value').textContent = `${settings.blur}px`;

  $('search-width-range').value = String(settings.searchWidth);
  $('search-width-value').textContent = `${settings.searchWidth}vw`;
  $('search-height-range').value = String(settings.searchHeight);
  $('search-height-value').textContent = `${settings.searchHeight}px`;
  $('search-radius-range').value = String(settings.searchRadius);
  $('search-radius-value').textContent = `${settings.searchRadius}px`;
  $('search-opacity-range').value = String(settings.searchOpacity);
  $('search-opacity-value').textContent = `${settings.searchOpacity}%`;
  $('search-top-range').value = String(settings.searchTop);
  $('search-top-value').textContent = `${settings.searchTop}vh`;

  $('engine-select').value = settings.engine;

  for (const btn of document.querySelectorAll('[data-quote-mode]')) {
    btn.classList.toggle('active', btn.dataset.quoteMode === settings.quoteMode);
  }
  for (const btn of document.querySelectorAll('[data-open-mode]')) {
    btn.classList.toggle('active', btn.dataset.openMode === settings.searchOpenMode);
  }

  $('search-section').classList.toggle('is-hidden-section', !settings.showSearch);
  $('quote-section').classList.toggle('is-hidden-section', !settings.showQuote);
  applyAppearanceVars();
  renderClock(new Date());
  renderDate(new Date());
}

function openDrawer() {
  $('drawer-overlay').classList.add('show');
  $('settings-drawer').classList.add('open');
  $('settings-drawer').setAttribute('aria-hidden', 'false');
  renderWallpapers();
}

function closeDrawer() {
  $('drawer-overlay').classList.remove('show');
  $('settings-drawer').classList.remove('open');
  $('settings-drawer').setAttribute('aria-hidden', 'true');
}

/* ---------------- 自定义语录管理 ---------------- */
function renderCustomQuotes() {
  const listEl = $('custom-quote-list');
  if (!listEl) return;
  listEl.innerHTML = '';
  if (!customQuotes.length) {
    const empty = document.createElement('div');
    empty.className = 'custom-quote-empty';
    empty.textContent = '还没有自定义语录，添加一条试试吧。';
    listEl.appendChild(empty);
    return;
  }
  customQuotes.forEach((quote, index) => {
    const item = document.createElement('div');
    item.className = 'custom-quote-item';

    const body = document.createElement('div');
    body.className = 'cq-body';
    const text = document.createElement('div');
    text.className = 'cq-text';
    text.textContent = quote.hitokoto;
    body.appendChild(text);
    const metaParts = [quote.from, quote.creator].filter(Boolean);
    if (metaParts.length) {
      const from = document.createElement('div');
      from.className = 'cq-from';
      from.textContent = '—— ' + metaParts.join(' · ');
      body.appendChild(from);
    }

    const delBtn = document.createElement('button');
    delBtn.type = 'button';
    delBtn.title = '删除这条语录';
    delBtn.setAttribute('aria-label', '删除这条自定义语录');
    delBtn.innerHTML = '<svg viewBox="0 0 16 16" width="11" height="11" aria-hidden="true"><path d="M4 4l8 8M12 4l-8 8" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"/></svg>';
    delBtn.addEventListener('click', () => {
      const removed = customQuotes.splice(index, 1)[0];
      saveCustomQuotes();
      renderCustomQuotes();
      if (removed && currentQuote && currentQuote.hitokoto === removed.hitokoto) refreshQuote();
      toast('已删除自定语录');
    });

    item.appendChild(body);
    item.appendChild(delBtn);
    listEl.appendChild(item);
  });
}

function addCustomQuote() {
  const textEl = $('custom-quote-text');
  const fromEl = $('custom-quote-from');
  const creatorEl = $('custom-quote-creator');
  const quote = normalizeQuote({
    hitokoto: textEl.value,
    from: fromEl.value,
    creator: creatorEl.value,
  });
  if (!quote) {
    toast('请输入语录内容');
    textEl.focus();
    return;
  }
  if (customQuotes.some((q) => q.hitokoto === quote.hitokoto) || builtinQuotes.some((q) => q.hitokoto === quote.hitokoto)) {
    toast('这条语录已经存在了');
    return;
  }
  customQuotes.push(quote);
  saveCustomQuotes();
  renderCustomQuotes();
  textEl.value = '';
  fromEl.value = '';
  creatorEl.value = '';
  toast('已添加自定义语录');
}

function downloadJson(filename, data) {
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1500);
}

function exportCustomQuotes() {
  downloadJson('aihome-custom-quotes.json', customQuotes);
  toast(`已导出自定义语录（${customQuotes.length} 条）`);
}

async function importCustomQuotesFile(file) {
  if (!file) return;
  try {
    const text = await file.text();
    const parsed = JSON.parse(text);
    const list = Array.isArray(parsed) ? parsed : parsed && Array.isArray(parsed.quotes) ? parsed.quotes : null;
    const incoming = normalizeQuotes(list);
    if (!incoming.length) {
      toast('文件中没有有效的语录');
      return;
    }
    const existing = new Set(customQuotes.map((q) => q.hitokoto));
    let added = 0;
    for (const q of incoming) {
      if (!existing.has(q.hitokoto)) {
        customQuotes.push(q);
        existing.add(q.hitokoto);
        added++;
      }
    }
    saveCustomQuotes();
    renderCustomQuotes();
    toast(added > 0 ? `已导入 ${added} 条自定义语录` : '语录已全部存在');
  } catch (error) {
    console.error('导入自定义语录失败：', error);
    toast('导入失败：JSON 文件格式有误');
  }
}

/* ---------------- 设置导入导出/重置 ---------------- */
function exportSettings() {
  downloadJson('aihome-offline-settings.json', {
    app: 'AiHome 离线极简版',
    version: 2,
    exportedAt: new Date().toISOString(),
    settings: { ...settings },
    customQuotes: customQuotes.map((q) => ({ ...q })),
  });
  toast('已导出设置与自定语录');
}

async function importSettingsFile(file) {
  if (!file) return;
  try {
    const text = await file.text();
    const parsed = JSON.parse(text);
    const rawSettings = parsed && typeof parsed === 'object' && parsed.settings && typeof parsed.settings === 'object'
      ? parsed.settings
      : parsed;
    settings = sanitizeSettings({ ...DEFAULT_SETTINGS, ...rawSettings });
    if (parsed && Array.isArray(parsed.customQuotes)) {
      customQuotes = normalizeQuotes(parsed.customQuotes);
      saveCustomQuotes();
      renderCustomQuotes();
    } else if (parsed && Array.isArray(parsed.quotes)) {
      customQuotes = normalizeQuotes(parsed.quotes);
      saveCustomQuotes();
      renderCustomQuotes();
    }
    saveSettings();
    syncSettingsUI();
    updateEngineUI();
    await applyWallpaper();
    await renderWallpapers();
    renderCustomQuotes();
    if (settings.quoteMode === 'daily') setDailyQuote(new Date());
    else setRandomQuote(true);
    toast('已导入设置');
  } catch (error) {
    console.error('导入设置失败：', error);
    toast('导入失败：JSON 文件格式有误');
  }
}

function resetSettings() {
  settings = { ...DEFAULT_SETTINGS };
  saveSettings();
  syncSettingsUI();
  updateEngineUI();
  applyWallpaper();
  renderWallpapers();
  if (settings.quoteMode === 'daily') setDailyQuote(new Date());
  else setRandomQuote(true);
  toast('已恢复默认设置');
}

/* ---------------- 事件绑定 ---------------- */
function bindEvents() {
  // 时钟/一言/搜索设置开关
  $('opt-show-seconds').addEventListener('change', (event) => {
    settings.showSeconds = event.target.checked;
    saveSettings();
    renderClock();
  });
  $('opt-24h').addEventListener('change', (event) => {
    settings.use24Hour = event.target.checked;
    saveSettings();
    renderClock();
  });
  $('opt-show-lunar').addEventListener('change', (event) => {
    settings.showLunar = event.target.checked;
    saveSettings();
    renderDate();
  });
  $('opt-show-quote').addEventListener('change', (event) => {
    settings.showQuote = event.target.checked;
    saveSettings();
    syncSettingsUI();
  });
  $('opt-show-search').addEventListener('change', (event) => {
    settings.showSearch = event.target.checked;
    saveSettings();
    syncSettingsUI();
    if (!settings.showSearch) hidePopovers();
  });
  $('opt-search-history').addEventListener('change', (event) => {
    settings.showSearchHistory = event.target.checked;
    saveSettings();
    if (!settings.showSearchHistory) $('history-popover').classList.add('hidden');
  });

  // 滑块
  $('mask-range').addEventListener('input', (event) => {
    settings.mask = clamp(event.target.value, 0, 80);
    $('mask-value').textContent = `${settings.mask}%`;
    applyAppearanceVars();
    saveSettings();
  });
  $('blur-range').addEventListener('input', (event) => {
    settings.blur = clamp(event.target.value, 0, 20);
    $('blur-value').textContent = `${settings.blur}px`;
    applyAppearanceVars();
    saveSettings();
  });
  $('search-width-range').addEventListener('input', (event) => {
    settings.searchWidth = clamp(event.target.value, 18, 70);
    $('search-width-value').textContent = `${settings.searchWidth}vw`;
    applyAppearanceVars();
    saveSettings();
  });
  $('search-height-range').addEventListener('input', (event) => {
    settings.searchHeight = clamp(event.target.value, 48, 90);
    $('search-height-value').textContent = `${settings.searchHeight}px`;
    applyAppearanceVars();
    saveSettings();
  });
  $('search-radius-range').addEventListener('input', (event) => {
    settings.searchRadius = clamp(event.target.value, 0, 45);
    $('search-radius-value').textContent = `${settings.searchRadius}px`;
    applyAppearanceVars();
    saveSettings();
  });
  $('search-opacity-range').addEventListener('input', (event) => {
    settings.searchOpacity = clamp(event.target.value, 20, 100);
    $('search-opacity-value').textContent = `${settings.searchOpacity}%`;
    applyAppearanceVars();
    saveSettings();
  });
  $('search-top-range').addEventListener('input', (event) => {
    settings.searchTop = clamp(event.target.value, 10, 80);
    $('search-top-value').textContent = `${settings.searchTop}vh`;
    applyAppearanceVars();
    saveSettings();
  });

  // 一言模式
  $('quote-mode').addEventListener('click', (event) => {
    const btn = event.target.closest('[data-quote-mode]');
    if (!btn) return;
    settings.quoteMode = btn.dataset.quoteMode === 'random' ? 'random' : 'daily';
    saveSettings();
    syncSettingsUI();
    if (settings.quoteMode === 'daily') setDailyQuote(new Date());
    else setRandomQuote(true);
  });

  // 打开方式
  $('search-open-mode').addEventListener('click', (event) => {
    const btn = event.target.closest('[data-open-mode]');
    if (!btn) return;
    settings.searchOpenMode = btn.dataset.openMode === 'new' ? 'new' : 'self';
    saveSettings();
    syncSettingsUI();
  });

  // 搜索引擎
  $('engine-select').addEventListener('change', (event) => selectEngine(event.target.value));
  $('engine-btn').addEventListener('click', (event) => {
    event.stopPropagation();
    $('history-popover').classList.add('hidden');
    toggleEnginePopover();
  });

  // 搜索提交与历史
  $('search-form').addEventListener('submit', (event) => {
    event.preventDefault();
    submitSearch();
  });
  $('search-input').addEventListener('focus', showHistoryPopoverIfAllowed);
  $('search-input').addEventListener('click', (event) => {
    event.stopPropagation();
    showHistoryPopoverIfAllowed();
  });
  $('search-input').addEventListener('input', (event) => {
    if (event.target.value.trim() !== '') {
      $('history-popover').classList.add('hidden');
    } else if (document.activeElement === event.target) {
      showHistoryPopoverIfAllowed();
    }
  });
  $('history-clear').addEventListener('click', (event) => {
    event.stopPropagation();
    clearHistory();
  });
  $('clear-history-btn').addEventListener('click', clearHistory);

  // 一言操作
  $('quote-refresh').addEventListener('click', refreshQuote);
  $('opt-quote-refresh').addEventListener('click', () => {
    refreshQuote();
    toast('已换一句');
  });
  $('quote-copy').addEventListener('click', copyCurrentQuote);
  $('toggle-quote-manager').addEventListener('click', () => {
    $('quote-manager').classList.toggle('hidden');
    if (!$('quote-manager').classList.contains('hidden')) renderCustomQuotes();
  });
  $('custom-quote-add').addEventListener('click', addCustomQuote);
  $('custom-quote-export').addEventListener('click', exportCustomQuotes);
  $('custom-quote-import-btn').addEventListener('click', () => $('custom-quote-import-file').click());
  $('custom-quote-import-file').addEventListener('change', async (event) => {
    const file = event.target.files && event.target.files[0];
    await importCustomQuotesFile(file);
    event.target.value = '';
  });

  // 壁纸导入
  $('wallpaper-import-btn').addEventListener('click', () => $('wallpaper-file').click());
  $('wallpaper-file').addEventListener('change', async (event) => {
    const file = event.target.files && event.target.files[0];
    await handleWallpaperFile(file);
    event.target.value = '';
  });

  // 设置抽屉
  $('settings-btn').addEventListener('click', () => {
    hidePopovers();
    openDrawer();
  });
  $('close-settings').addEventListener('click', closeDrawer);
  $('drawer-overlay').addEventListener('click', closeDrawer);

  // 导入导出/重置
  $('export-settings-btn').addEventListener('click', exportSettings);
  $('import-settings-btn').addEventListener('click', () => $('import-settings-file').click());
  $('import-settings-file').addEventListener('change', async (event) => {
    const file = event.target.files && event.target.files[0];
    await importSettingsFile(file);
    event.target.value = '';
  });
  $('reset-settings-btn').addEventListener('click', resetSettings);

  // 全局点击与键盘
  document.addEventListener('click', (event) => {
    if (!event.target.closest('#search-section')) hidePopovers();
  });
  document.addEventListener('keydown', (event) => {
    if (event.key === 'Escape') {
      if ($('settings-drawer').classList.contains('open')) {
        closeDrawer();
      } else {
        hidePopovers();
      }
    }
  });
}

async function init() {
  // 引擎下拉选项
  const engineSelect = $('engine-select');
  engineSelect.innerHTML = '';
  for (const engine of ENGINES) {
    const option = document.createElement('option');
    option.value = engine.key;
    option.textContent = engine.label;
    engineSelect.appendChild(option);
  }

  const cachedAssets = readCachedDefaultAssets();
  const hasAssetCache = Boolean(cachedAssets);
  defaultAssets = cachedAssets || { video: false, cover: false };

  // 所有同步可完成的初始化都放在任何 await 之前，保证时钟/日期/外观首帧即正确
  syncSettingsUI();
  updateEngineUI();
  renderCustomQuotes();
  bindEvents();
  applyAppearanceVars();
  currentQuote = getInitialQuote();
  startClock();

  if (settings.wallpaperId !== 'default' || hasAssetCache) {
    applyWallpaper();
  }

  const quotesPromise = loadQuotes().then(() => {
    if (settings.quoteMode === 'daily') {
      const now = new Date();
      const cached = readQuoteCache();
      const cachedQuote = cached && cached.mode === 'daily' && cached.date === dateKeyOf(now) ? normalizeQuote(cached) : null;
      if (cachedQuote && currentQuote &&
          cachedQuote.hitokoto === currentQuote.hitokoto &&
          (cachedQuote.from || '') === (currentQuote.from || '') &&
          (cachedQuote.creator || '') === (currentQuote.creator || '')) {
        currentQuote = cachedQuote;
        persistDailyQuote(cachedQuote, now);
      } else {
        setDailyQuote(now, true);
      }
    } else {
      if (!currentQuote) currentQuote = getInitialQuote();
      saveNextRandomQuote();
    }
  });

  const assets = await detectDefaultAssets();
  defaultAssets = assets;
  writeCachedDefaultAssets(assets);
  if (settings.wallpaperId === 'default') {
    await applyWallpaper();
  }
  renderWallpapers();
  await quotesPromise;
  window.addEventListener('beforeunload', () => {
    if (clockTimer) clearTimeout(clockTimer);
    if (wallpaperObjectUrl) URL.revokeObjectURL(wallpaperObjectUrl);
    if (customPreviewObjectUrl) URL.revokeObjectURL(customPreviewObjectUrl);
    for (const url of thumbObjectUrls) URL.revokeObjectURL(url);
  });
}

init().catch((error) => {
  console.error('AiHome 离线扩展初始化失败：', error);
});
