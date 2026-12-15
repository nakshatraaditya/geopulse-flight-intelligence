# GeoPulse Flight Intelligence

> A geopolitical early-warning pipeline: it ingests Guardian news, live ADS-B flight positions and weekly jet fuel prices into one SQLite store, flags aircraft inside restricted airspace, detects spikes in negative coverage per conflict zone, and turns them into route-level risk scenarios.

**Flight price tools learn from booking history. GeoPulse asks a different question: can news about a conflict zone be turned into an early, route-specific risk signal?** It is an exploratory data-engineering and analysis project; the price figures it produces are scenario estimates from a rule-based model, not validated fare forecasts (see [Validation](#validation)).

---

## Live demo

Run locally in 5 commands — see Quickstart below.

---

## Key results

| Metric | Result |
|--------|--------|
| Guardian articles ingested | 4,080 (889 geo-tagged to a risk zone), Dec 2025 to Mar 2026 |
| Geopolitical events auto-detected | 30 negative-news spikes across 4 zones; 21 affect a watched route (47 event-route scenarios) |
| Live flight states stored | 64,243 ADS-B state vectors via OpenSky |
| Restricted-zone route deviations flagged | 3,507 |
| Fuel price data | 218 weekly EIA records (2022 to 2026) |
| News vs weekly fuel moves | **Not robust**: share of negative news vs same-week fuel change, Spearman rho 0.39 (p = 0.22) over 12 weeks; no lead on next week's change |

All figures are reproducible from the committed `data/geopulse.db` (see [Validation](#validation)).

---

## What makes it different

Standard flight price projects use Kaggle datasets and Random Forest models trained on historical booking patterns. GeoPulse is structurally different:

**1. The pipeline is the contribution**
A live, multi-source ETL system joining unstructured news text, real-time ADS-B flight trajectories, and weekly commodity prices into a single analytical system.

**2. The signal is news-driven**
In March 2026 the pipeline flagged an LHR→DXB risk scenario (+9.2% modelled uplift) from the headline *"Three merchant ships struck in Hormuz strait"*, automatically and with no manual labelling. Whether such scenarios anticipate real fare moves is untested, because no observed fare data has been collected yet.

**3. The scenario model is mechanistic and explainable**
```
Geopolitical event
    → Airspace closure
    → Rerouting cost
    → Fuel cost increase  
    → Ticket price uplift
```
Each step is an explicit, hand-set multiplier (zone, sentiment, deviations, days to departure) applied to a base fare and an EIA fuel adjustment in `analysis/price_model.py`. That makes every number explainable, and also means the multipliers are assumptions, not estimates fitted to data.

---

## Architecture
```
Guardian API (3,800+ articles) ──┐
OpenSky Network (ADS-B) ─────────┼──► 8-step pipeline ──► SQLite DB ──► Dashboard
EIA jet fuel (218 weeks) ────────┘         │
Aviationstack (routes/airlines) ───────────┘
                                           │
                              ┌────────────┴────────────┐
                              │        Analysis          │
                              │  • Sentiment scoring     │
                              │  • Geo-tagging           │
                              │  • No-fly zone detection │
                              │  • Correlation engine    │
                              │  • Price model           │
                              │  • XGBoost predictor     │
                              │  • Backtester            │
                              │  • Validator             │
                              └─────────────────────────┘
```

---

## Tech stack

| Component | Technology |
|-----------|-----------|
| News ingestion | Guardian API, VADER sentiment |
| Flight tracking | OpenSky Network (ADS-B state vectors) |
| Fuel prices | EIA API (weekly, 2022–2026) |
| Route data | Aviationstack API |
| No-fly zones | Shapely geometric intersection |
| Price model | Mechanistic (fuel + zone + sentiment) + XGBoost |
| Correlation | Pearson + Spearman, scipy.stats |
| Validation | Backtesting, directional accuracy, fuel correlation |
| Dashboard | Streamlit + Plotly |
| Storage | SQLite |
| CI | GitHub Actions (lint + tests) |
| Language | Python 3.12 |

---

## Dashboard pages

| Page | Description |
|------|-------------|
| Overview | Live metrics, sentiment trend, fuel history, route risk cards |
| Global flight map | Interactive map — no-fly zones, route lines (risk-coloured), live violations, live aircraft |
| Detour analysis | Per-route detour impact — distance, time, fuel cost |
| Price analysis | Model estimates vs baseline, price distribution |
| Geopolitical news | Live Guardian API feed with sentiment filtering |
| News + flight correlation | Articles matched to affected routes by keyword |
| Data insights | Raw data explorer — flights, articles, prices |
| Validation | All 4 validation approaches in one page |

---

## Event scenarios

Auto-detected from scraped Guardian articles with no manual labelling. The uplift is the *modelled* fare with the zone active versus without it, not a measured price change:

| Date | Event | Route | Modelled uplift |
|------|-------|-------|-------------|
| 11 Mar 2026 | Iran Hormuz strait strikes | LHR→DXB | +9.2% |
| 11 Mar 2026 | Iran Hormuz strait strikes | LHR→DEL | +9.2% |
| 4 Mar 2026 | Russia gas tanker attack | LHR→BKK | +10.2% |
| 4 Mar 2026 | Russia gas tanker attack | LHR→HKG | +10.2% |
| 28 Feb 2026 | Khamenei killed | LHR→DXB | +7.1% |
| 23 Feb 2026 | Ukraine war escalation | LHR→NRT | +8.1% |
| 8 Jan 2026 | EU/Russia LNG tensions | LHR→HKG | +8.1% |

---

## Validation

`python -c "from geopulse.analysis.validator import run_full_validation as v; print(v('data/geopulse.db'))"` reproduces everything below.

**Scenario consistency (sanity check, not accuracy).** All 47 event-route scenarios raise the modelled fare. This holds *by construction*, because an active zone multiplies the fare by a factor of at least 1. An earlier version of this README called it "100% directional accuracy"; it is not, since there are no observed fares to be right or wrong about.

**Negative news vs jet fuel.** EIA fuel prices are weekly, so news is aggregated to the same 12 weeks (weeks ending 19 Dec 2025 to 6 Mar 2026) and compared with week-on-week fuel changes. EIA dates each week by the Friday that ends it, so an article published Saturday to Friday is counted in the week ending that Friday; articles after the last published fuel week are left out:

| Comparison (12 weeks) | Spearman rho | p | rho without the most extreme week | Robust |
|---|---|---|---|---|
| Share of negative geo-tagged news vs same-week fuel change | 0.39 | 0.217 | 0.20 | No |
| Share of negative news vs **next**-week fuel change | -0.30 | 0.370 | -0.29 | No |
| Count of negative news vs same-week fuel change | 0.62 | 0.033 | 0.50 | No |
| Average sentiment vs fuel price level | -0.32 | 0.319 | -0.11 | No |

The same-week direction is what the hypothesis predicts, but the evidence is weak: one week (the week ending 6 March 2026, the Hormuz strikes, when fuel rose 26%) carries most of it, and raw negative counts partly reflect how many articles were collected that week. There is no sign of news *leading* fuel: the next-week correlation is negative and far from significant. An earlier version of this table assigned Saturday-Thursday articles to the previous Friday's week, which mixed same-week and next-week outcomes and overstated the lead (0.48). The previously reported r = 0.58, p < 0.001 came from correlating *daily* news against a *weekly* price repeated across days, which counts each fuel observation up to seven times and makes p-values far too small.

**What would validate the price signal:** recording observed fares on the watched routes (the dashboard's spot-check form stores them in `spot_checks`) and comparing modelled uplift against realised fare changes around detected events. No spot checks have been recorded yet.

**About the XGBoost predictor.** `analysis/price_predictor.py` trains XGBoost on prices generated by the rule-based model, so it learns to imitate that formula quickly. Its fit says nothing about real fares.

---

## Quickstart
```bash
git clone https://github.com/nakshatraaditya/geopulse-flight-intelligence.git
cd geopulse-flight-intelligence
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dashboard,dev]"
pytest
cp .env.example .env
```

Add your API keys to `.env`:
```
GUARDIAN_API_KEY=your_key
OPENSKY_CLIENT_ID=your_id
OPENSKY_CLIENT_SECRET=your_secret
AVIATIONSTACK_API_KEY=your_key
EIA_API_KEY=your_key
DB_PATH=data/geopulse.db
```

Run the pipeline:
```bash
python -m geopulse.pipeline
```

The pipeline fails fast with a clear message if any API key is missing, and
exits non-zero if a step fails.

Launch the dashboard:
```bash
streamlit run geopulse_dashboard/app.py
```

The repository ships `data/geopulse.db` populated, so the dashboard has data to
render before you run the pipeline yourself.

---

## Project structure
```
geopulse-flight/
├── src/
│   └── geopulse/
│       ├── news/
│       │   └── guardian.py          # Guardian API + sentiment scoring
│       ├── flights/
│       │   ├── opensky.py           # ADS-B state vector ingestion
│       │   ├── aviationstack.py     # Route/airline data
│       │   └── fuel.py              # EIA jet fuel prices
│       ├── analysis/
│       │   ├── nofly.py             # Shapely no-fly zone detection
│       │   ├── deviation.py         # Route deviation analysis
│       │   ├── sentiment.py         # VADER scoring
│       │   ├── tagger.py            # Geo-tagging articles
│       │   ├── analyser.py          # Sentiment + tagging orchestrator
│       │   ├── correlator.py        # News–deviation correlation
│       │   ├── price_model.py       # Mechanistic price model
│       │   ├── price_predictor.py   # XGBoost price predictor
│       │   ├── reporter.py          # Phase 3 report generator
│       │   ├── backtester.py        # Auto event backtesting
│       │   ├── validator.py         # Validation suite
│       │   └── spot_check.py        # Google Flights comparison
│       ├── db/
│       │   ├── schema.py            # SQLite table definitions
│       │   └── db.py                # Connection + initialisation
│       └── pipeline.py              # 8-step main orchestrator
├── geopulse_dashboard/
│   ├── app.py                       # Streamlit app (8 pages)
│   ├── db_utils.py                  # Cached DB loaders
│   ├── map_visualizations.py        # Plotly Geo maps
│   ├── analytics.py                 # Charts + correlations
│   └── news_fetcher.py              # Live Guardian fetch
├── .github/
│   └── workflows/
│       └── ci.yml                   # Lint, tests, dashboard compile check
├── tests/
├── .env.example
├── requirements.txt
└── README.md
```

---

## API keys required (all free)

| API | Purpose | Link |
|-----|---------|------|
| Guardian | Geopolitical news | [open-platform.theguardian.com](https://open-platform.theguardian.com/access/) |
| OpenSky Network | Live flight trajectories | [opensky-network.org](https://opensky-network.org) |
| EIA | Weekly jet fuel prices | [eia.gov/opendata](https://www.eia.gov/opendata/register.php) |
| Aviationstack | Route/airline data | [aviationstack.com](https://aviationstack.com/signup/free) |

---

## Limitations

- Price figures are scenario estimates from hand-set multipliers, not forecasts, and have not been compared with observed fares
- 13 overlapping weeks of news and fuel data is too few to establish the news-fuel link; the daily pipeline needs to run for several more months
- OpenSky anonymous access limits to 400 requests/day — registered account gives 4,000
- Aviationstack free tier returns route/airline data but not live prices
- The pipeline runs on demand (`python -m geopulse.pipeline`); there is no scheduled job in this repository

---

## Built for

MSc Data Science portfolio project demonstrating end-to-end data engineering, NLP, geospatial analysis, time series correlation, and ML model deployment.

---

*Data sources: The Guardian, OpenSky Network, EIA, Aviationstack*
