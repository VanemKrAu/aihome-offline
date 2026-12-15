(function () {
  'use strict';

  const boot = window.AiHomeBoot || {};
  const settings = boot.settings || {};
  const assets = boot.defaultAssets || {};
  const DEFAULT_VIDEO_SRC = 'assets/default-wallpaper.mp4';
  const DEFAULT_COVER_SRC = 'assets/default-wallpaper-cover.png';
  const QUOTE_CACHE_KEY = 'aihome_offline_quote_cache_v1';
  const NEXT_QUOTE_KEY = 'aihome_offline_next_quote_v1';
  const ENGINE_UI_CACHE_KEY = 'aihome_offline_engine_ui_v1';
  const FALLBACK_QUOTE = {
    hitokoto: '长风破浪会有时，直挂云帆济沧海。',
    from: '《行路难·其一》',
    creator: '李白',
  };

  const $ = (id) => document.getElementById(id);
  const pad2 = (n) => String(n).padStart(2, '0');

  function readJSON(key) {
    try {
      const raw = localStorage.getItem(key);
      return raw ? JSON.parse(raw) : null;
    } catch (error) {
      return null;
    }
  }

  function normalizeQuote(item) {
    if (!item || typeof item !== 'object' || typeof item.hitokoto !== 'string') return null;
    const hitokoto = item.hitokoto.trim();
    if (!hitokoto) return null;
    return {
      hitokoto,
      from: typeof item.from === 'string' ? item.from.trim() : '',
      creator: typeof item.creator === 'string' ? item.creator.trim() : '',
    };
  }

  function quoteFromParts(quote) {
    const parts = [];
    if (quote.from) parts.push(quote.from);
    if (quote.creator) parts.push(quote.creator);
    return parts.join(' · ');
  }

  const now = new Date();

  let hour = now.getHours();
  let ampmText = '';
  if (settings.use24Hour === false) {
    ampmText = hour >= 12 ? '下午' : '上午';
    hour = hour % 12 || 12;
  }
  const clockParts = [pad2(hour), pad2(now.getMinutes())];
  if (settings.showSeconds !== false) clockParts.push(pad2(now.getSeconds()));
  const clockTime = $('clock-time');
  if (clockTime) clockTime.textContent = clockParts.join(' : ');
  const clockAmpm = $('clock-ampm');
  if (clockAmpm) clockAmpm.textContent = ampmText;

  const dateLine = $('date-line');
  if (dateLine) {
    const lunarApi = window.AiHomeLunar;
    const weekdays = ['星期日', '星期一', '星期二', '星期三', '星期四', '星期五', '星期六'];
    let dateText = `${now.getFullYear()} 年 ${now.getMonth() + 1} 月 ${now.getDate()} 日 ${weekdays[now.getDay()]}`;
    if (lunarApi && typeof lunarApi.getDateInfo === 'function' && typeof lunarApi.formatDateLine === 'function') {
      try {
        const info = lunarApi.getDateInfo(now.getFullYear(), now.getMonth() + 1, now.getDate());
        dateText = lunarApi.formatDateLine(info, settings.showLunar !== false);
      } catch (error) {
        // 保留公历日期兜底
      }
    }
    dateLine.textContent = dateText;
  }

  const dateKey = `${now.getFullYear()}-${pad2(now.getMonth() + 1)}-${pad2(now.getDate())}`;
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
  function hashString(text) {
    let hash = 2166136261;
    for (let i = 0; i < text.length; i++) {
      hash ^= text.charCodeAt(i);
      hash = Math.imul(hash, 16777619);
    }
    return hash >>> 0;
  }
  function getSyncQuotes() {
    const builtin = normalizeQuotes(window.AiHomeQuotesData || []);
    let custom = [];
    try {
      const rawCustom = localStorage.getItem('aihome_offline_custom_quotes_v1');
      custom = normalizeQuotes(rawCustom ? JSON.parse(rawCustom) : []);
    } catch (error) {
      custom = [];
    }
    return builtin.concat(custom);
  }
  let initialQuote = null;
  if (settings.quoteMode === 'random') {
    initialQuote = normalizeQuote(readJSON(NEXT_QUOTE_KEY));
  } else {
    const cached = readJSON(QUOTE_CACHE_KEY);
    if (cached && cached.mode === 'daily' && cached.date === dateKey) {
      initialQuote = normalizeQuote(cached);
    }
    if (!initialQuote) {
      const list = getSyncQuotes();
      if (list.length) {
        initialQuote = list[hashString(dateKey) % list.length];
        try {
          localStorage.setItem(QUOTE_CACHE_KEY, JSON.stringify({
            mode: 'daily',
            date: dateKey,
            hitokoto: initialQuote.hitokoto,
            from: initialQuote.from || '',
            creator: initialQuote.creator || '',
          }));
        } catch (error) {
          // 忽略本地存储异常
        }
      }
    }
  }
  if (!initialQuote) initialQuote = FALLBACK_QUOTE;

  const quoteText = $('quote-text');
  if (quoteText) quoteText.textContent = initialQuote.hitokoto;
  const quoteFrom = $('quote-from');
  if (quoteFrom) quoteFrom.textContent = quoteFromParts(initialQuote);

  if (settings.showSearch === false) {
    const searchSection = $('search-section');
    if (searchSection) searchSection.classList.add('is-hidden-section');
  }
  if (settings.showQuote === false) {
    const quoteSection = $('quote-section');
    if (quoteSection) quoteSection.classList.add('is-hidden-section');
  }

  const engineApi = window.AiHomeEngines;
  const engineKey = settings.engine || (engineApi && engineApi.DEFAULT_ENGINE_KEY) || 'bing';
  let engineUi = null;
  if (engineApi && typeof engineApi.getEngine === 'function') {
    const engine = engineApi.getEngine(engineKey);
    if (engine) {
      engineUi = {
        key: engine.key,
        label: engine.label,
        shortLabel: engine.shortLabel,
        icon: engine.icon,
      };
    }
  }
  if (!engineUi) {
    const cachedEngine = readJSON(ENGINE_UI_CACHE_KEY);
    if (cachedEngine && cachedEngine.key === engineKey && cachedEngine.icon) {
      engineUi = cachedEngine;
    } else {
      engineUi = { key: 'bing', icon: 'assets/engines/bing.png', shortLabel: '必应' };
    }
  }
  const engineIcon = $('engine-icon');
  if (engineIcon && engineUi.icon) engineIcon.src = engineUi.icon;
  const searchInput = $('search-input');
  if (searchInput && engineUi.shortLabel) searchInput.placeholder = `使用 ${engineUi.shortLabel} 搜索，或输入网址`;

  function setCover(src) {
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

  function hideImage() {
    const imgEl = $('bg-image');
    if (!imgEl) return;
    imgEl.classList.add('is-hidden');
    imgEl.removeAttribute('src');
  }

  function cancelVideoTakeover(videoEl) {
    const state = videoEl.__aihomeVideoTakeover;
    if (!state) return;
    state.cancelled = true;
    if (state.idleId != null && typeof window.cancelIdleCallback === 'function') {
      try { window.cancelIdleCallback(state.idleId); } catch (error) {}
    }
    if (state.timer != null) clearTimeout(state.timer);
    if (state.rafIds && state.rafIds.length) {
      for (const id of state.rafIds) cancelAnimationFrame(id);
    }
    if (state.rvfcId != null && typeof videoEl.cancelVideoFrameCallback === 'function') {
      try { videoEl.cancelVideoFrameCallback(state.rvfcId); } catch (error) {}
    }
    if (state.fallbackTimer != null) clearTimeout(state.fallbackTimer);
    if (state.fallbackPoller != null) clearInterval(state.fallbackPoller);
    if (typeof state.fallbackCleanup === 'function') state.fallbackCleanup();
    delete videoEl.__aihomeVideoTakeover;
  }

  function hideVideo(videoEl) {
    if (!videoEl) return;
    cancelVideoTakeover(videoEl);
    videoEl.pause();
    videoEl.classList.add('is-hidden');
    videoEl.removeAttribute('poster');
    if (videoEl.hasAttribute('src')) {
      videoEl.removeAttribute('src');
      videoEl.load();
    }
  }

  function cleanupVideoMonitor(videoEl, state) {
    if (state.rvfcId != null && typeof videoEl.cancelVideoFrameCallback === 'function') {
      try { videoEl.cancelVideoFrameCallback(state.rvfcId); } catch (error) {}
    }
    state.rvfcId = null;
    if (state.fallbackTimer != null) {
      clearTimeout(state.fallbackTimer);
      state.fallbackTimer = null;
    }
    if (state.fallbackPoller != null) {
      clearInterval(state.fallbackPoller);
      state.fallbackPoller = null;
    }
    if (typeof state.fallbackCleanup === 'function') {
      state.fallbackCleanup();
      state.fallbackCleanup = null;
    }
  }

  function showVideo(videoEl, expectedSrc) {
    if (!videoEl || !expectedSrc) return;
    const existing = videoEl.__aihomeVideoTakeover;
    if (existing && !existing.cancelled && existing.src === expectedSrc) {
      if (existing.revealed && videoEl.paused) {
        try {
          const playPromise = videoEl.play();
          if (playPromise && typeof playPromise.catch === 'function') playPromise.catch(() => {});
        } catch (error) {}
      }
      return;
    }
    cancelVideoTakeover(videoEl);
    videoEl.pause();
    videoEl.classList.add('is-hidden');
    videoEl.removeAttribute('poster');

    const state = {
      src: expectedSrc,
      cancelled: false,
      revealed: false,
      rafIds: [],
      timer: null,
      idleId: null,
      rvfcId: null,
      fallbackTimer: null,
      fallbackPoller: null,
      fallbackCleanup: null,
      streak: 0,
      lastMediaTime: -1,
      lastCallbackNow: 0,
    };
    videoEl.__aihomeVideoTakeover = state;

    const finishReveal = () => {
      if (state.cancelled || state.revealed) return;
      if (videoEl.getAttribute('src') !== state.src) return;
      if (!(videoEl.readyState >= 2 && videoEl.videoWidth > 0 && !videoEl.paused && !videoEl.ended)) return;
      cleanupVideoMonitor(videoEl, state);
      state.revealed = true;
      videoEl.classList.remove('is-hidden');
    };

    const startFallbackMonitor = () => {
      if (state.cancelled || state.revealed || state.fallbackCleanup) return;
      const check = () => {
        if (state.cancelled || state.revealed) return;
        if (videoEl.getAttribute('src') !== state.src) return;
        if (videoEl.readyState >= 2 && videoEl.videoWidth > 0 && !videoEl.paused && !videoEl.ended && videoEl.currentTime > 0.12) {
          finishReveal();
        }
      };
      const onTimeUpdate = () => check();
      videoEl.addEventListener('timeupdate', onTimeUpdate);
      videoEl.addEventListener('playing', onTimeUpdate);
      videoEl.addEventListener('canplay', onTimeUpdate);
      videoEl.addEventListener('loadeddata', onTimeUpdate);
      state.fallbackCleanup = () => {
        videoEl.removeEventListener('timeupdate', onTimeUpdate);
        videoEl.removeEventListener('playing', onTimeUpdate);
        videoEl.removeEventListener('canplay', onTimeUpdate);
        videoEl.removeEventListener('loadeddata', onTimeUpdate);
      };
      state.fallbackPoller = setInterval(check, 120);
      check();
    };

    const installFrameMonitor = () => {
      if (typeof videoEl.requestVideoFrameCallback === 'function') {
        const onVideoFrame = (now, metadata) => {
          state.rvfcId = null;
          if (state.cancelled || state.revealed) return;
          if (videoEl.getAttribute('src') !== state.src) return;
          const ready = videoEl.readyState >= 2 && videoEl.videoWidth > 0 && !videoEl.paused && !videoEl.ended;
          const mediaTime = metadata && typeof metadata.mediaTime === 'number' ? metadata.mediaTime : NaN;
          const gapOk = state.lastCallbackNow === 0 || (now - state.lastCallbackNow) <= 500;
          const progressed = Number.isFinite(mediaTime) && mediaTime >= 0 && mediaTime > state.lastMediaTime + 0.0005;
          if (ready && gapOk && progressed) {
            state.streak += 1;
          } else {
            state.streak = 0;
          }
          if (Number.isFinite(mediaTime)) state.lastMediaTime = mediaTime;
          if (Number.isFinite(now)) state.lastCallbackNow = now;
          if (state.streak >= 3) {
            finishReveal();
            return;
          }
          state.rvfcId = videoEl.requestVideoFrameCallback(onVideoFrame);
        };
        state.rvfcId = videoEl.requestVideoFrameCallback(onVideoFrame);
        state.fallbackTimer = setTimeout(() => {
          state.fallbackTimer = null;
          if (state.cancelled || state.revealed) return;
          startFallbackMonitor();
        }, 1600);
      } else {
        startFallbackMonitor();
      }
    };

    const begin = () => {
      state.idleId = null;
      state.timer = null;
      if (state.cancelled) return;
      videoEl.classList.add('is-hidden');
      videoEl.muted = true;
      videoEl.loop = true;
      videoEl.playsInline = true;
      videoEl.removeAttribute('poster');
      if (videoEl.getAttribute('src') !== state.src) {
        videoEl.pause();
        videoEl.src = state.src;
      }
      installFrameMonitor();
      try {
        const playPromise = videoEl.play();
        if (playPromise && typeof playPromise.catch === 'function') playPromise.catch(() => {});
      } catch (error) {
        // 保留封面托底，不输出控制台错误
      }
    };

    const raf1 = requestAnimationFrame(() => {
      state.rafIds = state.rafIds.filter((id) => id !== raf1);
      if (state.cancelled) return;
      const raf2 = requestAnimationFrame(() => {
        state.rafIds = state.rafIds.filter((id) => id !== raf2);
        if (state.cancelled) return;
        if (typeof window.requestIdleCallback === 'function') {
          state.idleId = window.requestIdleCallback(begin, { timeout: 220 });
        } else {
          state.timer = setTimeout(begin, 80);
        }
      });
      state.rafIds.push(raf2);
    });
    state.rafIds.push(raf1);
  }

  window.AiHomePrepaint = { showVideo, setCover, hideImage, hideVideo };

  const stage = $('bg-stage');
  const cover = $('bg-cover');
  const imgEl = $('bg-image');
  const videoEl = $('bg-video');
  const mode = boot.bgMode || 'pending';

  if (mode === 'video' && videoEl) {
    if (stage) stage.classList.remove('bg-stage--gradient');
    hideImage();
    if (cover) {
      if (assets.hasCover) {
        setCover(DEFAULT_COVER_SRC);
      } else {
        cover.classList.add('is-hidden');
        cover.removeAttribute('src');
      }
    }
    if (imgEl) {
      imgEl.classList.add('is-hidden');
      imgEl.removeAttribute('src');
    }
    videoEl.removeAttribute('poster');
    videoEl.classList.add('is-hidden');
    showVideo(videoEl, DEFAULT_VIDEO_SRC);
  } else if (mode === 'gradient') {
    if (cover) {
      cover.classList.add('is-hidden');
      cover.removeAttribute('src');
    }
    hideImage();
    hideVideo(videoEl);
    if (stage) stage.classList.add('bg-stage--gradient');
  } else if (mode === 'custom' && boot.customPreview && boot.customPreview.dataUrl) {
    if (stage) stage.classList.remove('bg-stage--gradient');
    setCover(boot.customPreview.dataUrl);
    hideImage();
    hideVideo(videoEl);
  } else {
    if (stage) stage.classList.remove('bg-stage--gradient');
    if (cover) {
      cover.classList.add('is-hidden');
      cover.removeAttribute('src');
    }
    hideImage();
    hideVideo(videoEl);
  }

  requestAnimationFrame(() => {
    requestAnimationFrame(() => {
      document.documentElement.classList.remove('is-booting');
    });
  });
})();
