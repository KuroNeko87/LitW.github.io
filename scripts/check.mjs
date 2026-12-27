// Checks the built site and its data. Run after `npm run build`. Ends with an error if anything is wrong, so nothing broken is published.
import fs from 'node:fs'; import path from 'node:path'; import { createHash } from 'node:crypto';
const BASE = '/LitW.github.io', bad = [], say = (kind, what) => bad.push(`${kind}: ${what}`), read = (f) => fs.readFileSync(f, 'utf8'), json = (f) => JSON.parse(read(f));
const walk = (d) => fs.readdirSync(d, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? walk(path.join(d, e.name)) : [path.join(d, e.name)]));
const twice = (l) => [...new Set(l.filter((x, i) => l.indexOf(x) !== i))];

// ---- data
const tables = Object.fromEntries(fs.readdirSync('public/data').filter((f) => f !== 'coverage.json').map((f) => [f.slice(0, -5), json(`public/data/${f}`)]));
const col = (t, k) => { const i = tables[t].columns.findIndex((c) => c.key === k); return tables[t].rows.map((r) => r[i]); };
for (const [n, t] of Object.entries(tables)) {
  if (!t.rows.length) say('empty table', n);
  const key = n === 'finds' ? t.rows.map((r) => JSON.stringify(r)) : t.columns.some((c) => c.key === 'id') ? col(n, 'id') : col(n, 'name');
  for (const d of twice(key)) say('duplicate', `${n}: ${d}`);
  t.rows.forEach((r) => { if (!r[0]) say('no name', `${n}: ${r.at(-1)}`); if (r.length !== t.columns.length) say('row of wrong length', `${n}: ${r[0]}`); });
  if (t.columns.some((c) => c.key === 'edition') && col(n, 'edition').some((e) => !['Both', 'Rewilded', 'Adventure'].includes(e))) say('missing edition', n);
}
for (const t of ['gear', 'foods', 'prices', 'clothing', 'fish', 'crops', 'monsters', 'biomes', 'structures']) for (const i of col(t, 'id')) if (!/^#?[a-z0-9_.-]+:[a-z0-9_./-]+$/.test(i)) say('invalid id', `${t}: ${i}`);
const mods = json('src/generated/mods.json'), ids = new Set(mods.map((m) => m.id)), meta = json('src/generated/meta.json'), known = new Set([...ids, 'minecraft']);
for (const m of mods) { for (const k of ['name', 'version', 'category', 'summary']) if (!m[k]) say('missing metadata', `${m.id}: ${k}`); if (!m.editions.length) say('missing edition', m.id); if (m.summary?.length < 15) say('thin description', m.id); }
for (const l of read('data/mods.txt').split('\n').filter((x) => x.trim() && x[0] !== '#')) if (!ids.has(l.split('|')[0].trim())) say('line without a mod', l.split('|')[0].trim());
const integ = json('data/integrations.json'), conf = json('data/configuration.json');
for (const d of twice(integ.map((x) => x.id))) say('duplicate', `integration ${d}`);
for (const x of integ) { for (const k of ['name', 'area', 'before', 'now', 'effect', 'status']) if (!x[k]) say('missing field', `integration ${x.id}: ${k}`); if (!x.editions?.length) say('missing edition', `integration ${x.id}`); for (const m of x.mods) if (!known.has(m)) say('unknown mod', `integration ${x.id}: ${m}`); if (!['Tested in the game', 'Checked outside the game', 'Awaiting the game test', 'Tested, corrected since'].includes(x.status)) say('unknown status', x.id); }
for (const x of conf) { if (!known.has(x.mod)) say('unknown mod', `setting ${x.setting}: ${x.mod}`); if (!x.editions?.length || !x.why || !x.impact || !x.needs) say('missing field', `setting ${x.setting}`); }
for (const [f, h] of Object.entries(meta.inputs)) if (createHash('sha256').update(read(`data/${f}`).replaceAll('\r\n', '\n')).digest('hex') !== h) say('outdated', `data/${f} was changed after the last "npm run generate"`);
for (const a of json('public/data/coverage.json').areas) if (a.documented < a.total && a.kind.startsWith('by hand')) say('undocumented', `${a.name}: ${a.missing.join(', ')}`);

// ---- pages
const files = walk('dist'), pages = files.filter((f) => f.endsWith('.html')), anchors = new Map(), clean = (s) => s.replaceAll('&amp;', '&').replaceAll('&#38;', '&').replaceAll('&#x26;', '&');
const anchorsOf = (f) => { if (!anchors.has(f)) anchors.set(f, new Set([...read(f).matchAll(/\sid="([^"]+)"/g)].map((m) => clean(m[1])))); return anchors.get(f); };
let links = 0; const outside = new Set();
for (const p of pages) {
  const html = read(p), title = html.match(/<title>([^<]*)/)?.[1]; if (!title?.trim()) say('no title', p);
  if ((html.match(/<h1[\s>]/g) ?? []).length !== 1) say('not exactly one h1', p);
  for (const [t] of html.matchAll(/<img\s[^>]*>/g)) if (!/\salt[=\s>]/.test(t)) say('picture without alt', `${p}: ${t.slice(0, 90)}`);
  for (const [, u0] of html.matchAll(/<(?:a|link|script|img|source|ref-table)\s[^>]*?(?:href|src|data-src)="([^"]*)"/g)) {
    const u = clean(u0); if (/^(https?:|mailto:|data:)/.test(u)) { if (!u.startsWith('https://kuroneko87.github.io')) outside.add(u); continue; } links++;
    let [q, hash] = u.split('#'), [where, query] = q.split('?');
    if (where && !where.startsWith(BASE + '/')) { say('link without base', `${p}: ${u}`); continue; }
    let f = where ? path.join('dist', decodeURIComponent(where.slice(BASE.length))) : p; if (where.endsWith('/')) f = path.join(f, 'index.html');
    if (!fs.existsSync(f) || fs.statSync(f).isDirectory()) { say('broken link', `${p}: ${u}`); continue; }
    if (hash && f.endsWith('.html') && !anchorsOf(f).has(decodeURIComponent(hash))) say('broken anchor', `${p}: ${u}`);
    if (query && /^\/mods\/$/.test(where.slice(BASE.length))) for (const [k, v] of new URLSearchParams(query)) if (k !== 'q' && !col('mods', k).flat().includes(v)) say('filter without a match', `${p}: ${u}`);
  }
}
// ---- nothing private
const PRIVATE = [/\b[A-Z]:\\{1,2}\w/, /\/home\/\w+\/|\/mnt\/|\/Users\/\w+/, /gh[pousr]_\w{20}|github_pat_|BEGIN [A-Z ]*PRIVATE KEY|AKIA[0-9A-Z]{16}/, /\b[\w.+-]+@(?!(?:latest|\d))[\w-]+\.(?:com|org|net|de|io)\b/];
const own = ['src', 'data', 'public', 'scripts', '.github'].filter((d) => fs.existsSync(d)).flatMap(walk).concat('README.md', 'CONTRIBUTING.md', 'LICENSE.md').filter((f) => fs.existsSync(f) && !/check\.mjs$|\.(png|webp)$/.test(f));
for (const f of [...own, ...files.filter((x) => /\.(html|json|js|css|xml)$/.test(x) && !x.includes('pagefind'))]) for (const r of f.includes('_astro') ? PRIVATE.slice(0, 3) : PRIVATE) { const m = read(f).match(r); if (m) say('private detail', `${f}: ${m[0]}`); }
for (const f of [...own, ...files]) if (/\.(jar|nbt|zip|java|class|toml|log|dat|mca)$/.test(f)) say('file that does not belong here', f);

const n = pages.length; console.log(`${n} pages, ${links} internal links, ${outside.size} outside addresses, ${Object.values(tables).reduce((a, t) => a + t.rows.length, 0)} table rows`);
if (bad.length) { console.error(bad.slice(0, 80).join('\n') + (bad.length > 80 ? `\n… and ${bad.length - 80} more` : '')); process.exit(1); } console.log('No faults found.');
