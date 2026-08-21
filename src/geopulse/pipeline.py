import argparse
import datetime
import logging
import os
from pathlib import Path

from dotenv import load_dotenv

from geopulse.analysis.analyser import get_summary, run_analysis
from geopulse.analysis.deviation import analyse_states
from geopulse.analysis.price_predictor import predict_all_routes
from geopulse.analysis.reporter import generate_report
from geopulse.db.db import get_connection, initialise_db
from geopulse.flights.aviationstack import fetch_flights, save_flights
from geopulse.flights.fuel import fetch_fuel_prices, save_fuel_prices
from geopulse.flights.opensky import fetch_all_regions, save_states
from geopulse.news.guardian import fetch_articles, save_articles
from geopulse.news.rss_scraper import fetch_all_rss, save_rss_articles

logger = logging.getLogger(__name__)

WATCHED_ROUTES = [
    ("LHR", "DXB"),
    ("LHR", "TLV"),
    ("LHR", "DEL"),
    ("LHR", "BKK"),
    ("LHR", "HKG"),
    ("LHR", "NRT"),
]

REQUIRED_ENV_VARS = (
    "GUARDIAN_API_KEY",
    "AVIATIONSTACK_API_KEY",
    "OPENSKY_CLIENT_ID",
    "OPENSKY_CLIENT_SECRET",
    "EIA_API_KEY",
)


def configure_logging(log_file: str = "logs/pipeline.log") -> None:
    path = Path(log_file)
    path.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[logging.FileHandler(path, encoding="utf-8"), logging.StreamHandler()],
    )


def check_required_env() -> None:
    missing = [name for name in REQUIRED_ENV_VARS if not os.getenv(name)]
    if missing:
        raise RuntimeError(
            "Missing required environment variables: "
            + ", ".join(missing)
            + ". Copy .env.example to .env and fill in your API keys."
        )


def step(number: str, description: str) -> None:
    logger.info("=" * 40)
    logger.info("STEP %s: %s", number, description)
    logger.info("=" * 40)


def save_deviations(deviations: list[dict], db_path: str) -> int:
    conn = get_connection(db_path)
    try:
        cursor = conn.cursor()
        saved = 0
        for deviation in deviations:
            try:
                cursor.execute(
                    """
                    INSERT INTO route_deviations
                    (callsign, icao24, lat, lon, zones, altitude_m, velocity_ms)
                    VALUES
                    (:callsign, :icao24, :lat, :lon, :zones, :altitude_m, :velocity_ms)
                    """,
                    deviation,
                )
                saved += 1
            except Exception as e:
                logger.error("Failed to save deviation: %s", e)
        conn.commit()
    finally:
        conn.close()
    logger.info("Saved %d deviation records", saved)
    return saved


def save_predictions(predictions: list[dict], db_path: str) -> int:
    if not predictions:
        logger.info("No price predictions to save")
        return 0

    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    rows = [
        (
            p.get("origin"),
            p.get("destination"),
            p.get("base_fare_gbp"),
            p.get("estimated_price_gbp"),
            p.get("pct_above_base"),
            p.get("risk_level"),
            str(p.get("active_zones", [])),
            p.get("avg_sentiment"),
            p.get("fuel_price"),
            p.get("model_status"),
            now,
        )
        for p in predictions
    ]

    conn = get_connection(db_path)
    try:
        conn.executemany(
            """
            INSERT INTO price_predictions (
                origin, destination, base_fare_gbp, estimated_price_gbp,
                uplift_pct, risk_level, active_zones, avg_sentiment,
                fuel_price, model_status, predicted_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )
        conn.commit()
    finally:
        conn.close()

    logger.info("Saved %d price predictions to DB", len(rows))
    return len(rows)


def run(db_path: str | None = None, days_back: int = 90) -> None:
    db_path = db_path or os.getenv("DB_PATH", "data/geopulse.db")
    initialise_db(db_path)

    step("1", f"Fetching Guardian news ({days_back} days)")
    articles = fetch_articles(api_key=os.getenv("GUARDIAN_API_KEY"), days_back=days_back)
    save_articles(articles, db_path)

    step("1b", "Fetching RSS feeds (BBC / Al Jazeera / France24)")
    rss_articles = fetch_all_rss(days_back=days_back)
    logger.info("RSS total saved: %d new articles", save_rss_articles(rss_articles, db_path))

    step("2", "Fetching Aviationstack prices")
    for origin, destination in WATCHED_ROUTES:
        flights = fetch_flights(
            api_key=os.getenv("AVIATIONSTACK_API_KEY"),
            origin=origin,
            destination=destination,
        )
        save_flights(flights, origin, destination, db_path)

    step("3", "Fetching OpenSky flight states")
    states = fetch_all_regions(
        client_id=os.getenv("OPENSKY_CLIENT_ID"),
        client_secret=os.getenv("OPENSKY_CLIENT_SECRET"),
    )
    save_states(states, db_path)

    step("4", "Analysing route deviations")
    deviations = analyse_states(states)
    if deviations:
        save_deviations(deviations, db_path)
        logger.warning("ALERT: %d flights detected over restricted airspace", len(deviations))
    else:
        logger.info("No restricted zone violations detected")

    step("5", "Sentiment analysis + geo tagging")
    run_analysis(db_path)
    summary = get_summary(db_path)
    logger.info("Sentiment breakdown: %s", summary["sentiment_breakdown"])
    logger.info("Geo-tagged articles: %s", summary["geo_tagged_articles"])
    logger.info("Flight-relevant articles: %s", summary["flight_relevant_articles"])

    step("6", "Correlation + prediction report")
    report = generate_report(db_path)
    logger.info("Total deviations recorded: %s", report["data_summary"]["total_deviations"])
    logger.info("Key findings: %d", len(report["findings"]))
    for finding in report["findings"]:
        logger.info("  >> %s", finding)
    logger.info("Model status: %s", report["model"].get("status", "n/a"))

    step("7", "Fetching EIA jet fuel prices")
    fuel_records = fetch_fuel_prices(api_key=os.getenv("EIA_API_KEY"), start="2022-01-01")
    save_fuel_prices(fuel_records, db_path)

    step("8", "Generating route price predictions")
    save_predictions(predict_all_routes(db_path), db_path)

    logger.info("Pipeline complete")


def main() -> int:
    parser = argparse.ArgumentParser(description="Run the GeoPulse ingestion and analysis pipeline")
    parser.add_argument("--db", default=None, help="SQLite database path (default: $DB_PATH)")
    parser.add_argument("--days-back", type=int, default=90, help="News lookback window in days")
    parser.add_argument("--log", default="logs/pipeline.log", help="Log file path")
    args = parser.parse_args()

    load_dotenv()
    configure_logging(args.log)

    try:
        check_required_env()
        run(db_path=args.db, days_back=args.days_back)
    except Exception:
        logger.exception("Pipeline run failed")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
