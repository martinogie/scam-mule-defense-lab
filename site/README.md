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

The map shows the full-size simulated bank (865,278 accounts on the map). Built from a written run,
without running the simulated days again (docs/runbooks/realtime.md, section 7):

```bash
uv run python -m streaming.mapfeed nodes data/sim/full-seed20261129-24m --on-pc
uv run python -m streaming.mapfeed day data/sim/full-seed20261129-24m --decisions data/stream/full-m01-03/decisions
```

`nodes` writes `meta.json`, `nodes.json` (each point's kind and home city), `people.json` (fake names
and details, fetched only when a visitor points at an account) and `metros.json`; `day` writes
`events.json`, every payment of the busiest scam day of months 1-3 with the live model's decision.
The map outline `site/map/data/states-10m.json` is the public `us-atlas` file (US Census boundaries),
downloaded once by hand. Then serve the folder on this machine only:

```bash
uv run python -m http.server 8765 --bind 127.0.0.1 --directory site
```

and open http://127.0.0.1:8765/ (the map at `/map/`). With the live feed running (runbook section 7)
the map follows the stream live; without it, or with `/map/?day`, it plays the recorded day.
`scamsim.viz --size dev` still writes the older one-day files (dev size), which the page also reads.

## Before publishing (Phase 10, needs approval)

- The map loads d3, topojson-client and the fonts from outside CDNs. The portfolio sites serve
  everything themselves ("no requests to other sites"), so these must be bundled (new libraries need
  approval) and the page built the same way as the other project sites (Astro, base path `/scam-mule`,
  served at `finance.martinsogiekpolor.com/scam-mule`).
- Add page tests like the portfolio's (no console errors, no outside requests, no cookies, phone width).
- The live feed (`mapfeed`) is published on 127.0.0.1 only. Putting it on the internet is a separate
  decision: HTTPS through Cloudflare, rate limits, a port scan showing nothing else reachable.
- The data files are large at full size (nodes 4.4 MB, people 13 MB, a recorded day 9.5 MB before
  compression): a public page should ship a smaller cut.
