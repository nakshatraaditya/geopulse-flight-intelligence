"""Validation of the GeoPulse signals, kept deliberately honest.

Two things are checked:

1. **Scenario consistency** (``check_scenario_consistency``). The backtester
   prices each route with and without the detected event's zone active. Because
   the price model multiplies by a zone factor >= 1, the "with event" price is
   higher *by construction*. This is a sanity check of the model's wiring, not a
   measure of predictive accuracy, and it is reported as such. Earlier versions
   called it "directional accuracy" and reported 100% (47/47), which overstated
   what it shows: there is no observed fare data to compare against.

2. **News-fuel association** (``news_fuel_association``). Jet fuel
   prices are weekly, so news is aggregated to the same weeks before
   correlating. The earlier version correlated *daily* news against the weekly
   price repeated across days, which counted each fuel observation up to seven
   times and made p-values far too small. It also correlated price *levels*,
   where any two trending series correlate. This version uses weekly fuel
   *changes*, controls for article volume, and checks whether the result
   survives dropping the single most extreme week.
"""

from __future__ import annotations

import logging

import pandas as pd
from scipy import stats

from geopulse.db.db import get_connection
from geopulse.flights.fuel import get_fuel_price_history

logger = logging.getLogger(__name__)

MIN_WEEKS = 8
ALPHA = 0.05


def check_scenario_consistency(db_path: str) -> dict:
    """Confirm every detected event raises the modelled price on exposed routes."""
    from geopulse.analysis.backtester import run_backtest

    df = run_backtest(db_path)
    if df.empty:
        return {"status": "insufficient_data"}

    consistent = int((df["price_uplift_gbp"] > 0).sum())
    return {
        "status": "complete",
        "scenarios": len(df),
        "consistent": consistent,
        "all_consistent": consistent == len(df),
        "note": (
            "Sanity check of the price model: an active risk zone must raise the "
            "modelled fare. This holds by construction and is not evidence of "
            "predictive accuracy; no observed fares are available to test against."
        ),
    }


def weekly_news_fuel_frame(db_path: str) -> pd.DataFrame:
    """One row per EIA fuel week that has geo-tagged news.

    EIA weekly spot prices are dated by the Friday that ends the reporting
    week, so an article belongs to the first fuel week dated on or after it,
    within six days (Saturday to Friday). ``fuel_change_pct`` is then the move
    during the article's own week and ``next_fuel_change_pct`` the move in the
    following week, for every publication weekday alike.
    Columns: week, articles, negative, negative_share, avg_sentiment,
    fuel_price, fuel_change_pct, next_fuel_change_pct.
    """
    conn = get_connection(db_path)
    try:
        articles = pd.read_sql_query(
            """
            SELECT date(published_at) AS date, sentiment_score, sentiment_label
            FROM articles
            WHERE sentiment_score IS NOT NULL
              AND geo_tags IS NOT NULL AND geo_tags != '[]'
            """,
            conn,
        )
    finally:
        conn.close()
    fuel = get_fuel_price_history(db_path)
    if articles.empty or fuel.empty:
        return pd.DataFrame()

    fuel = fuel.assign(week=pd.to_datetime(fuel["week_date"])).sort_values("week")
    fuel["fuel_change_pct"] = fuel["price_usd_per_gallon"].pct_change() * 100
    fuel["next_fuel_change_pct"] = fuel["fuel_change_pct"].shift(-1)

    articles["date"] = pd.to_datetime(articles["date"])
    articles = pd.merge_asof(
        articles.sort_values("date"), fuel[["week"]], left_on="date", right_on="week",
        direction="forward", tolerance=pd.Timedelta(days=6),
    ).dropna(subset=["week"])  # news outside any published fuel week has no match

    weekly = articles.groupby("week").agg(
        articles=("sentiment_score", "size"),
        negative=("sentiment_label", lambda s: int((s == "negative").sum())),
        avg_sentiment=("sentiment_score", "mean"),
    ).reset_index()
    weekly["negative_share"] = weekly["negative"] / weekly["articles"]
    out = weekly.merge(
        fuel[["week", "price_usd_per_gallon", "fuel_change_pct", "next_fuel_change_pct"]],
        on="week",
    ).rename(columns={"price_usd_per_gallon": "fuel_price"})
    return out.sort_values("week").reset_index(drop=True)


def _correlate(frame: pd.DataFrame, x: str, y: str) -> dict:
    data = frame[[x, y]].dropna()
    n = len(data)
    if n < 4:
        return {"n": n, "status": "insufficient_data"}
    r, p = stats.pearsonr(data[x], data[y])
    rho, p_rho = stats.spearmanr(data[x], data[y])
    # Robustness: drop the most extreme week of the outcome and re-test.
    drop = (data[y] - data[y].median()).abs().idxmax()
    rest = data.drop(index=drop)
    rho_wo, p_wo = stats.spearmanr(rest[x], rest[y])
    return {
        "n": n,
        "pearson_r": round(float(r), 3),
        "pearson_p": round(float(p), 4),
        "spearman_rho": round(float(rho), 3),
        "spearman_p": round(float(p_rho), 4),
        "spearman_rho_without_extreme_week": round(float(rho_wo), 3),
        "spearman_p_without_extreme_week": round(float(p_wo), 4),
        "robust": bool(p_rho < ALPHA and p_wo < ALPHA),
    }


def news_fuel_association(db_path: str) -> dict:
    weekly = weekly_news_fuel_frame(db_path)
    if len(weekly) < MIN_WEEKS:
        return {
            "status": "insufficient_data",
            "weeks": len(weekly),
            "message": f"Need at least {MIN_WEEKS} weeks with both news and fuel data",
        }

    result = {
        "status": "complete",
        "weeks": len(weekly),
        "date_range": f"{weekly['week'].min().date()} to {weekly['week'].max().date()}",
        # Raw counts track how many articles were collected, so the share of
        # negative coverage is the volume-controlled measure.
        "negative_count_vs_same_week_fuel_change": _correlate(weekly, "negative", "fuel_change_pct"),
        "negative_share_vs_same_week_fuel_change": _correlate(weekly, "negative_share", "fuel_change_pct"),
        "negative_share_vs_next_week_fuel_change": _correlate(weekly, "negative_share", "next_fuel_change_pct"),
        "avg_sentiment_vs_fuel_level": _correlate(weekly, "avg_sentiment", "fuel_price"),
    }
    logger.info("News-fuel association computed over %d weeks", len(weekly))
    return result


def run_full_validation(db_path: str) -> dict:
    logger.info("Running validation suite...")
    scenario = check_scenario_consistency(db_path)
    fuel = news_fuel_association(db_path)
    return {
        "scenario_consistency": scenario,
        "news_fuel_association": fuel,
        "overall_verdict": _overall_verdict(fuel),
    }


def _overall_verdict(fuel: dict) -> str:
    if fuel.get("status") != "complete":
        return "INSUFFICIENT DATA: not enough overlapping weeks of news and fuel prices"
    volume_controlled = fuel["negative_share_vs_same_week_fuel_change"]
    lead = fuel["negative_share_vs_next_week_fuel_change"]
    if volume_controlled.get("robust") or lead.get("robust"):
        return (f"SUPPORTED over {fuel['weeks']} weeks: the share of negative geo-tagged news "
                "is associated with fuel price moves, and survives dropping the most extreme week")
    return (f"NOT ESTABLISHED over {fuel['weeks']} weeks: no robust association between the share "
            "of negative news and weekly fuel price changes. Collect more weeks before drawing conclusions")
