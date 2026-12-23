# site/

The static website and, later, the live "try a payment" demo page (Phase 10). **A local draft only:
nothing here is published without the owner's approval.** Every figure on it comes from the
calibrated simulation.

| Path | What it is |
|---|---|
| `index.html` | The project page, in the portfolio's house style (martinsogiekpolor.com) |
| `map/index.html` | "A day in the bank": every account on a US map, every payment a spark; scam payments red, mule forwards pink |
| `design/` | The portfolio's released design system, **pinned unchanged** (`design-v1.0.1`, finance accent) by `portfolio-site/scripts/pin-design.mjs`. `node site/design/check-design.mjs` proves the copy is unedited |

## Build the map's data (not committed)

```bash
uv run python -m scamsim.viz --size dev --day 9 --out site/map/data
```

writes `meta.json`, `nodes.json`, `events.json` and `metros.json` (a simulated day, dev size). The
map outline `site/map/data/states-10m.json` is the public `us-atlas` file (US Census boundaries),
downloaded once by hand. Then serve the folder on this machine only:

```bash
uv run python -m http.server 8765 --bind 127.0.0.1 --directory site
```

and open http://127.0.0.1:8765/ (the map at `/map/`).

## Before publishing (Phase 10, needs approval)

- The map loads d3, topojson-client and the fonts from outside CDNs. The portfolio sites serve
  everything themselves ("no requests to other sites"), so these must be bundled (new libraries need
  approval) and the page built the same way as the other project sites (Astro, base path `/scam-mule`,
  served at `finance.martinsogiekpolor.com/scam-mule`).
- Add page tests like the portfolio's (no console errors, no outside requests, no cookies, phone width).
