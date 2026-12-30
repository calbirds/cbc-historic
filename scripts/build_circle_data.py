#!/usr/bin/env python3
"""Build public/data/ from Audubon's full CBC data release (see docs/data.md).

Usage: python3 scripts/build_circle_data.py RELEASE.zip [--circles circles.json]

Writes one JSON file per circle on Audubon's circle map, plus public/data/index.json.
Circles with a seed database in public/seed/ are skipped: the site uses the seed for those.
Standard library only; takes about a minute.
"""
import argparse
import collections
import csv
import io
import json
import re
import shutil
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'public' / 'data'
SEED = ROOT / 'public' / 'seed'
CIRCLES_URL = ('https://services1.arcgis.com/lDFzr3JyGEn5Eymu/arcgis/rest/services/CBC_126/FeatureServer/0/query'
               '?where=1%3D1&outFields=Abbrev,Name&returnGeometry=false&f=json&resultRecordCount=2000&resultOffset=')
WEATHER = ('am_cloud', 'pm_cloud', 'am_rain_cond_names', 'pm_rain_cond_names', 'am_snow_cond_names', 'pm_snow_cond_names')


def map_circles(path):
    """{code: name} of the circles on Audubon's map, from the live layer or a saved copy."""
    if path:
        return json.loads(Path(path).read_text())
    out, offset = {}, 0
    while True:
        with urllib.request.urlopen(CIRCLES_URL + str(offset), timeout=60) as r:
            feats = json.load(r)['features']
        for f in feats:
            a = f['attributes']
            if (a['Abbrev'] or '').strip():
                out[a['Abbrev'].strip()] = (a['Name'] or '').strip()
        offset += len(feats)
        if len(feats) < 2000:
            return out


def rows(z, part):
    name = next(n for n in z.namelist() if n.endswith(f'_CBC_{part}_Report.csv'))
    with z.open(name) as f:
        r = csv.reader(io.TextIOWrapper(f, encoding='utf-8-sig', newline=''))
        yield next(r)
        yield from r


def dicts(z, part):
    it = rows(z, part)
    head = next(it)
    for r in it:
        yield dict(zip(head, r))


def number(v):
    f = round(float(v), 2)
    return int(f) if f == int(f) else f


def iso(d):
    m = re.match(r'(\d+)/(\d+)/(\d{4})', d)
    return f'{m[3]}-{int(m[1]):02d}-{int(m[2]):02d}' if m else ''


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('zip')
    ap.add_argument('--circles', help='saved {code: name} JSON instead of the live circle layer')
    ap.add_argument('--check', metavar='DIR', help='write only the seed circles to DIR, for scripts/check_circle_data.mjs')
    args = ap.parse_args()
    out = Path(args.check) if args.check else OUT

    circles = map_circles(args.circles)
    seeds = {p.stem for p in SEED.glob('*.sqlite')}
    wanted = set(circles) & seeds if args.check else set(circles) - seeds
    z = zipfile.ZipFile(args.zip)

    species = collections.defaultdict(lambda: collections.defaultdict(dict))
    dates = collections.defaultdict(lambda: collections.defaultdict(set))
    place = {}
    it = rows(z, 'Circle_Species')
    col = {c: i for i, c in enumerate(next(it))}
    ia, iy, inm, iv, idt, ila, ilo = (col[c] for c in
                                      ('abbrev', 'count_yr', 'com_name', 'how_many', 'cnt_dt', 'latitude', 'longitude'))
    for r in it:
        code = r[ia]
        if code not in wanted:
            continue
        y = int(r[iy])
        species[code][r[inm]].setdefault(y, set()).add(int(r[iv]))
        dates[code][y].add(r[idt])
        if y >= place.get(code, (0,))[0]:
            place[code] = (y, round(float(r[ila]), 6), round(float(r[ilo]), 6))

    hours = collections.defaultdict(float)
    for d in dicts(z, 'Effort_Many_Types'):
        if d['abbrev'] in wanted and d['hours']:
            hours[d['abbrev'], int(d['count_yr'])] += float(d['hours'])

    people = collections.defaultdict(set)
    for d in dicts(z, 'Effort_Summary'):
        if d['abbrev'] in wanted and d['field_counters']:
            people[d['abbrev'], int(d['count_yr'])].add(int(d['field_counters']))

    weather = {}
    for d in dicts(z, 'Weather'):
        if d['abbrev'] in wanted:
            weather[d['abbrev'], int(d['count_yr'])] = [d[k].strip().replace(',', ', ') for k in WEATHER]

    if not args.check:
        shutil.rmtree(OUT / 'circles', ignore_errors=True)
    (out / 'circles').mkdir(parents=True, exist_ok=True)
    last = max(y for m in dates.values() for y in m)
    n_conflict = 0
    for code in sorted(species):
        ys = sorted(dates[code])
        conflicts = []
        table = {}
        for name in sorted(species[code]):
            line = []
            for y in ys:
                v = species[code][name].get(y)
                if v and len(v) > 1:
                    conflicts.append([name, y])
                    v = None
                line.append(next(iter(v)) if v else None)
            table[name] = line
        n_conflict += len(conflicts)
        counts = []
        for y in ys:
            k = (code, y)
            p = people.get(k, set())
            counts.append([y, sorted(filter(None, map(iso, dates[code][y]))),
                           number(hours[k]) or None,
                           (next(iter(p)) or None) if len(p) == 1 else None,
                           weather.get(k)])
        _, lat, lon = place[code]
        doc = {'code': code, 'name': circles[code], 'lat': lat, 'lon': lon,
               'counts': counts, 'species': table, 'conflicts': conflicts}
        (out / 'circles' / f'{code}.json').write_text(
            json.dumps(doc, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')

    index = {'source': 'National Audubon Society, full Christmas Bird Count data release',
             'release': re.match(r'\d{8}', Path(args.zip).name)[0], 'lastCount': last,
             'circles': sorted(species), 'noData': sorted(wanted - set(species))}
    (out / 'index.json').write_text(json.dumps(index, separators=(',', ':')) + '\n')
    print(f'{len(species)} circle files, {len(index["noData"])} map circles without data, '
          f'{n_conflict} conflicting counts left blank, last count {last}')


if __name__ == '__main__':
    main()
