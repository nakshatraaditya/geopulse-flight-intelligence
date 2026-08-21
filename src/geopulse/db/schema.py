CREATE_ARTICLES = """
CREATE TABLE IF NOT EXISTS articles (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    source          TEXT NOT NULL,
    title           TEXT NOT NULL,
    published_at    TEXT,
    section         TEXT,
    first_paragraph TEXT,
    url             TEXT UNIQUE,
    sentiment_score REAL,
    sentiment_label TEXT,
    ingested_at     TEXT DEFAULT (datetime('now')),
    geo_tags        TEXT,
    flight_relevant INTEGER DEFAULT 0
);
"""
CREATE_FLIGHTS = """
CREATE TABLE IF NOT EXISTS flight_prices (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    origin         TEXT NOT NULL,
    destination    TEXT NOT NULL,
    departure_date TEXT NOT NULL,
    price_usd      REAL NOT NULL,
    airline        TEXT,
    fetched_at     TEXT DEFAULT (datetime('now')),
    UNIQUE(origin, destination, departure_date, airline)
);
"""
CREATE_ROUTES = """
CREATE TABLE IF NOT EXISTS watch_routes(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    origin TEXT NOT NULL,
    destination TEXT NOT NULL,
    label TEXT NOT NULL,
    active INTEGER DEFAULT 1
);
"""

CREATE_DEVIATIONS = """
CREATE TABLE IF NOT EXISTS route_deviations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    callsign TEXT,
    icao24 TEXT,
    lat REAL,
    lon REAL,
    zones TEXT,
    altitude_m REAL,
    velocity_ms REAL,
    detected_at TEXT DEFAULT (datetime('now'))
    );"""


CREATE_FLIGHT_STATES = """
CREATE TABLE IF NOT EXISTS flight_states (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    icao24         TEXT,
    callsign       TEXT,
    origin_country TEXT,
    lat            REAL,
    lon            REAL,
    altitude_m     REAL,
    velocity_ms    REAL,
    heading        REAL,
    on_ground      INTEGER,
    recorded_at    TEXT DEFAULT (datetime('now'))
);
"""

CREATE_FUEL_PRICES = """
CREATE TABLE IF NOT EXISTS jet_fuel_prices (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    week_date            TEXT UNIQUE,
    price_usd_per_gallon REAL NOT NULL,
    series_id            TEXT,
    fetched_at           TEXT DEFAULT (datetime('now'))
);
"""

CREATE_PRICE_PREDICTIONS = """
CREATE TABLE IF NOT EXISTS price_predictions (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    origin              TEXT NOT NULL,
    destination         TEXT NOT NULL,
    base_fare_gbp       REAL,
    estimated_price_gbp REAL,
    uplift_pct          REAL,
    risk_level          TEXT,
    active_zones        TEXT,
    avg_sentiment       REAL,
    fuel_price          REAL,
    model_status        TEXT,
    predicted_at        TEXT DEFAULT (datetime('now'))
);
"""

ALL_TABLES = (
    CREATE_ARTICLES,
    CREATE_FLIGHTS,
    CREATE_ROUTES,
    CREATE_DEVIATIONS,
    CREATE_FLIGHT_STATES,
    CREATE_FUEL_PRICES,
    CREATE_PRICE_PREDICTIONS,
)
