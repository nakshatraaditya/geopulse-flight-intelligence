import sqlite3

import pytest

from geopulse import pipeline
from geopulse.db.db import initialise_db


@pytest.fixture
def db(tmp_path) -> str:
    path = str(tmp_path / "geopulse.db")
    initialise_db(path)
    return path


def rows(db_path: str, table: str) -> list[sqlite3.Row]:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    try:
        return conn.execute(f"SELECT * FROM {table}").fetchall()
    finally:
        conn.close()


def prediction(**overrides) -> dict:
    base = {
        "origin": "LHR",
        "destination": "DXB",
        "base_fare_gbp": 500.0,
        "estimated_price_gbp": 546.0,
        "pct_above_base": 9.2,
        "risk_level": "elevated",
        "active_zones": ["iranian_airspace"],
        "avg_sentiment": -0.31,
        "fuel_price": 2.4,
        "model_status": "trained",
    }
    base.update(overrides)
    return base


class TestCheckRequiredEnv:
    def test_raises_and_names_every_missing_variable(self, monkeypatch):
        for name in pipeline.REQUIRED_ENV_VARS:
            monkeypatch.delenv(name, raising=False)
        with pytest.raises(RuntimeError) as exc:
            pipeline.check_required_env()
        for name in pipeline.REQUIRED_ENV_VARS:
            assert name in str(exc.value)

    def test_passes_when_all_present(self, monkeypatch):
        for name in pipeline.REQUIRED_ENV_VARS:
            monkeypatch.setenv(name, "x")
        pipeline.check_required_env()

    def test_blank_value_counts_as_missing(self, monkeypatch):
        for name in pipeline.REQUIRED_ENV_VARS:
            monkeypatch.setenv(name, "x")
        monkeypatch.setenv("EIA_API_KEY", "")
        with pytest.raises(RuntimeError, match="EIA_API_KEY"):
            pipeline.check_required_env()


class TestSavePredictions:
    def test_persists_rows(self, db):
        assert pipeline.save_predictions([prediction()], db) == 1
        stored = rows(db, "price_predictions")
        assert stored[0]["origin"] == "LHR"
        assert stored[0]["uplift_pct"] == pytest.approx(9.2)
        assert stored[0]["predicted_at"]

    def test_empty_list_is_a_noop_and_does_not_open_a_connection(self, db):
        assert pipeline.save_predictions([], db) == 0
        assert rows(db, "price_predictions") == []

    def test_missing_optional_fields_become_null(self, db):
        pipeline.save_predictions([{"origin": "LHR", "destination": "DXB"}], db)
        assert rows(db, "price_predictions")[0]["risk_level"] is None

    def test_active_zones_serialised_as_text(self, db):
        pipeline.save_predictions([prediction()], db)
        assert "iranian_airspace" in rows(db, "price_predictions")[0]["active_zones"]

    def test_saves_multiple_routes(self, db):
        payload = [prediction(), prediction(destination="TLV")]
        assert pipeline.save_predictions(payload, db) == 2


class TestSaveDeviations:
    def test_persists_rows(self, db):
        deviation = {
            "callsign": "BAW123",
            "icao24": "abc123",
            "lat": 55.75,
            "lon": 37.62,
            "zones": "russian_airspace",
            "altitude_m": 11000.0,
            "velocity_ms": 240.0,
        }
        assert pipeline.save_deviations([deviation], db) == 1
        assert rows(db, "route_deviations")[0]["callsign"] == "BAW123"

    def test_bad_row_is_skipped_without_aborting_the_batch(self, db):
        good = {
            "callsign": "BAW123", "icao24": "a", "lat": 1.0, "lon": 2.0,
            "zones": "z", "altitude_m": 1.0, "velocity_ms": 1.0,
        }
        assert pipeline.save_deviations([{"callsign": "BROKEN"}, good], db) == 1
        assert len(rows(db, "route_deviations")) == 1

    def test_empty_list(self, db):
        assert pipeline.save_deviations([], db) == 0
