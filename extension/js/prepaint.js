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
  let initialQuote = null;
  if (settings.quoteMode === 'random') {
    initialQuote = normalizeQuote(readJSON(NEXT_QUOTE_KEY));
  } else {
    const cached = readJSON(QUOTE_CACHE_KEY);
    if (cached && cached.mode === 'daily' && cached.date === dateKey) {
      initialQuote = normalizeQuote(cached);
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

  function hideVideo(videoEl) {
    if (!videoEl) return;
    videoEl.pause();
    videoEl.classList.add('is-hidden');
    videoEl.removeAttribute('poster');
    if (videoEl.hasAttribute('src')) {
      videoEl.removeAttribute('src');
      videoEl.load();
    }
  }

  function revealVideoWhenReady(videoEl, expectedSrc) {
    if (!videoEl || !expectedSrc) return;
    if (typeof videoEl.__aihomeRevealCleanup === 'function') {
      videoEl.__aihomeRevealCleanup();
    }
    let cleaned = false;
    const cleanup = () => {
      cleaned = true;
      videoEl.removeEventListener('playing', reveal);
      videoEl.removeEventListener('canplay', reveal);
      videoEl.removeEventListener('loadeddata', reveal);
      videoEl.removeEventListener('timeupdate', reveal);
    };
    const reveal = () => {
      if (cleaned) return;
      if (videoEl.getAttribute('src') !== expectedSrc) return;
      if (videoEl.readyState >= 2 && videoEl.videoWidth > 0 && !videoEl.paused) {
        videoEl.classList.remove('is-hidden');
        cleanup();
      }
    };
    videoEl.__aihomeRevealCleanup = cleanup;
    videoEl.addEventListener('playing', reveal);
    videoEl.addEventListener('canplay', reveal);
    videoEl.addEventListener('loadeddata', reveal);
    videoEl.addEventListener('timeupdate', reveal);
    reveal();
  }

  window.AiHomePrepaint = { revealVideoWhenReady, setCover, hideImage, hideVideo };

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
    videoEl.muted = true;
    videoEl.loop = true;
    videoEl.playsInline = true;
    videoEl.classList.add('is-hidden');
    if (videoEl.getAttribute('src') !== DEFAULT_VIDEO_SRC) {
      videoEl.src = DEFAULT_VIDEO_SRC;
    }
    revealVideoWhenReady(videoEl, DEFAULT_VIDEO_SRC);
    try {
      const playPromise = videoEl.play();
      if (playPromise && typeof playPromise.catch === 'function') playPromise.catch(() => {});
    } catch (error) {
      // 保持封面托底
    }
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
