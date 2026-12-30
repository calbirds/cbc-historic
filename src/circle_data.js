// Turns one public/data/circles/<CODE>.json file (format: docs/data.md) into the tables the app shows.

export const CONFLICT = '?';

const WEATHER_COLUMNS = ['AMClouds', 'PMClouds', 'AMRain', 'PMRain', 'AMSnow', 'PMSnow'];

export const yearOfCount = (countIndex) => countIndex + 1899;

function usDate(iso) {
  const [y, m, d] = iso.split('-').map(Number);
  return `${m}/${d}/${y}`;
}

export function tablesFromCircleData(doc) {
  const base = doc.counts.map(([CountIndex, dates]) => ({
    Year: yearOfCount(CountIndex),
    CountDate: dates.map(usDate).join(', ') || null,
    CountIndex,
  }));
  const years = base.map((r) => r.Year);

  const conflicts = new Set(doc.conflicts.map(([name, idx]) => `${idx}|${name}`));
  const species = Object.entries(doc.species).map(([Species, values]) => {
    const row = { Species };
    doc.counts.forEach(([idx], i) => {
      if (conflicts.has(`${idx}|${Species}`)) row[String(years[i])] = CONFLICT;
      else if (values[i] !== null) row[String(years[i])] = values[i];
    });
    return row;
  });

  const newestFirst = (rows) => rows.reverse();
  return {
    countInfo: { CountName: doc.name, CountCode: doc.code, CountId: null, Lat: doc.lat, Lon: doc.lon },
    years,
    meta: base.map(({ Year, CountDate, CountIndex }) => ({ CountIndex, Year, CountDate })),
    species,
    effort: newestFirst(base.map((r, i) => ({ ...r, NumHours: doc.counts[i][2] }))),
    participation: newestFirst(base.map((r, i) => ({ ...r, NumParticipants: doc.counts[i][3] }))),
    weather: newestFirst(
      base.flatMap((r, i) => {
        const w = doc.counts[i][4];
        return w ? [{ ...r, ...Object.fromEntries(WEATHER_COLUMNS.map((c, j) => [c, w[j]])) }] : [];
      })
    ),
  };
}
