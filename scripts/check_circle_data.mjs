// Compares circle files built from the full release with Audubon's own per-circle export (the seeds in public/seed/).
// Usage: python3 scripts/build_circle_data.py RELEASE.zip --check DIR && node scripts/check_circle_data.mjs DIR
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import initSqlJs from 'sql.js';
import { mergeSpeciesAliases } from '../src/csv_historical_results.js';
import { CONFLICT, tablesFromCircleData } from '../src/circle_data.js';

const require = createRequire(import.meta.url);
const SQL = await initSqlJs({ wasmBinary: fs.readFileSync(require.resolve('sql.js/dist/sql-wasm.wasm')) });
const dir = process.argv[2];
let failed = 0;

for (const code of ['CAPC', 'CARC', 'WAPT']) {
  const db = new SQL.Database(fs.readFileSync(new URL(`../public/seed/${code}.sqlite`, import.meta.url)));
  const seed = Object.fromEntries(db.exec('SELECT key, value FROM kv')[0].values.map(([k, v]) => [k, JSON.parse(v)]));
  const doc = JSON.parse(fs.readFileSync(path.join(dir, 'circles', `${code}.json`), 'utf8'));
  const built = tablesFromCircleData(doc);
  const last = Math.max(...built.years);
  const bad = [];
  const blank = [];
  const n = { species: 0, dates: 0, hours: 0, participants: 0 };

  const cells = (rows) => {
    const m = new Map();
    for (const r of mergeSpeciesAliases(rows)) {
      for (const [k, v] of Object.entries(r)) if (/^\d{4}$/.test(k) && +k <= last && v) m.set(`${r.Species}|${k}`, v);
    }
    return m;
  };
  const a = cells(seed.species);
  const b = cells(built.species);
  for (const k of new Set([...a.keys(), ...b.keys()])) {
    n.species += 1;
    if (a.get(k) !== b.get(k) && b.get(k) !== CONFLICT) bad.push([k, a.get(k), b.get(k)]);
  }
  const compare = (what, seedRows, rows, col) => {
    const byIdx = new Map(rows.map((r) => [r.CountIndex, r]));
    for (const r of seedRows) {
      if (r.Year > last || r[col] === null || r[col] === undefined) continue;
      n[what] += 1;
      const v = byIdx.get(r.CountIndex)?.[col];
      if (v === null) blank.push(`${what} ${r.Year}`);
      else if (typeof v === 'number' ? Math.abs(v - r[col]) > 0.051 : v !== r[col]) bad.push([what, r.CountIndex, r[col], v]);
    }
  };
  compare('dates', seed.meta, built.meta, 'CountDate');
  compare('hours', seed.effort, built.effort, 'NumHours');
  compare('participants', seed.participation, built.participation, 'NumParticipants');
  console.log(code, JSON.stringify(n), bad.length ? `DIFFERENCES ${JSON.stringify(bad.slice(0, 10))}` : 'all match', blank.length ? `(blank in the release: ${blank.join(', ')})` : '');
  failed += bad.length;
}
process.exit(failed ? 1 : 0);
