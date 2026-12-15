import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url));
const PROJECT_ROOT = path.resolve(SCRIPT_DIR, '..');
const QUOTES_PATH = path.join(PROJECT_ROOT, 'extension', 'data', 'quotes.json');
const SYNC_QUOTES_PATH = path.join(PROJECT_ROOT, 'extension', 'js', 'quotes-sync.js');
const quotes = JSON.parse(fs.readFileSync(QUOTES_PATH, 'utf8'));

const failures = [];
const fail = (msg) => { if (failures.length < 50) failures.push(msg); };

if (!Array.isArray(quotes)) fail('quotes.json 不是数组');
try {
  const syncSrc = fs.readFileSync(SYNC_QUOTES_PATH, 'utf8');
  const g = {};
  new Function('globalThis', 'window', syncSrc)(g, g);
  if (!Array.isArray(g.AiHomeQuotesData)) fail('quotes-sync.js 未挂载 AiHomeQuotesData 数组');
  else if (JSON.stringify(g.AiHomeQuotesData) !== JSON.stringify(quotes)) fail('quotes-sync.js 与 quotes.json 内嵌数据不一致');
} catch (error) {
  fail(`quotes-sync.js 无法解析：${error.message}`);
}
if (quotes.length < 300) fail(`语录总数不足 300：${quotes.length}`);

const seen = new Set();
const seenNormalized = new Map();
const nonBookFromAllowed = new Set(['自题联', '德尔斐神庙铭文']);
let blankAttribution = 0;
let attributed = 0;

for (let i = 0; i < quotes.length; i++) {
  const q = quotes[i];
  const label = `#${i + 1} ${q && q.hitokoto ? q.hitokoto.slice(0, 24) : ''}`;
  if (!q || typeof q !== 'object') { fail(`${label}: 条目非对象`); continue; }
  if (typeof q.hitokoto !== 'string' || typeof q.from !== 'string' || typeof q.creator !== 'string') {
    fail(`${label}: 缺少字符串字段 hitokoto/from/creator`);
    continue;
  }
  const text = q.hitokoto.trim();
  if (text !== q.hitokoto || !text) fail(`${label}: hitokoto 为空或含首尾空白`);
  if (text.length < 4 || text.length > 200) fail(`${label}: hitokoto 长度异常 (${text.length})`);
  if (!/[\u4e00-\u9fff]/.test(text)) fail(`${label}: hitokoto 不含中文`);
  if (/[\r\n\t<>]/.test(text)) fail(`${label}: hitokoto 含非法控制字符`);
  if (/https?:\/\//i.test(text)) fail(`${label}: hitokoto 含 URL`);
  if (seen.has(text)) fail(`${label}: hitokoto 重复`);
  seen.add(text);

  const norm = text.replace(/[\s，。！？、；：“”‘’「」『』《》（）,.!?;:'"()\-—…·]/g, '');
  if (seenNormalized.has(norm)) {
    fail(`${label}: 与 #${seenNormalized.get(norm) + 1} 去标点后重复`);
  } else {
    seenNormalized.set(norm, i);
  }

  if (q.from === '网络' || q.from === '佚名' || q.creator === '网络' || q.creator === '佚名' || q.creator === '网友') {
    fail(`${label}: 仍存在网络/佚名占位出处`);
  }
  if (q.from && !nonBookFromAllowed.has(q.from)) {
    if (!(q.from.startsWith('《') && q.from.endsWith('》'))) {
      fail(`${label}: from 书名格式异常: ${JSON.stringify(q.from)}`);
    }
    if (q.from.startsWith('《') && q.from.endsWith('》') && q.from.length < 3) {
      fail(`${label}: from 书名过短`);
    }
  }
  if (q.creator && /[\/、]/.test(q.creator)) {
    fail(`${label}: creator 中不应包含多作者分隔符: ${JSON.stringify(q.creator)}`);
  }
  if (!q.from && !q.creator) blankAttribution++;
  else attributed++;
}

// 关键出处配对断言（防止再次出现张冠李戴）
const expected = [
  ['四月天', { from: '《你是人间的四月天》', creator: '林徽因' }],
  ['生命是一袭华美的袍', { from: '《天才梦》', creator: '张爱玲' }],
  ['人的一生，都有一些说不出的秘密', { from: '', creator: '' }],
  ['知识就是力量', { from: '', creator: '弗朗西斯·培根' }],
  ['满地都是六便士', { from: '', creator: '' }],
  ['生命中曾经有过的所有灿烂', { from: '', creator: '' }],
  ['不忘初心，方得始终', { from: '', creator: '' }],
  ['追风赶月莫停留', { from: '', creator: '' }],
  ['眼睛为她下着雨', { from: '', creator: '' }],
  ['人的梦想是不会结束的', { from: '《海贼王》', creator: '马歇尔·D·蒂奇' }],
  ['大都好物不坚牢', { from: '《简简吟》', creator: '白居易' }],
  ['道虽迩，不行不至', { from: '《荀子·修身》', creator: '荀子' }],
  ['我这一生，尽是可耻之事', { from: '《人间失格》', creator: '太宰治' }],
];
for (const [needle, want] of expected) {
  const hits = quotes.filter((q) => q.hitokoto.includes(needle));
  if (!hits.length) { fail(`关键断言缺失语录：${needle}`); continue; }
  for (const q of hits) {
    if (q.from !== want.from || q.creator !== want.creator) {
      fail(`关键出处错配 [${needle}]: got ${JSON.stringify({ from: q.from, creator: q.creator })}, want ${JSON.stringify(want)}`);
    }
  }
}

// 黑名单：明确存在过的错配组合
const blacklist = [
  { text: '四月天', badFrom: '天才梦' },
  { text: '四月天', badCreator: '张爱玲' },
  { text: '知识就是力量', badFrom: '沉思录' },
  { text: '满地都是六便士', badFrom: '月亮与六便士' },
  { text: '我用尽了全力', badFrom: '月亮与六便士' },
  { text: '生命中曾经有过的所有灿烂', badFrom: '百年孤独' },
  { text: '不忘初心，方得始终', badFrom: '华严经' },
  { text: '眼睛为她下着雨', badFrom: '飞鸟集' },
  { text: '生而为人，我很抱歉', badFrom: '人间失格' },
];
for (const q of quotes) {
  for (const b of blacklist) {
    if (!q.hitokoto.includes(b.text)) continue;
    if (b.badFrom && q.from.includes(b.badFrom)) fail(`黑名单错配: ${b.text} -> ${q.from}`);
    if (b.badCreator && q.creator.includes(b.badCreator)) fail(`黑名单错配: ${b.text} -> ${q.creator}`);
  }
}

const result = {
  count: quotes.length,
  blank_attribution: blankAttribution,
  attributed,
  unique_hitokoto: seen.size,
  failures_count: failures.length,
  failures,
  status: failures.length === 0 ? 'PASS' : 'FAIL',
};
fs.writeFileSync(path.join(SCRIPT_DIR, 'quotes-audit.json'), JSON.stringify(result, null, 2), 'utf8');
console.log(JSON.stringify(result, null, 2));
process.exit(failures.length === 0 ? 0 : 1);
