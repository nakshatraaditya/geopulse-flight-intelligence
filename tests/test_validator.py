"""The validator must aggregate news to fuel weeks and not overstate evidence."""

import sqlite3
from datetime import date, timedelta

import numpy as np
import pandas as pd
import pytest

from geopulse.analysis import validator
from geopulse.db.db import initialise_db


def _seed(path, weeks=12, coupled=True, seed=0):
    rng = np.random.default_rng(seed)
    conn = sqlite3.connect(path)
    start = date(2026, 1, 2)
    price = 2.0
    for w in range(weeks):
        week = start + timedelta(weeks=w)
        share = float(rng.uniform(0.2, 0.9))
        change = (share - 0.55) * 20 if coupled else float(rng.normal(0, 5))
        price *= 1 + change / 100
        conn.execute("INSERT INTO jet_fuel_prices (week_date, price_usd_per_gallon) VALUES (?, ?)",
                     (week.isoformat(), price))
        n = 20
        for i in range(n):
            day = week - timedelta(days=i % 7)  # Saturday..Friday ending on `week`
            label = "negative" if i < share * n else "neutral"
            conn.execute(
                "INSERT INTO articles (source, title, published_at, url, sentiment_score, "
                "sentiment_label, geo_tags) VALUES ('t', 't', ?, ?, ?, ?, '[\"iranian_airspace\"]')",
                (f"{day}T12:00:00Z", f"u{w}-{i}", -0.5 if label == "negative" else 0.1, label),
            )
    conn.commit()
    conn.close()


@pytest.fixture
def db(tmp_path):
    path = str(tmp_path / "g.db")
    initialise_db(path)
    return path


def test_weekly_frame_has_one_row_per_fuel_week(db):
    _seed(db, weeks=10)
    weekly = validator.weekly_news_fuel_frame(db)
    assert len(weekly) == 10
    assert weekly["articles"].eq(20).all()
    assert weekly["week"].is_unique


def test_coupled_series_are_supported(db):
    _seed(db, weeks=14, coupled=True)
    result = validator.news_fuel_association(db)
    assert result["weeks"] == 14
    assert result["negative_share_vs_same_week_fuel_change"]["robust"] is True
    assert validator._overall_verdict(result).startswith("SUPPORTED")


def test_independent_series_are_not_supported(db):
    _seed(db, weeks=14, coupled=False, seed=3)
    result = validator.news_fuel_association(db)
    assert validator._overall_verdict(result).startswith("NOT ESTABLISHED")


def test_too_few_weeks(db):
    _seed(db, weeks=4)
    result = validator.news_fuel_association(db)
    assert result["status"] == "insufficient_data"
    assert validator._overall_verdict(result).startswith("INSUFFICIENT")


def test_scenario_check_is_labelled_as_sanity_check(db, monkeypatch):
    import pandas as pd

    from geopulse.analysis import backtester

    monkeypatch.setattr(backtester, "run_backtest",
                        lambda _p: pd.DataFrame({"price_uplift_gbp": [5.0, 1.0, 0.0]}))
    out = validator.check_scenario_consistency(db)
    assert out["consistent"] == 2 and out["scenarios"] == 3
    assert out["all_consistent"] is False
    assert "not evidence of predictive accuracy" in out["note"]


def test_articles_map_to_the_eia_week_ending_on_or_after_them(db):
    """EIA weeks end on Friday: Sat 7 Mar .. Fri 13 Mar 2026 is the 13 Mar week."""
    conn = sqlite3.connect(db)
    for week, price in [("2026-03-06", 2.0), ("2026-03-13", 2.2), ("2026-03-20", 2.1)]:
        conn.execute("INSERT INTO jet_fuel_prices (week_date, price_usd_per_gallon) VALUES (?, ?)",
                     (week, price))
    days = ["2026-03-06", "2026-03-07", "2026-03-12", "2026-03-13", "2026-03-21"]
    for i, day in enumerate(days):
        conn.execute(
            "INSERT INTO articles (source, title, published_at, url, sentiment_score, "
            "sentiment_label, geo_tags) VALUES ('t', 't', ?, ?, -0.5, 'negative', '[\"x\"]')",
            (f"{day}T12:00:00Z", f"u{i}"),
        )
    conn.commit()
    conn.close()
    weekly = validator.weekly_news_fuel_frame(db).set_index("week")["articles"]
    # Fri 6 Mar -> 6 Mar week; Sat 7, Thu 12, Fri 13 -> 13 Mar week; Sat 21 is
    # after the last published week, so it is dropped.
    assert weekly.to_dict() == {
        pd.Timestamp("2026-03-06"): 1,
        pd.Timestamp("2026-03-13"): 3,
    }
