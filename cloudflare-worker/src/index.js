const UPSTREAM_ORIGIN = 'https://netapp.audubon.org';
const UPSTREAM_PATH = '/CBCObservation/Reports/HistoricalResultsByCount.aspx';

// The site itself, plus local dev (vite) on http://localhost / 127.0.0.1. Browsers always send Origin on these
// cross-origin calls, so a request without one (scripts, curl) is refused.
const ALLOWED_ORIGINS = new Set(['https://cbc-historic.calbirds.org', 'https://calbirds.github.io']);

function isAllowedOrigin(origin) {
  try {
    const u = new URL(origin);
    if (u.origin === origin && ALLOWED_ORIGINS.has(origin)) return true;
    if (u.protocol === 'http:' && (u.hostname === 'localhost' || u.hostname === '127.0.0.1')) return true;
    return false;
  } catch {
    return false;
  }
}

function getAllowedOrigin(request) {
  const origin = request.headers.get('Origin');
  if (!origin) return null;
  return isAllowedOrigin(origin) ? origin : null;
}

function corsHeaders(request) {
  const allowedOrigin = getAllowedOrigin(request);
  return {
    'Access-Control-Allow-Origin': allowedOrigin ?? 'null',
    'Access-Control-Allow-Methods': 'GET,HEAD,OPTIONS',
    'Access-Control-Allow-Headers': request.headers.get('Access-Control-Request-Headers') ?? 'Content-Type',
    'Access-Control-Max-Age': '86400',
    'Vary': 'Origin',
  };
}

function withCors(request, response) {
  const headers = new Headers();
  for (const k of ['Content-Type', 'Cache-Control', 'Content-Disposition', 'Content-Length']) {
    const v = response.headers.get(k);
    if (v) headers.set(k, v);
  }
  headers.set('X-Content-Type-Options', 'nosniff');
  const cors = corsHeaders(request);
  for (const [k, v] of Object.entries(cors)) headers.set(k, v);
  return new Response(response.body, {
    status: response.status,
    statusText: response.statusText,
    headers,
  });
}

function json(request, status, obj) {
  return withCors(
    request,
    new Response(JSON.stringify(obj), {
      status,
      headers: {
        'Content-Type': 'application/json; charset=utf-8',
        'Cache-Control': 'no-store',
      },
    })
  );
}

function cleanText(s) {
  return String(s ?? '').trim();
}

function parseIntSafe(s) {
  const n = parseInt(String(s ?? '').trim(), 10);
  return Number.isFinite(n) ? n : null;
}

export default {
  async fetch(request) {
    const url = new URL(request.url);

    const origin = request.headers.get('Origin');
    if (!origin) {
      return new Response('Origin required', { status: 403, headers: corsHeaders(request) });
    }
    if (!getAllowedOrigin(request)) {
      return new Response('Forbidden origin', { status: 403, headers: corsHeaders(request) });
    }

    if (request.method === 'OPTIONS') {
      return new Response(null, { status: 204, headers: corsHeaders(request) });
    }

    if (request.method !== 'GET' && request.method !== 'HEAD') {
      return new Response('Method not allowed', { status: 405, headers: corsHeaders(request) });
    }

    if (url.pathname !== '/cbc/circle') {
      return new Response('Not found', { status: 404, headers: corsHeaders(request) });
    }

    const abbrevRaw = cleanText(url.searchParams.get('abbrev'));
    const cid = parseIntSafe(url.searchParams.get('cid'));
    const sy = parseIntSafe(url.searchParams.get('sy')) ?? 1;
    const ey = parseIntSafe(url.searchParams.get('ey')) ?? 125;

    const abbrev = abbrevRaw.toUpperCase();
    if (!abbrev || !/^[A-Z0-9]{2,8}$/.test(abbrev)) {
      return json(request, 400, { error: 'Invalid abbrev' });
    }
    if (!Number.isFinite(cid) || cid <= 0) {
      return json(request, 400, { error: 'Invalid cid' });
    }
    if (!Number.isFinite(sy) || !Number.isFinite(ey) || sy < 1 || ey < sy || ey > 200) {
      return json(request, 400, { error: 'Invalid sy/ey' });
    }

    const upstreamUrl = new URL(UPSTREAM_ORIGIN);
    upstreamUrl.pathname = UPSTREAM_PATH;
    upstreamUrl.searchParams.set('rf', 'CSV');
    upstreamUrl.searchParams.set('cid', String(cid));
    upstreamUrl.searchParams.set('sy', String(sy));
    upstreamUrl.searchParams.set('ey', String(ey));
    upstreamUrl.searchParams.set('so', '0');
    upstreamUrl.searchParams.set('abbrev', abbrev);

    // one cache entry per request that reaches Audubon: normalised parameters only, so case or extra parameters
    // do not multiply entries
    const cache = caches.default;
    const keyUrl = new URL(url.origin + url.pathname);
    keyUrl.searchParams.set('abbrev', abbrev);
    keyUrl.searchParams.set('cid', String(cid));
    keyUrl.searchParams.set('sy', String(sy));
    keyUrl.searchParams.set('ey', String(ey));
    const cacheKey = new Request(keyUrl.toString(), { method: 'GET' });

    let cached = null;
    try {
      cached = await cache.match(cacheKey);
    } catch {
      cached = null;
    }

    if (cached) {
      return withCors(request, cached);
    }

    const upstreamRequest = new Request(upstreamUrl.toString(), {
      method: 'GET',
      headers: {
        'Accept': request.headers.get('Accept') ?? 'text/csv,*/*',
        'User-Agent': 'cbc-historic-cbc-proxy',
      },
      redirect: 'follow',
    });

    const upstreamResponse = await fetch(upstreamRequest);
    if (!upstreamResponse.ok) {
      return json(request, 502, { error: 'Upstream fetch failed', status: upstreamResponse.status });
    }

    // Audubon answers some errors with an HTML page and status 200: never cache or pass those on as CSV
    const body = await upstreamResponse.text();
    const type = upstreamResponse.headers.get('Content-Type') || '';
    if (/html/i.test(type) || /^\s*</.test(body.slice(0, 200))) {
      return json(request, 502, { error: 'Upstream returned a page, not CSV' });
    }

    const headers = new Headers();
    headers.set('Content-Type', 'text/csv; charset=utf-8');
    headers.set('Cache-Control', 'public, max-age=86400');
    headers.set('Content-Disposition', `inline; filename="${abbrev}.csv"`);

    const responseToCache = new Response(body, { status: 200, headers });

    try {
      await cache.put(cacheKey, responseToCache.clone());
    } catch {
    }

    const out = withCors(request, responseToCache);
    return request.method === 'HEAD' ? new Response(null, { status: out.status, headers: out.headers }) : out;
  },
};
