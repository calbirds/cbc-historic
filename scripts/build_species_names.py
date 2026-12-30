#!/usr/bin/env python3
"""Build public/data/species_names.json: every species name in the count record, with its place in the
current eBird taxonomy and, where it is certain, its current eBird name (see docs/data.md).

Usage: python3 scripts/build_species_names.py TAXONOMY.json RELEASE.zip [--review names.csv]

TAXONOMY.json is https://api.ebird.org/v2/ref/taxonomy/ebird?fmt=json; RELEASE.zip is Audubon's release,
used for the scientific names. Stops if a name has no place in the taxonomy. Counts are never touched.
"""
import argparse
import collections
import csv
import io
import json
import re
import sqlite3
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'public' / 'data'

# Certain names that spelling and scientific name do not give, or give wrong because the species was split.
NAMES = {
    'Herring Gull': 'American/European Herring Gull', 'Marsh Wren': 'Western/Eastern Marsh Wren',
    'House Wren': 'Northern/Southern House Wren', 'Willet': 'Saltmarsh/Prairie Willet',
    'Western Scrub-Jay': "California/Woodhouse's Scrub-Jay", 'Mew Gull': 'Common/Short-billed Gull',
    'Yellow Warbler': 'Northern/Mangrove Yellow Warbler', 'Whimbrel': 'Hudsonian/Eurasian Whimbrel',
    'Warbling Vireo': 'Eastern/Western Warbling Vireo', 'Barn Owl': 'American Barn Owl',
    'Barn Owl (American)': 'American Barn Owl (American)', 'Barn Owl (Galapagos)': 'American Barn Owl (Galapagos)',
    'Cattle Egret': 'Western Cattle-Egret', 'Cattle Egret (Western)': 'Western Cattle-Egret',
    'Northern Goshawk': 'American Goshawk', 'Northern Goshawk (American)': 'American Goshawk',
    "Thayer's Gull": "Iceland Gull (Thayer's)", 'Common Redpoll': 'Redpoll (Common)', 'Hoary Redpoll': 'Redpoll (Hoary)',
    'Common Redpoll (rostrata)': 'Redpoll (rostrata)', 'Hoary Redpoll (hornemanni)': 'Redpoll (hornemanni)',
    'Hoary Redpoll (exilipes)': 'Redpoll (exilipes)', 'Common/Hoary Redpoll': 'Redpoll (Common/Hoary)',
    'Common x Hoary Redpoll (hybrid)': 'Redpoll (Common x Hoary)', 'redpoll sp.': 'Redpoll',
    'Herring Gull (American)': 'American Herring Gull', 'Mew Gull (American)': 'Short-billed Gull',
    'Whimbrel (American)': 'Hudsonian Whimbrel', 'Whimbrel (European)': 'Eurasian Whimbrel (European)',
    'Willet (Western)': 'Prairie Willet', 'Willet (Eastern)': 'Saltmarsh Willet',
    "Western Scrub-Jay (Woodhouse's)": "Woodhouse's Scrub-Jay", 'Western Scrub-Jay (Coastal)': 'California Scrub-Jay',
    'Yellow Warbler (Northern)': 'Northern Yellow Warbler', 'Yellow Warbler (Mangrove)': 'Mangrove Yellow Warbler',
    'Yellow Warbler (Golden)': 'Mangrove Yellow Warbler',
    'Pacific-slope Flycatcher': 'Western Flycatcher (Pacific-slope)', 'Cordilleran Flycatcher': 'Western Flycatcher (Cordilleran)',
    'Pacific-slope/Cordilleran Flycatcher (Western Flycatcher)': 'Western Flycatcher',
    "Le Conte's Sparrow": "LeConte's Sparrow", 'Accipiter sp.': 'Accipitrine hawk sp. (former Accipiter sp.)',
    'sparrow sp.': 'new world sparrow sp.', "Cooper's Hawk/Northern Goshawk": "Cooper's Hawk/American Goshawk",
    'Puerto Rican Screech-Owl': 'Puerto Rican Owl',
    'Herring x Glaucous Gull (hybrid)': None, 'Herring x Great Black-backed Gull (hybrid)': None,
    'Herring x Lesser Black-backed Gull (hybrid)': None, 'Bananaquit (Caribbean)': None,
    'Marsh Wren (palustris Group)': 'Eastern Marsh Wren', 'Sedge Wren (Grass)': None,
}
# Split species: the one name that fits a circle by where it is, as boxes of west, south, east, north; first match
# counts. Outside the boxes both species are possible in the count season and the combined name above stays.
LOCAL = {
    'Herring Gull': [('American Herring Gull', -180, -60, -30, 90)],
    'Whimbrel': [('Hudsonian Whimbrel', -135, -60, -30, 90), ('Eurasian Whimbrel', 100, -60, 180, 90)],
    'Mew Gull': [('Short-billed Gull', -180, 25, -100, 90)],
    'Willet': [('Prairie Willet', -135, 25, -60, 90)],
    'Marsh Wren': [('Western Marsh Wren', -135, 15, -104, 90), ('Eastern Marsh Wren', -96, 24, -50, 90)],
    'House Wren': [('Northern House Wren', -135, 23, -50, 90), ('Southern House Wren', -92, -60, -62, 12)],
    'Yellow Warbler': [('Northern Yellow Warbler', -170, 28, -50, 90)],
    'Warbling Vireo': [('Western Warbling Vireo', -135, 30, -105, 90), ('Eastern Warbling Vireo', -95, 25, -50, 90)],
    'Western Scrub-Jay': [
        ("Woodhouse's Scrub-Jay", -116.4, 35.5, -114.8, 42), ('California Scrub-Jay', -118.9, 36.5, -118.6, 37),
        ('California Scrub-Jay', -130, 32.5, -118.9, 50), ('California Scrub-Jay', -118.9, 32.5, -116, 36.5),
        ('California Scrub-Jay', -118.9, 45, -116, 50), ('California Scrub-Jay', -118, 27, -113, 32.5),
        ('California Scrub-Jay', -115, 22.5, -109.4, 27),
        ("Woodhouse's Scrub-Jay", -114.8, 32.5, -90, 50),
        ("Woodhouse's Scrub-Jay", -113, 31, -109, 32.5), ("Woodhouse's Scrub-Jay", -109, 15, -90, 32.5)],
}
# Species whose only change is the English name. Every other species found by scientific name keeps the
# record's name, because the old name also covered birds that are now another species.
RENAMED = {
    'Gray Jay', "McCown's Longspur", "Le Conte's Thrasher", 'Japanese White-eye', 'Sky Lark', "Passerini's Tanager",
    "Erckel's Francolin", 'Blue-throated Hummingbird', 'Micronesian Scrubfowl', 'Cape Petrel', 'Great Crested Tern',
}
RENAMED_ENDS = (('Parrot', 'Amazon'), ('Redstart', 'Whitestart'))
# Place in the list for names whose first species has no match of its own.
PLACE = {
    "Wilson's/Common Snipe": "Wilson's Snipe", 'cormorant sp.': 'Double-crested Cormorant', 'Northwestern Crow': 'American Crow',
    'kinglet sp.': 'Golden-crowned Kinglet', 'Picoides sp.': 'Downy Woodpecker', 'Ammodramus sp.': 'Grasshopper Sparrow',
    'Carduelis sp.': 'Pine Siskin', 'Sedge/Marsh Wren': 'Sedge Wren', 'Orange-bellied Trogon': 'Collared Trogon',
    'Colombian Screech-Owl': 'Rufescent Screech-Owl',
    'Caribbean Coot': 'American Coot', "Cherrie's Tanager": 'Scarlet-rumped Tanager',
    'Yellow-thighed Finch': 'Yellow-thighed Brushfinch', "Thayer's/Iceland Gull": 'Iceland Gull',
    "Thayer's x Iceland Gull (hybrid)": 'Iceland Gull', 'Caqueta Seedeater': "Morelet's Seedeater",
    'Scale-breasted Woodpecker': 'Variable Woodpecker', 'San Isidro Owl (undescribed form)': 'Black-banded Owl',
    'Brown-backed Antwren': 'Rufous-backed Stipplethroat', 'Crested/Southern Caracara': 'Crested Caracara',
    'Yellow-green Chlorospingus': 'Yellow-green Tanager', 'gallinule/moorhen/coot sp.': 'American Coot',
    'Alto Pisones Tapaculo (undescribed form)': 'Nariño Tapaculo', 'francolin sp.': "Erckel's Spurfowl",
}


def spelled(s):
    return re.sub(r'[\s-]+', ' ', s.lower())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('taxonomy')
    ap.add_argument('release')
    ap.add_argument('--review', help='also write a CSV of every name that is not a current eBird name')
    args = ap.parse_args()

    taxa = json.loads(Path(args.taxonomy).read_text())
    by_name = {t['comName']: t for t in taxa}
    by_sci = {t['sciName']: t for t in taxa}
    by_spelling = {spelled(t['comName']): t for t in taxa}

    records = collections.Counter()
    for f in (DATA / 'circles').glob('*.json'):
        for name, line in json.loads(f.read_text())['species'].items():
            records[name] += sum(1 for v in line if v)
    for f in (ROOT / 'public' / 'seed').glob('*.sqlite'):
        db = sqlite3.connect(f'file:{f}?mode=ro', uri=True)
        for r in json.loads(db.execute("select value from kv where key='species'").fetchone()[0]):
            name = re.sub(r'\s*\[[^\]]*\]\s*', ' ', r['Species']).strip()
            records[name] += sum(1 for k, v in r.items() if k != 'Species' and str(v).strip().isdigit() and int(v))

    sci = {}
    z = zipfile.ZipFile(args.release)
    with z.open(next(n for n in z.namelist() if n.endswith('_Circle_Species_Report.csv'))) as f:
        for r in csv.DictReader(io.TextIOWrapper(f, encoding='utf-8-sig', newline='')):
            sci[r['com_name']] = r['sci_name']

    loose = []

    def current(name):
        """The current eBird taxon, only where it is certain."""
        if name in by_name:
            return by_name[name], 'same'
        if name in NAMES:
            return (by_name[NAMES[name]], 'renamed') if NAMES[name] else (None, '')
        if spelled(name) in by_spelling:
            return by_spelling[spelled(name)], 'spelling'
        t = by_sci.get(sci.get(name))
        if t and (t['category'] != 'species' or name in RENAMED
                  or any(name.endswith(a) and t['comName'] == name[:-len(a)] + b for a, b in RENAMED_ENDS)):
            return t, 'renamed'
        return None, ''

    def place(name):
        if name in PLACE:
            return by_name[PLACE[name]]
        t = current(name)[0] or by_sci.get(sci.get(name))
        if t:
            return t
        words = sci.get(name, '').replace('/', ' ').split()
        base = re.sub(r'\s*\([^)]*\)$', '', name)
        t = by_name.get(base) or by_sci.get(' '.join(words[:2])) or (place(base) if base != name else None)
        if t:
            return t
        same_epithet = [t for t in taxa if t['category'] == 'species' and len(words) > 1
                        and t['sciName'].split()[1][:-2] == words[1][:-2]
                        and set(spelled(t['comName']).split()) & set(re.split(r'[ /]', spelled(base)))]
        if len(same_epithet) == 1:
            loose.append((name, same_epithet[0]['comName']))
            return same_epithet[0]
        genus = [t for t in taxa if words and t['sciName'].split()[0] == words[0]]
        if genus and (len(words) < 2 or words[1].startswith('sp')):
            loose.append((name, genus[-1]['comName']))
            return genus[-1]
        return None

    wrong = [n for rules in LOCAL.values() for n, *_ in rules if n not in by_name]
    if wrong:
        raise SystemExit(f'not current eBird names: {wrong}')

    out, review, lost = {}, [], []
    for name in sorted(records):
        t, how = current(name)
        p = place(name)
        if not p:
            lost.append((records[name], name, sci.get(name)))
            continue
        out[name] = [int(p['taxonOrder'])] + ([t['comName']] if t and t['comName'] != name else [])
        if how != 'same':
            review.append([name, t['comName'] if t else '', how or 'kept', p['comName'], records[name], sci.get(name, '')])
    if lost:
        raise SystemExit(f'{len(lost)} names without a place, add to PLACE: {sorted(lost, reverse=True)}')
    (DATA / 'species_names.json').write_text(json.dumps(
        {'source': 'eBird taxonomy 2026', 'names': out,
         'local': {k: [[n, by_name[n]['taxonOrder'], *box] for n, *box in v] for k, v in LOCAL.items()}}, ensure_ascii=False, separators=(',', ':')) + '\n')
    if args.review:
        with open(args.review, 'w', newline='') as f:
            w = csv.writer(f)
            w.writerow(['name in the count record', 'current eBird name', 'result', 'listed next to', 'counts', 'scientific name in the record'])
            w.writerows(sorted(review, key=lambda r: -r[4]))
    print('matched loosely, check these:', sorted(set(loose)))
    print(len(out), 'names;', dict(collections.Counter(r[2] for r in review)), 'the rest are current eBird names')


if __name__ == '__main__':
    main()
