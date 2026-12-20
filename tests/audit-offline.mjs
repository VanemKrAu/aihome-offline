import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url));
const PROJECT_ROOT = path.resolve(SCRIPT_DIR, '..');
const ROOT = path.join(PROJECT_ROOT, 'extension');
const TEXT_EXT = new Set(['.html', '.css', '.js', '.json', '.svg', '.txt', '.md']);
const NAMESPACE_URLS = new Set([
  'http://www.w3.org/2000/svg',
  'http://www.w3.org/1999/xlink',
  'http://www.w3.org/XML/1998/namespace',
]);
const REPO_URL = 'https://github.com/VanemKrAu/aihome-offline';

function walk(dir) {
  const out = [];
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) out.push(...walk(full));
    else out.push(full);
  }
  return out;
}

const files = walk(ROOT);
const enginesPath = path.join(ROOT, 'js', 'engines-sync.js');
const engineSearchUrls = new Set();
if (fs.existsSync(enginesPath)) {
  const src = fs.readFileSync(enginesPath, 'utf8');
  for (const m of src.matchAll(/searchUrl:\s*'([^']+)'/g)) engineSearchUrls.add(m[1]);
}
console.log('Search URL templates (only opened on explicit user submit):');
for (const u of engineSearchUrls) console.log('  -', u);

const hits = [];
const violations = [];
for (const file of files) {
  if (!TEXT_EXT.has(path.extname(file).toLowerCase())) continue;
  const rel = path.relative(ROOT, file).replace(/\\/g, '/');
  const text = fs.readFileSync(file, 'utf8');
  const lines = text.split(/\r?\n/);
  lines.forEach((line, idx) => {
    const matches = line.match(/https?:\/\/[^\s"'`<>)\]}]+/g);
    if (!matches) return;
    for (const raw of matches) {
      const url = raw.replace(/[.,;:]+$/, '');
      let allowed = false;
      let reason = '';
      if (NAMESPACE_URLS.has(url)) {
        allowed = true;
        reason = 'XML/SVG namespace identifier (no network request)';
      } else if (rel === 'js/engines-sync.js' && [...engineSearchUrls].some((tpl) => url.startsWith(tpl) || tpl.startsWith(url))) {
        allowed = true;
        reason = 'search engine navigation template (opened only on explicit submit)';
      } else if (rel === 'js/app.js' && (url === 'http://${v' || url === 'https://${v')) {
        allowed = true;
        reason = 'user-entered direct URL normalization (opened only on explicit submit)';
      } else if (rel === 'newtab.html' && url === REPO_URL) {
        allowed = true;
        reason = 'repository link anchor (opened only on explicit user click)';
      }
      const entry = { file: rel, line: idx + 1, url, allowed, reason };
      hits.push(entry);
      if (!allowed) violations.push(entry);
    }
  });
}

// Check network APIs in JS
const networkApis = [];
for (const file of files) {
  if (path.extname(file).toLowerCase() !== '.js') continue;
  const rel = path.relative(ROOT, file).replace(/\\/g, '/');
  const text = fs.readFileSync(file, 'utf8');
  for (const api of ['fetch(', 'XMLHttpRequest', 'WebSocket', 'sendBeacon', 'navigator.sendBeacon', 'EventSource', 'importScripts(']) {
    let pos = 0;
    while ((pos = text.indexOf(api, pos)) !== -1) {
      const line = text.slice(0, pos).split('\n').length;
      networkApis.push({ file: rel, line, api, snippet: text.slice(pos, pos + 90).replace(/\s+/g, ' ') });
      pos += api.length;
    }
  }
}

const manifest = JSON.parse(fs.readFileSync(path.join(ROOT, 'manifest.json'), 'utf8'));
const manifestCheck = {
  manifest_version: manifest.manifest_version,
  permissions: manifest.permissions,
  host_permissions: manifest.host_permissions ?? null,
  background: manifest.background ?? null,
  update_url: manifest.update_url ?? null,
  newtab: manifest.chrome_url_overrides && manifest.chrome_url_overrides.newtab,
  csp: manifest.content_security_policy && manifest.content_security_policy.extension_pages,
};

const result = {
  scanned_files: files.filter((f) => TEXT_EXT.has(path.extname(f).toLowerCase())).length,
  url_hits: hits,
  violations,
  network_apis: networkApis,
  manifest: manifestCheck,
  search_templates: [...engineSearchUrls],
  status: violations.length === 0 ? 'PASS' : 'FAIL',
};

fs.writeFileSync(path.join(SCRIPT_DIR, 'offline-audit.json'), JSON.stringify(result, null, 2), 'utf8');
console.log('\nScanned text files:', result.scanned_files);
console.log('URL hits:', hits.length, '| violations:', violations.length);
for (const h of hits) console.log(`  ${h.allowed ? 'ALLOW' : 'VIOLATION'} ${h.file}:${h.line} ${h.url}${h.reason ? ' (' + h.reason + ')' : ''}`);
console.log('\nNetwork API usages:');
for (const n of networkApis) console.log(`  ${n.file}:${n.line} ${n.api} -> ${n.snippet}`);
console.log('\nManifest check:', JSON.stringify(manifestCheck, null, 2));
console.log('\nSTATUS:', result.status);
process.exit(violations.length === 0 ? 0 : 1);
