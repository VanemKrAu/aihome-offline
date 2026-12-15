// 本地壁纸存储：IndexedDB AiHomeOfflineDB -> wallpapers
const DB_NAME = 'AiHomeOfflineDB';
const DB_VERSION = 1;
const STORE_NAME = 'wallpapers';

let dbPromise = null;

export function openWallpaperDB() {
  if (!dbPromise) {
    dbPromise = new Promise((resolve, reject) => {
      if (!('indexedDB' in window)) {
        reject(new Error('当前浏览器不支持 IndexedDB'));
        return;
      }
      const request = indexedDB.open(DB_NAME, DB_VERSION);
      request.onupgradeneeded = () => {
        const db = request.result;
        if (!db.objectStoreNames.contains(STORE_NAME)) {
          db.createObjectStore(STORE_NAME, { keyPath: 'id' });
        }
      };
      request.onsuccess = () => resolve(request.result);
      request.onerror = () => reject(request.error || new Error('打开本地壁纸数据库失败'));
    });
  }
  return dbPromise;
}

function txDone(tx) {
  return new Promise((resolve, reject) => {
    tx.oncomplete = () => resolve();
    tx.onerror = () => reject(tx.error || new Error('数据库事务失败'));
    tx.onabort = () => reject(tx.error || new Error('数据库事务中止'));
  });
}

export async function getAllWallpapers() {
  const db = await openWallpaperDB();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, 'readonly');
    const req = tx.objectStore(STORE_NAME).getAll();
    req.onsuccess = () => {
      const list = req.result || [];
      list.sort((a, b) => (b.createdAt || 0) - (a.createdAt || 0));
      resolve(list);
    };
    req.onerror = () => reject(req.error || new Error('读取壁纸列表失败'));
  });
}

export async function getWallpaper(id) {
  const db = await openWallpaperDB();
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, 'readonly');
    const req = tx.objectStore(STORE_NAME).get(id);
    req.onsuccess = () => resolve(req.result || null);
    req.onerror = () => reject(req.error || new Error('读取壁纸失败'));
  });
}

export async function deleteWallpaper(id) {
  const db = await openWallpaperDB();
  const tx = db.transaction(STORE_NAME, 'readwrite');
  tx.objectStore(STORE_NAME).delete(id);
  await txDone(tx);
}

function randomId() {
  const bytes = new Uint8Array(8);
  crypto.getRandomValues(bytes);
  return 'wp_' + Date.now().toString(36) + '_' + Array.from(bytes, (b) => b.toString(16).padStart(2, '0')).join('');
}

async function canvasToBlob(canvas, type = 'image/jpeg', quality = 0.84) {
  return new Promise((resolve, reject) => {
    canvas.toBlob((blob) => (blob ? resolve(blob) : reject(new Error('缩略图生成失败'))), type, quality);
  });
}

async function createImageThumbnail(blob) {
  const url = URL.createObjectURL(blob);
  try {
    const img = await new Promise((resolve, reject) => {
      const el = new Image();
      el.onload = () => resolve(el);
      el.onerror = () => reject(new Error('图片解码失败'));
      el.src = url;
    });
    const maxSide = 560;
    const scale = Math.min(1, maxSide / Math.max(img.naturalWidth || 1, img.naturalHeight || 1));
    const canvas = document.createElement('canvas');
    canvas.width = Math.max(1, Math.round((img.naturalWidth || 1) * scale));
    canvas.height = Math.max(1, Math.round((img.naturalHeight || 1) * scale));
    const ctx = canvas.getContext('2d');
    ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
    return await canvasToBlob(canvas, 'image/jpeg', 0.84);
  } finally {
    URL.revokeObjectURL(url);
  }
}

async function createVideoThumbnail(blob) {
  const url = URL.createObjectURL(blob);
  const video = document.createElement('video');
  video.muted = true;
  video.playsInline = true;
  video.preload = 'auto';
  video.src = url;
  try {
    await new Promise((resolve, reject) => {
      const timer = setTimeout(() => reject(new Error('视频读取超时')), 8000);
      video.onloadedmetadata = () => { clearTimeout(timer); resolve(); };
      video.onerror = () => { clearTimeout(timer); reject(new Error('视频解码失败')); };
    });
    const duration = Number.isFinite(video.duration) && video.duration > 0 ? video.duration : 0.2;
    const target = Math.min(0.2, Math.max(0, duration / 2));
    await new Promise((resolve, reject) => {
      const timer = setTimeout(() => reject(new Error('视频截帧超时')), 8000);
      video.onseeked = () => { clearTimeout(timer); resolve(); };
      video.onerror = () => { clearTimeout(timer); reject(new Error('视频截帧失败')); };
      try {
        video.currentTime = target;
      } catch (error) {
        clearTimeout(timer);
        reject(error);
      }
    });
    const maxSide = 560;
    const vw = video.videoWidth || 16;
    const vh = video.videoHeight || 9;
    const scale = Math.min(1, maxSide / Math.max(vw, vh));
    const canvas = document.createElement('canvas');
    canvas.width = Math.max(1, Math.round(vw * scale));
    canvas.height = Math.max(1, Math.round(vh * scale));
    canvas.getContext('2d').drawImage(video, 0, 0, canvas.width, canvas.height);
    return await canvasToBlob(canvas, 'image/jpeg', 0.84);
  } finally {
    video.removeAttribute('src');
    video.load();
    URL.revokeObjectURL(url);
  }
}

export async function addWallpaperFromFile(file) {
  const mime = (file.type || '').toLowerCase();
  const isImage = ['image/jpeg', 'image/png', 'image/webp', 'image/gif'].includes(mime);
  const isVideo = ['video/mp4', 'video/webm'].includes(mime);
  if (!isImage && !isVideo) {
    throw new Error('仅支持 JPG / PNG / WebP / GIF / MP4 / WebM 壁纸');
  }
  let thumbBlob = null;
  try {
    thumbBlob = isVideo ? await createVideoThumbnail(file) : await createImageThumbnail(file);
  } catch (error) {
    console.warn('生成壁纸缩略图失败，使用占位样式：', error);
    thumbBlob = null;
  }
  const record = {
    id: randomId(),
    name: file.name || (isVideo ? '本地视频壁纸' : '本地图片壁纸'),
    mime,
    kind: isVideo ? 'video' : 'image',
    blob: file,
    thumbBlob,
    size: file.size,
    createdAt: Date.now(),
  };
  const db = await openWallpaperDB();
  const tx = db.transaction(STORE_NAME, 'readwrite');
  tx.objectStore(STORE_NAME).put(record);
  await txDone(tx);
  return record;
}
