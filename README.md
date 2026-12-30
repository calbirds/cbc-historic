# CBC Historic

The historical record of every Christmas Bird Count circle on Audubon's map: pick a circle and see its species counts, weather, effort and participation, with trend plots and CSV export.

**Live site: https://cbc-historic.calbirds.org**

The [Christmas Bird Count](https://www.audubon.org/community-science/christmas-bird-count) is the nation's longest-running community science bird project. It takes place every year between December 14 and January 5, in over 3,000 count circles. This tool is meant for count compilers and anyone curious about how their local count has changed.

## Using the site

1. Click a circle on the map, or search by name or code (for example `Putah` or `CAPC`).
2. The Species, Weather, Effort and Participation tables fill in. Click a species to plot it.
3. Use **Download** for the numbers of a table or plot as CSV (the species table in eBird, Audubon or alphabetic order), **Export plot** for the plot as an image (JPEG, PNG or SVG), and ⤢ to open it in its own window.

Circles you open are kept in your browser, so they load faster next time.

What the symbols mean:

| In the table | Meaning |
|---|---|
| `ND` | The circle has no count for that year |
| `0` | The count took place and the species was not reported |
| `?` | Audubon's data has different numbers for the same species and year, so none is shown |

A year is the winter in which the season starts: 2024 is the count of December 2024 to January 2025.

## Where the data comes from

The site used to request each circle from Audubon's Historical Results page. That page is offline, so the site now has its own copy, made from Audubon's **full Christmas Bird Count data release** (labelled 2025-02-05).

| | |
|---|---|
| Period | Count 1 (winter 1900) to count 125 (winter 2024) |
| Circles with data | 3,080 of the 3,138 on Audubon's map |
| Not included | Circles that are no longer on Audubon's map |

Known gaps:

- **Winter 2025 is missing**, except for Putah Creek (CAPC), which was added separately.
- **Temperatures are left out**, because the release gives them without saying °F or °C. Three circles still have them (CAPC, CARC and WAPT), from an earlier export that did include the unit.
- **58 circles have no data** in the release. The site says so when you click one.

The file format, the rules used and the checks are described in **[docs/data.md](docs/data.md)**.

## Development

Requires Node 20.

```
npm ci
npm run dev       # local site
npm run build     # production build in dist/
```

| Path | What it is |
|---|---|
| `src/main.js` | The app: map, tables, plots |
| `src/circle_data.js` | Turns a circle file into tables |
| `public/data/` | One JSON file per circle, plus `index.json` |
| `public/seed/` | Ready-made databases for CAPC, CARC and WAPT |
| `scripts/build_circle_data.py` | Builds `public/data/` from the Audubon release |
| `scripts/check_circle_data.mjs` | Compares the result with Audubon's own per-circle exports |
| `cloudflare-worker/` | The old Audubon proxy, kept for reference; the site no longer uses it |

The live site is hosted on Cloudflare Pages: run `npm run build`, then upload `dist/` to the Pages project. A push to GitHub does not publish anything.

## Credits

Bird count data: National Audubon Society, Christmas Bird Count, collected by many thousands of volunteers since 1900. Circle locations: Audubon's CBC map layer.

© 2026 Bart Wickel / [CalBirds](https://calbirds.org/). If you find this tool useful, you can support it:

<a href="https://buymeacoffee.com/bartg">
	<img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me a Coffee" width="180" />
</a>
