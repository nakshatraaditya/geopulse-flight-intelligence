import pytest

from geopulse.analysis.correlator import (
    build_correlation_table,
    compute_correlations,
    load_articles,
    load_deviations,
)
from geopulse.db.db import get_connection, initialise_db


@pytest.fixture
def db(tmp_path) -> str:
    path = str(tmp_path / "geopulse.db")
    initialise_db(path)
    return path


def add_article(db_path, title, published_at, sentiment, url, geo_tags='["russian_airspace"]'):
    conn = get_connection(db_path)
    try:
        conn.execute(
            "INSERT INTO articles"
            " (source, title, published_at, sentiment_score, sentiment_label, url, geo_tags)"
            " VALUES ('The Guardian', ?, ?, ?, 'negative', ?, ?)",
            (title, published_at, sentiment, url, geo_tags),
        )
        conn.commit()
    finally:
        conn.close()


def add_deviation(db_path, zones, detected_at):
    conn = get_connection(db_path)
    try:
        conn.execute(
            "INSERT INTO route_deviations (callsign, icao24, lat, lon, zones, detected_at)"
            " VALUES ('BAW1', 'a1', 55.0, 37.0, ?, ?)",
            (zones, detected_at),
        )
        conn.commit()
    finally:
        conn.close()


class TestLoaders:
    def test_articles_empty_on_fresh_db(self, db):
        assert load_articles(db).empty

    def test_deviations_empty_on_fresh_db(self, db):
        assert load_deviations(db).empty

    def test_loads_inserted_article(self, db):
        add_article(db, "Strikes reported", "2026-03-01T10:00:00Z", -0.6, "u1")
        loaded = load_articles(db)
        assert len(loaded) == 1
        assert loaded.iloc[0]["geo_tags"] == ["russian_airspace"]

    def test_untagged_articles_are_excluded(self, db):
        add_article(db, "Untagged", "2026-03-01T10:00:00Z", -0.6, "u2", geo_tags="[]")
        assert load_articles(db).empty

    def test_loads_inserted_deviation(self, db):
        add_deviation(db, "russian_airspace", "2026-03-01 10:00:00")
        assert len(load_deviations(db)) == 1


class TestCorrelations:
    def test_empty_db_returns_empty_dict(self, db):
        assert compute_correlations(db) == {}

    def test_correlation_table_empty_without_data(self, db):
        assert build_correlation_table(db).empty

    def test_single_day_is_not_correlated(self, db):
        add_article(db, "Strikes reported", "2026-03-01T10:00:00Z", -0.6, "u1")
        add_deviation(db, "russian_airspace", "2026-03-01 10:00:00")
        assert compute_correlations(db) == {}
