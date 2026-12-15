import './lunar-data.js';
import './lunar-sync.js';

const api = globalThis.AiHomeLunar;
if (!api) throw new Error('农历核心脚本未加载');

export const GAN = api.GAN;
export const ZHI = api.ZHI;
export const ZODIAC = api.ZODIAC;
export const WEEKDAYS = api.WEEKDAYS;
export const solarToLunar = api.solarToLunar;
export const getDateInfo = api.getDateInfo;
export const getDateInfoFromDate = api.getDateInfoFromDate;
export const getJieQi = api.getJieQi;
export const getYearInfo = api.getYearInfo;
export const getYearGanZhi = api.getYearGanZhi;
export const formatDateLine = api.formatDateLine;
export default api;
