# Cloudflare Worker: CBC Historic CSV proxy

> **Retired.** Audubon's Historical Results page is offline, and the site no longer uses this proxy. It reads its own copy of the data instead: see [docs/data.md](../docs/data.md).

This is a minimal proxy for Audubon CBC [Historical Results By Count](https://netapp.audubon.org/CBCObservation/Reports/HistoricalResultsByCount.aspx) CSV exports.

It enables the GitHub Pages frontend to fetch a single circle’s CSV (CORS-safe) and ingest it into the browser’s local IndexedDB/sql.js database.

## Endpoint
- `GET /cbc/circle?abbrev=CAPC&cid=57023&sy=1&ey=125`

## CORS (tight)
This Worker only allows browser requests from:
- `https://*.github.io` (GitHub Pages)
- `http://localhost:*` and `http://127.0.0.1:*` (local dev)

Other origins are rejected with `403`.

## Deploy
From the repo root:

- `npm --prefix cloudflare-worker install`
- `npm --prefix cloudflare-worker run login`
- `npm --prefix cloudflare-worker run deploy`

Wrangler prints a URL like:
- https://cbc-historic-cbc-proxy.<your-subdomain>.workers.dev

## Frontend config
The frontend is now hardwired to a default proxy URL. If you deploy a different Worker, you must override the base URL used by the frontend.

Set `VITE_CBC_WORKER_BASE` to your Worker base URL (no trailing slash) at build time, or update `DEFAULT_CBC_WORKER_BASE_URL` in [src/main.js](src/main.js).

Example:
- `VITE_CBC_WORKER_BASE=https://cbc-historic-cbc-proxy.example.workers.dev`
