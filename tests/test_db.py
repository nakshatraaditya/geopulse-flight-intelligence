import sqlite3

import pytest

from geopulse.db.db import get_connection, initialise_db
from geopulse.db.schema import ALL_TABLES

EXPECTED_TABLES = {
    "articles",
    "flight_prices",
    "watch_routes",
    "route_deviations",
    "flight_states",
    "jet_fuel_prices",
    "price_predictions",
}


def table_names(db_path: str) -> set[str]:
    conn = sqlite3.connect(db_path)
    try:
        return {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    finally:
        conn.close()


@pytest.fixture
def db(tmp_path) -> str:
    path = str(tmp_path / "geopulse.db")
    initialise_db(path)
    return path


class TestGetConnection:
    def test_creates_missing_parent_directory(self, tmp_path):
        path = str(tmp_path / "nested" / "deeper" / "geopulse.db")
        get_connection(path).close()
        assert (tmp_path / "nested" / "deeper").is_dir()

    def test_accepts_bare_filename(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        get_connection("bare.db").close()
        assert (tmp_path / "bare.db").exists()

    def test_rows_are_mappable(self, db):
        conn = get_connection(db)
        try:
            conn.execute(
                "INSERT INTO articles (source, title, url) VALUES ('t', 'Title', 'u')"
            )
            row = conn.execute("SELECT title FROM articles").fetchone()
            assert row["title"] == "Title"
        finally:
            conn.close()


class TestInitialiseDb:
    def test_creates_every_table(self, db):
        assert EXPECTED_TABLES <= table_names(db)

    def test_is_idempotent(self, db):
        initialise_db(db)
        assert EXPECTED_TABLES <= table_names(db)

    def test_price_predictions_accepts_a_row(self, db):
        conn = get_connection(db)
        try:
            conn.execute(
                "INSERT INTO price_predictions (origin, destination, base_fare_gbp)"
                " VALUES ('LHR', 'DXB', 500.0)"
            )
            conn.commit()
            assert conn.execute("SELECT COUNT(*) c FROM price_predictions").fetchone()["c"] == 1
        finally:
            conn.close()

    def test_surfaces_errors_instead_of_swallowing_them(self, tmp_path):
        with pytest.raises(sqlite3.Error):
            initialise_db(str(tmp_path))

    def test_schema_list_matches_expected_tables(self):
        assert len(ALL_TABLES) == len(EXPECTED_TABLES)
