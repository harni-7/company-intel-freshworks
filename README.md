# Freshworks Company Intelligence Platform

An end-to-end company-intelligence project built for the **Stage-X Space Data Analyst assessment**.
It collects public data about **Freshworks Inc. (Nasdaq: FRSH)** using web scraping and public APIs,
extracts and categorises it with AI, verifies every AI output against its source, stores it in a
database, and presents it in an interactive website and dashboard.

- **Live website:** https://harni-7.github.io/company-intel-freshworks/
- **Source code:** https://github.com/harni-7/company-intel-freshworks
- **Dataset:** [`data/processed/`](data/processed) (SQLite, CSV, Excel, JSON)
- **Screenshots:** [`docs/screenshots/`](docs/screenshots)

![Dashboard](docs/screenshots/01_home.png)

## What's inside

| Requirement | Where |
|---|---|
| Task 1: Company research | `website/` Overview + Leadership + Network sections, `data/processed/csv/company.csv`, `people.csv` |
| Task 2: Scraping & automation | `scraper/` (3 collectors, 5 sources), `run_pipeline.py` |
| Task 3: AI integration | `processing/ai_enrich.py` (Claude, structured outputs), `processing/verify_ai.py` |
| Task 4: Database | `data/processed/freshworks_intel.db` (14 tables + 6 SQL views), CSV / Excel / JSON exports |
| Task 5: Dashboard | Charts, filters, search, clickable profiles, network graph, map ([screenshots](docs/screenshots)) |
| Task 6: Website | `website/` (static HTML/CSS/JS, responsive), deployed with GitHub Pages |
| Task 7: Deployment & docs | `.github/workflows/pages.yml`, this README, `docs/` |
| Power BI (optional) | `powerbi/` (CSV import set, theme, step-by-step build guide) |

## Architecture

```
            ┌──────────────────────── COLLECT (scraper/) ────────────────────────┐
freshworks.com/leadership ─┐                                                    │
freshworks.com/about ──────┼─ requests + BeautifulSoup + Next.js __NEXT_DATA__ ─┤
freshworks.com/contact ────┘                                                    │
Wikipedia API · Wikidata API · SEC EDGAR API · OpenStreetMap Nominatim ─────────┘
                                   │  data/raw/  (raw HTML/JSON archived + sources.jsonl log)
                                   ▼
 CLEAN (clean_people.py) ─► AI EXTRACT (ai_enrich.py, Claude) ─► VERIFY (verify_ai.py) ─► BUILD (build_dataset.py)
 dedupe, normalise           roles, functions, employers,          every AI fact must        SQLite · CSV · Excel · JSON
 flag stale bios             education, entities, summaries        appear in source text     conflicts + missing report
                                                                                              │
                                                                                              ▼
                                                     website/ (HTML + Chart.js + vis-network + Leaflet) → GitHub Pages
```

## Run it

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python run_pipeline.py              # scrape + APIs + clean + AI (from cache) + verify + build  (~90 s)
python run_pipeline.py --offline    # rebuild from the archived raw data, no network
python run_pipeline.py --live-ai    # re-run AI extraction against the Claude API (ant auth login or ANTHROPIC_API_KEY)
python tests/test_verify.py         # the AI verifier rejects invented facts

python -m http.server 8811 --directory website        # open http://localhost:8811
```

## 1. Scraping and automation

| Source | Method | What it gives |
|---|---|---|
| freshworks.com/company/leadership | `requests` + BeautifulSoup. The page is a Next.js app, so the scraper reads the CMS JSON embedded in `<script id="__NEXT_DATA__">` instead of the styled HTML | 17 leadership cards (name, title, group, photo), full bios, **LinkedIn URLs published on the official bios** |
| freshworks.com/company/about | BeautifulSoup HTML parsing + regex | Tagline, KPIs (74,000+ customers, 120+ countries), product catalogue, social links |
| freshworks.com/contact | `__NEXT_DATA__` JSON | 12 global offices with addresses and phone numbers |
| Wikipedia (MediaWiki API) | `action=parse` (infobox wikitext) + `prop=extracts` (plain text) | Founders, key people, financial snapshot, history text for AI extraction |
| Wikidata API | `wbgetentities` + label resolution | Structured claims (HQ, ISIN, website); shows which properties are missing |
| SEC EDGAR (`data.sec.gov`) | Submissions API + XBRL company-facts API | Legal name, CIK, SIC, filing history, IPO prospectus date, **7 years of audited financials** |
| OpenStreetMap Nominatim | Geocoding API (1 request/second, cached) | Latitude/longitude for every office |

Automation details: one shared HTTP session with a per-host rate limit, retries with exponential
backoff, an identifying User-Agent for the APIs, `robots.txt` checked (scraped pages are allowed),
every raw response archived in `data/raw/`, and every request logged to `data/raw/sources.jsonl`.
**LinkedIn was not scraped** (its terms prohibit it); LinkedIn URLs come from the company's own bios.

## 2. AI integration

`processing/ai_enrich.py` runs three structured-output tasks with **Claude Opus 5.5** (Anthropic SDK,
`messages.parse` with Pydantic schemas):

1. **Person profile** (20 calls): standard designation, C-suite acronym, role category, function,
   seniority tier, joining year, previous employers, education, outside board seats, 2-sentence summary.
2. **Web entities** (1 call): founders, former names, acquisitions (with year and value), investors
   (with type), comparable companies, and a dated event timeline from the unstructured Wikipedia article.
3. **Company profile** (1 call): short and long summary, business model, industry tags, product categorisation.

The system prompt tells the model to use only the text provided. Then `verify_ai.py` **mechanically
checks every AI-extracted fact**: each organisation, school, founder, investor and acquisition name
must appear in the source text, and every year or number in a summary must appear in the source.
Anything that fails is dropped. **Result: 199/199 facts verified.** `tests/test_verify.py` proves the
check rejects invented employers, schools and numbers.

Responses are cached in `data/ai_cache/` with the exact prompt, so the pipeline is reproducible and
re-runs cost nothing. No API key was available on the build machine, so the cached answers were
produced by Claude Opus 5.5 inside a Claude Code session using the identical prompts and schemas
(recorded in each cache file's `generated_via` field). `--live-ai` re-runs them through the API.

Deterministic (non-AI) processing: name normalisation and de-duplication (the CEO appears as both an
executive and a director → merged), stale-record detection (4 bios still in the page's CMS with no
visible card), cross-source conflict detection, and a missing-information report.

## 3. Database & dataset

`data/processed/freshworks_intel.db` (SQLite). Full schema in [docs/DATA_DICTIONARY.md](docs/DATA_DICTIONARY.md).

| Table | Rows | Content |
|---|---|---|
| company | 1 | Profile, identifiers, KPIs, AI summary |
| people | 21 | 16 current leaders + 4 unlisted bios + 1 co-founder (Wikipedia) |
| person_experience | 83 | Previous employers and outside board seats |
| person_education | 30 | Institution + degree |
| offices | 12 | Address, phone, region, lat/long, HQ flag |
| products | 11 | Product, AI category, audience, URL |
| financials | 7 | FY2019–FY2025 revenue, margins, growth |
| organisations | 85 | Investors, acquisitions, comparable companies, employers, boards |
| relationships | 117 | Network edges, each with its evidence source |
| timeline | 22 | Dated events with source |
| data_quality | 25 | Conflicts, stale records, missing fields, passed cross-checks |
| sources, kpis, social_links | | Provenance and supporting data |

SQL views: `v_leadership_by_category`, `v_leadership_by_function`, `v_offices_by_region`,
`v_shared_organisations`, `v_financial_trend`, `v_data_quality_summary`.

## 4. Dashboard & website

A single-page "intelligence console" (dark theme, inspired by the reference site's layout, not copied):
**Overview** (profile, quick facts, KPI tiles, products with category filter) · **Leadership**
(tiered hierarchy, search, group and function filters, profile pop-ups with LinkedIn, education, board
seats, data flags and sources, shareable links like `#person/tyler-sloat`) · **Analytics** (designation
mix, C-suite coverage, joining years, shared-organisation talent network, degrees, data completeness) ·
**Network** (interactive graph with layer toggles and a node detail panel) · **Locations** (map +
region/country charts + office cards) · **Financials** (KPIs, revenue, net income, margins) ·
**Timeline** (filterable) · **Data & Method** (pipeline, AI verification stats, sources, data-quality
log, downloads). There's also a global search across people, organisations, offices, products and events.

Charts use a colour palette validated for colour-vision deficiency and contrast on the dark surface.
Every chart has a hover tooltip and a "Table" view of its numbers.

**Tech:** Python (requests, BeautifulSoup, pandas, pydantic, anthropic SDK), SQLite, HTML/CSS/JavaScript,
Chart.js, vis-network, Leaflet + OpenStreetMap, Playwright (screenshots), GitHub Actions + GitHub Pages.

## 5. Challenges and how they were solved

| Challenge | Solution |
|---|---|
| The leadership page is a React/Next.js app; its HTML is full of generated class names, and bios live in pop-ups | Read the CMS JSON in `__NEXT_DATA__` instead of the HTML; join cards to bio pop-ups by `modalId` (the first version only found 1 of 17 bios) |
| Board photos were missing | Board cards have no image; photos are on the bio pop-up, so a fallback was added |
| LinkedIn can't be scraped legally | Used the LinkedIn links Freshworks publishes in its own bios (16 of 17 found); the gap is reported |
| Wikidata had almost no data (no founders, CEO, subsidiaries) | Reported as missing; filled from Wikipedia and SEC, with every value keeping its source |
| **Conflicting sources**: Wikipedia lists Girish Mathrubootham as executive chairman and Ian Tickle as CRO (March 2026), but the official page lists neither and shows an interim revenue officer appointed November 2026 | The official page is treated as current; both are shown as "not currently listed" with the conflict explained in the data-quality log and on their profiles |
| Hidden stale data: 4 bios exist in the page's CMS without a visible card; a founder bio says 67,000 customers and 13 locations vs 74,000+ and 12 today | Detected automatically, flagged as stale/conflict, current figures used |
| Duplicate person (CEO listed as executive and as director) | Normalised `person_id` and merged groups and titles |
| AI could hallucinate names or numbers | Strict schemas + "use only this text" prompt + mechanical verification of every fact (199/199) + a unit test with planted fakes |
| No API key on the build machine | Cached-response design: identical prompts and schemas, provenance recorded, `--live-ai` for real API runs |
| Map tiles provider required an API key | Switched to OpenStreetMap tiles with a CSS dark filter |
| Headless screenshots of modal dialogs came out blank | Used Playwright driving the system Chrome to click through the real UI |

## Project structure

```
├── run_pipeline.py            one-command pipeline
├── scraper/                   collectors (common.py, scrape_leadership.py, scrape_company.py, fetch_apis.py)
├── processing/                clean_people.py, ai_enrich.py, verify_ai.py, build_dataset.py, views.sql
├── data/raw/                  archived source responses + request log
├── data/ai_cache/             cached AI requests/responses (prompt + output + provenance)
├── data/processed/            SQLite DB, CSVs, Excel, JSON, AI verification report
├── website/                   the deployed site (index.html, assets/, data/, downloads/)
├── powerbi/                   Power BI import set, theme and build guide
├── tests/                     verifier tests
├── scripts/take_screenshots.py
└── docs/                      data dictionary, screenshots
```

---
Built by **Harini Dhandapani**. All data is from public sources (Freshworks website, Wikipedia,
Wikidata, SEC EDGAR, OpenStreetMap). Freshworks is a trademark of Freshworks Inc.; this is an
independent educational analysis, not affiliated with or endorsed by the company.
