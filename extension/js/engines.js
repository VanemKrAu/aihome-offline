import './engines-sync.js';

const api = globalThis.AiHomeEngines;
if (!api) throw new Error('搜索引擎配置脚本未加载');

export const ENGINES = api.ENGINES;
export const DEFAULT_ENGINE_KEY = api.DEFAULT_ENGINE_KEY;
export const getEngine = api.getEngine;
export default api;
