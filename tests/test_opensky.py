import pytest

from geopulse.flights.opensky import parse_state

STATE = [
    "abc123", "BAW123  ", "United Kingdom", 1770000000, 1770000000,
    -0.45, 51.47, 11000.0, False, 240.0, 275.0,
]


class TestParseState:
    def test_maps_expected_fields(self):
        out = parse_state(STATE)
        assert out["icao24"] == "abc123"
        assert out["origin_country"] == "United Kingdom"
        assert out["altitude_m"] == 11000.0
        assert out["velocity_ms"] == 240.0
        assert out["heading"] == 275.0
        assert out["on_ground"] is False

    def test_strips_callsign_padding(self):
        assert parse_state(STATE)["callsign"] == "BAW123"

    def test_null_callsign_becomes_empty_string(self):
        state = list(STATE)
        state[1] = None
        assert parse_state(state)["callsign"] == ""

    def test_latitude_and_longitude_are_not_transposed(self):
        out = parse_state(STATE)
        assert out["lat"] == 51.47
        assert out["lon"] == -0.45

    def test_short_state_vector_raises(self):
        with pytest.raises(IndexError):
            parse_state(["abc123", "BAW123"])
