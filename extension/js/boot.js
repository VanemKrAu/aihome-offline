(function () {
  'use strict';

  const SETTINGS_KEY = 'aihome_offline_settings_v1';
  const ASSET_CACHE_KEY = 'aihome_offline_default_assets_v1';
  const CUSTOM_PREVIEW_CACHE_KEY = 'aihome_offline_custom_preview_v1';

  function clamp(value, min, max) {
    const n = Number(value);
    if (!Number.isFinite(n)) return min;
    return Math.min(max, Math.max(min, n));
  }

  function readJSON(key) {
    try {
      const raw = localStorage.getItem(key);
      return raw ? JSON.parse(raw) : null;
    } catch (error) {
      return null;
    }
  }

  function readSettings() {
    const raw = readJSON(SETTINGS_KEY);
    const s = raw && typeof raw === 'object' ? raw : {};
    return {
      showSeconds: typeof s.showSeconds === 'boolean' ? s.showSeconds : true,
      use24Hour: typeof s.use24Hour === 'boolean' ? s.use24Hour : true,
      showLunar: typeof s.showLunar === 'boolean' ? s.showLunar : true,
      showQuote: typeof s.showQuote === 'boolean' ? s.showQuote : true,
      quoteMode: s.quoteMode === 'random' ? 'random' : 'daily',
      showSearch: typeof s.showSearch === 'boolean' ? s.showSearch : true,
      searchWidth: clamp(s.searchWidth ?? 38, 18, 70),
      searchHeight: clamp(s.searchHeight ?? 64, 48, 90),
      searchRadius: clamp(s.searchRadius ?? 30, 0, 45),
      searchOpacity: clamp(s.searchOpacity ?? 80, 20, 100),
      searchTop: clamp(s.searchTop ?? 36, 10, 80),
      engine: typeof s.engine === 'string' && s.engine ? s.engine : 'bing',
      mask: clamp(s.mask ?? 0, 0, 80),
      blur: clamp(s.blur ?? 0, 0, 20),
      wallpaperId: typeof s.wallpaperId === 'string' && s.wallpaperId ? s.wallpaperId : 'default',
    };
  }

  function readDefaultAssets() {
    const cached = readJSON(ASSET_CACHE_KEY);
    if (cached && typeof cached === 'object' && typeof cached.hasVideo === 'boolean') {
      return {
        hasVideo: cached.hasVideo,
        hasCover: Boolean(cached.hasCover),
        activeWallpaperId: typeof cached.activeWallpaperId === 'string' ? cached.activeWallpaperId : '',
      };
    }
    return null;
  }

  function readCustomPreview(activeWallpaperId) {
    if (!activeWallpaperId || activeWallpaperId === 'default') return null;
    const cached = readJSON(CUSTOM_PREVIEW_CACHE_KEY);
    if (!cached || typeof cached !== 'object') return null;
    if (cached.id !== activeWallpaperId) return null;
    if (typeof cached.dataUrl !== 'string' || !cached.dataUrl.startsWith('data:image/')) return null;
    if (cached.dataUrl.length > 360000) return null;
    return cached;
  }

  const settings = readSettings();
  const assets = readDefaultAssets();
  const customPreview = readCustomPreview(settings.wallpaperId);
  const root = document.documentElement;
  root.classList.add('is-booting');

  root.style.setProperty('--bg-mask-alpha', String(settings.mask / 100));
  root.style.setProperty('--bg-blur', `${settings.blur}px`);
  root.style.setProperty('--bg-scale', String(1 + settings.blur * 0.009));
  root.style.setProperty('--search-width', `${settings.searchWidth}vw`);
  root.style.setProperty('--search-height', `${settings.searchHeight}px`);
  root.style.setProperty('--search-radius', `${settings.searchRadius}px`);
  root.style.setProperty('--search-opacity', String(settings.searchOpacity / 100));
  root.style.setProperty('--search-top', `${settings.searchTop}vh`);
  root.style.backgroundColor = '#050911';

  let bgMode = 'pending';
  if (settings.wallpaperId !== 'default') {
    bgMode = 'custom';
  } else if (assets && assets.hasVideo) {
    bgMode = 'video';
  } else if (assets && !assets.hasVideo) {
    bgMode = 'gradient';
  }

  root.dataset.bgMode = bgMode;
  root.dataset.bgHasCover = assets && assets.hasCover ? '1' : '0';

  window.AiHomeBoot = {
    settings,
    defaultAssets: assets || { hasVideo: false, hasCover: false, activeWallpaperId: '' },
    customPreview,
    bgMode,
  };
})();
