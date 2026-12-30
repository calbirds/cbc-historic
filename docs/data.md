# The data behind CBC Historic

## Source

National Audubon Society, full Christmas Bird Count data release labelled 2025-02-05 (all countries, all years). It has four CSV files:

| File | Used for |
|---|---|
| Circle Species Report | Species counts, count dates, circle location |
| Effort Many Types Report | Hours |
| Effort Summary Report | Number of participants |
| Weather Report | Clouds, rain and snow |

The release itself is not in this repository (it unpacks to 1.3 GB). `public/data/` holds what the site needs from it.

Two things come from elsewhere: circle names and the list of circles come from Audubon's CBC map layer (`CBC_126`). CAPC, CARC and WAPT use the databases in `public/seed/`, made from Audubon's per-circle export while it was online; the winter 2025 count for CAPC was added from `data/CAPC_2025.tsv`.

## How the release is turned into circle files

1. **Circles.** Only circles on Audubon's current map are included.
2. **Years.** Audubon numbers its counts. Year = count number + 1899, so count 125 is winter 2024.
3. **Repeated records.** Some records appear more than once. If the numbers are the same, one is kept. If they differ, the count is left blank and listed as a conflict, and the site shows `?`. Nothing is added up or chosen.
4. **Hours.** The sum of all hours listed for that count.
5. **Participants.** The number of field observers. It is blank if the release has two different numbers for the same count.
6. **Zero hours or participants** are left blank: a count cannot run without either, so 0 means not recorded.
7. **Temperatures** are left out. The release has no unit, and mixes the two: the 2024 low for Putah Creek is given as 2.2, which is °C, while its earlier years are in °F.
8. **Species names** are Audubon's. The site makes one change when showing them: "Oak/Juniper Titmouse (Plain Titmouse)" is added to Oak Titmouse in circles that report Oak but not Juniper Titmouse.

## Species names and order

Audubon's names stay as they are on the page. `public/data/species_names.json` gives every name its place in the eBird taxonomy (2026) and, where it is certain, its current eBird name. The species download uses it:

| Choice | Names | Order |
|---|---|---|
| eBird taxonomy | Current eBird names, with the name in the count record in the second column | eBird |
| Audubon taxonomy | As in the count record | eBird, which Audubon uses too since the 127th count |
| Alphabetic | As in the count record | A to Z |

- **Splits.** If a species was split after the count, the old name covers more than one of today's species. It gets the one name that fits the circle's location: "Marsh Wren" is "Western Marsh Wren" in California and "Eastern Marsh Wren" on the Atlantic coast. The areas are in `LOCAL` in the script. Where both species can occur in the count season, eBird's combined name is used ("Western/Eastern Marsh Wren").
- **Not certain.** Without a certain current name, the record's name is kept and the row is listed next to its closest relative.
- **Counts** are never added up, divided or moved to another species.

Rebuild it once a year with the new eBird taxonomy, and after a new release from Audubon:

```
python3 scripts/build_species_names.py TAXONOMY.json RELEASE.zip --review names.csv
```

`names.csv` lists every name that is not a current eBird name, to check by eye.

## File format

`public/data/index.json` lists the circles with a file (`circles`), the map circles without data (`noData`), the release date and the last count number.

`public/data/circles/<CODE>.json`:

```json
{
  "code": "CASM",
  "name": "Sacramento",
  "lat": 38.600011,
  "lon": -121.550001,
  "counts": [
    [51, ["1950-12-31"], 48, 21, null]
  ],
  "species": { "Mallard": [120] },
  "conflicts": [["Mallard", 87]]
}
```

- `counts`: one entry per count, oldest first: count number, date or dates, hours, participants, and weather (morning and afternoon clouds, morning and afternoon rain, morning and afternoon snow). `null` means not in the release.
- `species`: one number per entry in `counts`, in the same order. `null` means not reported.
- `conflicts`: species name and count number where the release has different numbers.

The values above only illustrate the format.

## Checks

`scripts/check_circle_data.mjs` compares the result with Audubon's own export for CAPC, CARC and WAPT, for every year both have. All species counts, dates and hours match. All participant numbers match too, except CARC 2018, which is blank because the release has 0 where the export had 60.

## Rebuilding

With a new release from Audubon:

```
python3 scripts/build_circle_data.py RELEASE.zip
python3 scripts/build_circle_data.py RELEASE.zip --check /some/folder
node scripts/check_circle_data.mjs /some/folder
```

The first line rebuilds `public/data/`. The other two run the check. The build takes about a minute and needs only Python 3.
