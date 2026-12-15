import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';
import { solarToLunar, getDateInfo } from '../extension/js/lunar.js';

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url));
const ORACLE_PATH = path.join(SCRIPT_DIR, 'lunar-oracle.json');

let checked = 0;
let failures = 0;
const report = [];
function fail(msg) {
  failures++;
  if (report.length < 30) report.push(msg);
}

// 可选的全量 oracle（6.2MB，不随仓库分发）：本地存在时执行 1900–2100 全量比对
let oracleLoaded = false;
if (fs.existsSync(ORACLE_PATH)) {
  oracleLoaded = true;
  const oracle = JSON.parse(fs.readFileSync(ORACLE_PATH, 'utf8'));
  const fields = oracle.fields;
  for (const line of oracle.days) {
    const p = line.split('\t');
    const r = {};
    fields.forEach((f, i) => r[f] = p[i] ?? '');
    const y = Number(r.ymd.slice(0, 4));
    if (y < 1900 || y > 2100) continue;
    checked++;
    const [yy, mm, dd] = r.ymd.split('-').map(Number);
    const ours = solarToLunar(yy, mm, dd);
    const checks = [
      ['lunarYear', ours.year, Number(r.lunarYear)],
      ['signedMonth', ours.signedMonth, Number(r.lunarMonth)],
      ['lunarDay', ours.day, Number(r.lunarDay)],
      ['yearGZ', ours.yearGanZhi, r.yearGZ],
      ['monthGZ', ours.monthGanZhi, r.monthGZ],
      ['dayGZ', ours.dayGanZhi, r.dayGZ],
      ['jieQi', ours.jieQi, r.jieqi],
      ['dayName', ours.dayName, r.dayCn],
      ['lunarFestivals', ours.lunarFestivals.join('|'), r.lunarFestivals],
    ];
    for (const [name, a, b] of checks) {
      if (a !== b) fail(`${r.ymd} ${name}: ours=${a} oracle=${b}`);
    }
  }
}

// 轻量固定断言：即使没有 6.2MB oracle，也可在开源仓库中独立运行
const cases = [
  { ymd: [1900, 1, 1], yearGZ: '己亥', monthGZ: '丙子', dayGZ: '甲戌', monthName: '腊月', dayName: '初一', jieQi: '', isLeap: false },
  { ymd: [1900, 1, 31], yearGZ: '庚子', monthGZ: '丁丑', dayGZ: '甲辰', monthName: '正月', dayName: '初一', festivals: ['春节'] },
  { ymd: [2025, 1, 29], yearGZ: '乙巳', monthGZ: '丁丑', dayGZ: '戊戌', monthName: '正月', dayName: '初一', festivals: ['春节'] },
  { ymd: [2026, 12, 7], yearGZ: '丙午', monthGZ: '庚子', dayGZ: '乙卯', monthName: '十月', dayName: '廿九', jieQi: '大雪', festivals: [] },
  { ymd: [2026, 12, 15], yearGZ: '丙午', monthGZ: '庚子', dayGZ: '癸亥', monthName: '十一月', dayName: '初七', jieQi: '', festivals: [] },
  { ymd: [2026, 12, 22], yearGZ: '丙午', monthGZ: '庚子', dayGZ: '庚午', monthName: '十一月', dayName: '十四', jieQi: '冬至', festivals: [] },
  { ymd: [2026, 2, 17], yearGZ: '丙午', monthName: '正月', dayName: '初一', festivals: ['春节'] },
  { ymd: [2026, 9, 25], yearGZ: '丙午', monthName: '八月', dayName: '十五', festivals: ['中秋节'] },
  // 原版实测：2027 春节为 2 月 6 日；除夕为 2 月 5 日
  { ymd: [2027, 2, 5], yearGZ: '丙午', monthName: '腊月', dayName: '廿九', festivals: ['除夕'] },
  { ymd: [2027, 2, 6], yearGZ: '丁未', monthName: '正月', dayName: '初一', festivals: ['春节'] },
  { ymd: [2027, 2, 7], yearGZ: '丁未', monthName: '正月', dayName: '初二', festivals: [] },
  { ymd: [2025, 7, 25], yearGZ: '乙巳', monthName: '闰六月', dayName: '初一', isLeap: true },
  { ymd: [2100, 12, 31], yearGZ: '庚申', monthGZ: '戊子', dayGZ: '丁未', monthName: '腊月', dayName: '初一', jieQi: '', festivals: [], isLeap: false },
];
for (const c of cases) {
  const [y, m, d] = c.ymd;
  const info = getDateInfo(y, m, d);
  const l = info.lunar;
  const exp = { ...c };
  delete exp.ymd;
  for (const [k, v] of Object.entries(exp)) {
    let actual;
    if (k === 'festivals') actual = l.festivals;
    else if (k === 'dayGZ') actual = l.dayGanZhi;
    else if (k === 'monthGZ') actual = l.monthGanZhi;
    else if (k === 'yearGZ') actual = l.yearGanZhi;
    else if (k === 'jieQi') actual = l.jieQi;
    else if (k === 'isLeap') actual = l.isLeap;
    else actual = l[k];
    const equal = k === 'festivals' ? JSON.stringify(actual) === JSON.stringify(v) : actual === v;
    if (!equal) fail(`CASE ${y}-${m}-${d} ${k}: ours=${JSON.stringify(actual)} expected=${JSON.stringify(v)}`);
  }
}

console.log(JSON.stringify({
  mode: oracleLoaded ? 'full-oracle+fixed-cases' : 'fixed-cases',
  checked_days: checked,
  fixed_cases: cases.length,
  failures,
  sample_failures: report,
  status: failures === 0 ? 'PASS' : 'FAIL',
}, null, 2));
process.exit(failures === 0 ? 0 : 1);
