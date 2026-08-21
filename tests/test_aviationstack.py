from geopulse.flights.aviationstack import normalise


def flight(**overrides) -> dict:
    base = {
        "departure": {"scheduled": "2026-03-01T08:30:00+00:00"},
        "airline": {"name": "British Airways"},
        "price": {"total": 512.5},
    }
    base.update(overrides)
    return base


class TestNormalise:
    def test_maps_expected_fields(self):
        out = normalise(flight(), "LHR", "DXB")
        assert out["origin"] == "LHR"
        assert out["destination"] == "DXB"
        assert out["departure_date"] == "2026-03-01"
        assert out["price_usd"] == 512.5
        assert out["airline"] == "British Airways"

    def test_truncates_timestamp_to_a_date(self):
        assert normalise(flight(), "LHR", "DXB")["departure_date"] == "2026-03-01"

    def test_null_blocks_are_tolerated(self):
        out = normalise({"departure": None, "airline": None, "price": None}, "LHR", "DXB")
        assert out["departure_date"] == ""
        assert out["price_usd"] == 0.0
        assert out["airline"] == ""

    def test_null_price_total_does_not_crash(self):
        assert normalise(flight(price={"total": None}), "LHR", "DXB")["price_usd"] == 0.0

    def test_missing_schedule(self):
        assert normalise(flight(departure={}), "LHR", "DXB")["departure_date"] == ""

    def test_empty_payload(self):
        out = normalise({}, "LHR", "DXB")
        assert out["price_usd"] == 0.0
        assert out["departure_date"] == ""
