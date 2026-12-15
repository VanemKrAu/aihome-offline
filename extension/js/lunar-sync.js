(function (global) {
  'use strict';
  if (global.AiHomeLunar) return;
  const data = global.AiHomeLunarData;
  if (!data) throw new Error('lunar data not loaded');
  const {
    LUNAR_BASE_YEAR,
    LUNAR_END_YEAR,
    LUNAR_YEAR_HEX,
    SOLAR_TERM_ORDER,
    SOLAR_TERMS,
    DAY_GZ_ANCHOR,
    LUNAR_ANCHOR,
  } = data;


const GAN = '甲乙丙丁戊己庚辛壬癸';
const ZHI = '子丑寅卯辰巳午未申酉戌亥';
const ZODIAC = '鼠牛虎兔龙蛇马羊猴鸡狗猪';
const WEEKDAYS = ['星期日', '星期一', '星期二', '星期三', '星期四', '星期五', '星期六'];

const MONTH_NAMES = ['', '正月', '二月', '三月', '四月', '五月', '六月', '七月', '八月', '九月', '十月', '十一月', '腊月'];
const DAY_NAMES = [
  '', '初一', '初二', '初三', '初四', '初五', '初六', '初七', '初八', '初九', '初十',
  '十一', '十二', '十三', '十四', '十五', '十六', '十七', '十八', '十九', '二十',
  '廿一', '廿二', '廿三', '廿四', '廿五', '廿六', '廿七', '廿八', '廿九', '三十',
];

const DAY_MS = 86400000;

function utcDayNumber(y, m, d) {
  return Math.floor(Date.UTC(y, m - 1, d) / DAY_MS);
}

function parseYmd(s) {
  const [y, m, d] = s.split('-').map(Number);
  return { y, m, d };
}

const ANCHOR_DAYS = utcDayNumber(LUNAR_ANCHOR.date ? parseYmd(LUNAR_ANCHOR.date).y : 1899, parseYmd(LUNAR_ANCHOR.date).m, parseYmd(LUNAR_ANCHOR.date).d);
const DAY_GZ_ANCHOR_DAYS = (() => {
  const p = parseYmd(DAY_GZ_ANCHOR.date);
  return utcDayNumber(p.y, p.m, p.d);
})();

const LUNAR_FESTIVALS = {
  '1-1': '春节',
  '1-15': '元宵节',
  '2-2': '龙头节',
  '5-5': '端午节',
  '7-7': '七夕节',
  '8-15': '中秋节',
  '9-9': '重阳节',
  '12-8': '腊八节',
};

const SOLAR_FESTIVALS = {
  '1-1': '元旦',
  '2-14': '情人节',
  '3-8': '妇女节',
  '3-12': '植树节',
  '3-15': '消费者权益日',
  '4-1': '愚人节',
  '5-1': '劳动节',
  '5-4': '青年节',
  '6-1': '儿童节',
  '7-1': '建党节',
  '8-1': '建军节',
  '9-10': '教师节',
  '10-1': '国庆节',
  '10-31': '万圣节前夜',
  '11-1': '万圣节',
  '12-24': '平安夜',
  '12-25': '圣诞节',
};

// 十二“节”对应的节气索引、月支、以及从寅月=1 起的月序
const JIE_TERMS = [
  { termIndex: 0, branch: 1, monthNumber: 12 }, // 小寒 -> 丑月
  { termIndex: 2, branch: 2, monthNumber: 1 },  // 立春 -> 寅月
  { termIndex: 4, branch: 3, monthNumber: 2 },  // 惊蛰 -> 卯月
  { termIndex: 6, branch: 4, monthNumber: 3 },  // 清明 -> 辰月
  { termIndex: 8, branch: 5, monthNumber: 4 },  // 立夏 -> 巳月
  { termIndex: 10, branch: 6, monthNumber: 5 }, // 芒种 -> 午月
  { termIndex: 12, branch: 7, monthNumber: 6 }, // 小暑 -> 未月
  { termIndex: 14, branch: 8, monthNumber: 7 }, // 立秋 -> 申月
  { termIndex: 16, branch: 9, monthNumber: 8 }, // 白露 -> 酉月
  { termIndex: 18, branch: 10, monthNumber: 9 }, // 寒露 -> 戌月
  { termIndex: 20, branch: 11, monthNumber: 10 }, // 立冬 -> 亥月
  { termIndex: 22, branch: 0, monthNumber: 11 }, // 大雪 -> 子月
];

function getYearInfo(lunarYear) {
  const idx = lunarYear - LUNAR_BASE_YEAR;
  if (idx < 0 || idx >= LUNAR_YEAR_HEX.length) return null;
  const hex = LUNAR_YEAR_HEX[idx];
  const leapMonth = hex & 0xf;
  const leapDays = leapMonth ? ((hex & 0x10000) ? 30 : 29) : 0;
  const monthDays = {};
  let bigMonths = 0;
  for (let m = 1; m <= 12; m++) {
    const len = (hex & (0x10000 >> m)) ? 30 : 29;
    monthDays[m] = len;
    if (len === 30) bigMonths++;
  }
  const totalDays = 12 * 29 + bigMonths + leapDays;
  return { year: lunarYear, hex, leapMonth, leapDays, monthDays, totalDays };
}

function getSolarTermsTerms(year) {
  if (year < 1900 || year > 2100) return null;
  return SOLAR_TERMS[year - 1900];
}

function getJieQi(year, month, day) {
  const terms = getSolarTermsTerms(year);
  if (!terms) return '';
  for (let i = 0; i < 24; i++) {
    if (Math.floor(i / 2) + 1 === month && terms[i] === day) return SOLAR_TERM_ORDER[i];
  }
  return '';
}

function getYearGanZhi(lunarYear) {
  const idx = ((lunarYear - 4) % 60 + 60) % 60;
  return GAN[idx % 10] + ZHI[idx % 12];
}

function getMonthGanZhi(year, month, day) {
  const terms = getSolarTermsTerms(year);
  if (!terms) return '';
  // 干支年以立春为界
  let solarYear = year;
  if (month < 2 || (month === 2 && day < terms[2])) solarYear = year - 1;

  let chosen = null;
  for (const j of JIE_TERMS) {
    const termMonth = Math.floor(j.termIndex / 2) + 1;
    const termDay = terms[j.termIndex];
    if (month > termMonth || (month === termMonth && day >= termDay)) {
      if (!chosen || termMonth > chosen.termMonth || (termMonth === chosen.termMonth && termDay > chosen.termDay)) {
        chosen = { ...j, termMonth, termDay };
      }
    }
  }
  if (!chosen) chosen = { branch: 0, monthNumber: 11 }; // 小寒前仍属子月
  const syIdx = ((solarYear - 4) % 60 + 60) % 60;
  const yearGan = syIdx % 10;
  const monthGan = ((yearGan % 5) * 2 + 2 + (chosen.monthNumber - 1)) % 10;
  return GAN[monthGan] + ZHI[chosen.branch];
}

function getDayGanZhi(year, month, day) {
  const days = utcDayNumber(year, month, day) - DAY_GZ_ANCHOR_DAYS;
  const idx = ((DAY_GZ_ANCHOR.index + days) % 60 + 60) % 60;
  return GAN[idx % 10] + ZHI[idx % 12];
}

function solarToLunar(year, month, day) {
  if (year < 1900 || year > 2100) {
    throw new RangeError(`lunar.js 仅支持 1900–2100 年，收到 ${year}-${month}-${day}`);
  }
  const targetDays = utcDayNumber(year, month, day);
  if (targetDays < ANCHOR_DAYS) {
    throw new RangeError('日期早于农历数据锚点 1899 年正月初一');
  }
  let offset = targetDays - ANCHOR_DAYS;
  let lunarYear = LUNAR_ANCHOR.year;
  let info = null;
  while (true) {
    info = getYearInfo(lunarYear);
    if (!info) throw new RangeError(`农历年 ${lunarYear} 超出数据范围`);
    if (offset < info.totalDays) break;
    offset -= info.totalDays;
    lunarYear++;
  }

  let lunarMonth = 0;
  let lunarDay = 0;
  let isLeap = false;
  let remaining = offset;
  for (let m = 1; m <= 12; m++) {
    const len = info.monthDays[m];
    if (remaining < len) {
      lunarMonth = m;
      lunarDay = remaining + 1;
      isLeap = false;
      break;
    }
    remaining -= len;
    if (info.leapMonth === m) {
      if (remaining < info.leapDays) {
        lunarMonth = m;
        lunarDay = remaining + 1;
        isLeap = true;
        break;
      }
      remaining -= info.leapDays;
    }
  }
  if (!lunarMonth) throw new Error('农历换算失败');

  const monthName = (isLeap ? '闰' : '') + MONTH_NAMES[lunarMonth];
  const dayName = DAY_NAMES[lunarDay];
  const jieQi = getJieQi(year, month, day);
  const lunarFestivals = [];
  if (!isLeap) {
    const f = LUNAR_FESTIVALS[`${lunarMonth}-${lunarDay}`];
    if (f) lunarFestivals.push(f);
    if (lunarMonth === 12 && lunarDay === info.monthDays[12]) lunarFestivals.push('除夕');
  }
  const solarFestivals = [];
  const sf = SOLAR_FESTIVALS[`${month}-${day}`];
  if (sf) solarFestivals.push(sf);

  const yearGZ = getYearGanZhi(lunarYear);
  return {
    year: lunarYear,
    month: lunarMonth,
    signedMonth: isLeap ? -lunarMonth : lunarMonth,
    day: lunarDay,
    isLeap,
    monthName,
    dayName,
    lunarText: monthName + dayName,
    yearGanZhi: yearGZ,
    monthGanZhi: getMonthGanZhi(year, month, day),
    dayGanZhi: getDayGanZhi(year, month, day),
    zodiac: ZODIAC[((lunarYear - 4) % 60 + 60) % 12],
    jieQi,
    lunarFestivals,
    solarFestivals,
    festivals: [...lunarFestivals, ...solarFestivals],
    monthDays: info.monthDays[lunarMonth],
    isBigMonth: info.monthDays[lunarMonth] === 30,
  };
}

function getDateInfo(year, month, day) {
  const lunar = solarToLunar(year, month, day);
  const date = new Date(year, month - 1, day);
  const title = lunar.festivals.length
    ? lunar.festivals.join(' · ')
    : lunar.jieQi || '';
  return {
    year,
    month,
    day,
    weekday: WEEKDAYS[date.getDay()],
    lunar,
    jieQi: lunar.jieQi,
    festivals: lunar.festivals,
    highlight: title,
    ganZhiLine: `${lunar.yearGanZhi}年 ${lunar.monthGanZhi}月 ${lunar.dayGanZhi}日`,
  };
}

function getDateInfoFromDate(date) {
  return getDateInfo(date.getFullYear(), date.getMonth() + 1, date.getDate());
}



function formatDateLine(info, showLunar = true) {
  const base = `${info.year} 年 ${info.month} 月 ${info.day} 日 ${info.weekday}`;
  if (!showLunar) return base;
  const lunar = info.lunar;
  let desc = lunar.dayName;
  if (info.jieQi) desc = info.jieQi;
  else if (lunar.day === 1) desc = lunar.month === 11 ? '冬月' : lunar.monthName;
  else if (info.festivals.length) {
    const first = info.festivals[0];
    if (first && first.length < 4) desc = first;
  }
  const scheduleText = info.festivals.length ? info.festivals[info.festivals.length - 1] : '今天无日程';
  return `${base} ${desc} · ${scheduleText}`;
}

  global.AiHomeLunar = {
    GAN,
    ZHI,
    ZODIAC,
    WEEKDAYS,
    solarToLunar,
    getDateInfo,
    getDateInfoFromDate,
    getJieQi,
    getYearInfo,
    getYearGanZhi,
    formatDateLine,
  };
})(typeof globalThis !== 'undefined' ? globalThis : window);
