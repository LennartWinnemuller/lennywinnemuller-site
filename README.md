# lennartwinnemuller.com (formerly lennywinnemuller.com)

Static site for Lennart Winnemuller, hosted on Netlify. Netlify runs `python3 build.py` on every push and publishes `public/`.

Everything is editable in the editor at https://lennartwinnemuller.com/admin:

- **Market updates:** saved as Markdown in `content/updates/`.
- **Pages** (homepage, about, market updates page, program, site settings): saved as JSON in `content/pages/`. Field names must match `admin/config.yml`.
- **Forecast log:** `content/forecasts/log.json` is the single source for /forecasts/ (editor: Forecast log). The score is calculated by `build.py`. Every change on main is timestamped by `.github/workflows/forecast-timestamps.yml` (OpenTimestamps proofs in `static/forecasts/proofs/`, plus a Wayback Machine snapshot).
- **Portfolio log:** `content/portfolio/portfolio.json` feeds /portfolio/ (monthly time-weighted returns in %, position snapshots shown only once 30 days old, decisions). A decision is added on the day as `{id, date, sealed}`, with the fingerprint from `python3 tools/seal_decision.py decision.json`; the full text is added after 30 days and the build fails if it no longer matches.
- **Photos:** uploaded to `static/images/`, served at `/images/`.

Layout, shared header and footer and structured data live in `build.py`; the privacy policy in `pages/privacy.py`; styling in `styles.css`. The design is editorial: Newsreader (headlines, article text) and IBM Plex Sans, self-hosted from `static/fonts/` (OFL licensed), on a paper background with thin rules.

Local build: `python3 build.py` (no dependencies), then open `public/`.
