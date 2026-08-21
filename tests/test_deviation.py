from geopulse.analysis.deviation import (
    PRE_CONFLICT_DURATIONS,
    analyse_states,
    batch_estimate,
    estimate_reroute_cost,
)


def state(lat, lon, **overrides):
    base = {
        "callsign": "BAW123",
        "icao24": "abc123",
        "lat": lat,
        "lon": lon,
        "altitude_m": 11000.0,
        "velocity_ms": 240.0,
    }
    base.update(overrides)
    return base


class TestAnalyseStates:
    def test_flags_state_over_restricted_zone(self):
        result = analyse_states([state(55.75, 37.62)])
        assert len(result) == 1
        assert "russian_airspace" in result[0]["zones"]

    def test_ignores_clear_state(self):
        assert analyse_states([state(51.47, -0.45)]) == []

    def test_skips_states_with_missing_coordinates(self):
        assert analyse_states([state(None, 37.62), state(55.75, None)]) == []

    def test_carries_through_identifying_fields(self):
        row = analyse_states([state(55.75, 37.62)])[0]
        assert row["callsign"] == "BAW123"
        assert row["icao24"] == "abc123"
        assert row["altitude_m"] == 11000.0

    def test_missing_callsign_defaults_to_unknown(self):
        row = analyse_states([state(55.75, 37.62, callsign=None)])[0]
        assert row["callsign"] == "UNKNOWN"

    def test_empty_input(self):
        assert analyse_states([]) == []


class TestEstimateRerouteCost:
    def test_flags_significantly_longer_flight(self):
        baseline = PRE_CONFLICT_DURATIONS[("LHR", "DXB")]
        result = estimate_reroute_cost("LHR", "DXB", baseline * 1.3)
        assert result["is_rerouted"]
        assert result["extra_mins"] > 0
        assert result["est_extra_fuel_usd"] > 0

    def test_on_time_flight_is_not_flagged(self):
        baseline = PRE_CONFLICT_DURATIONS[("LHR", "DXB")]
        result = estimate_reroute_cost("LHR", "DXB", baseline)
        assert not result["is_rerouted"]
        assert result["extra_mins"] == 0

    def test_faster_than_baseline_never_bills_negative_fuel(self):
        baseline = PRE_CONFLICT_DURATIONS[("LHR", "DEL")]
        result = estimate_reroute_cost("LHR", "DEL", baseline * 0.8)
        assert not result["is_rerouted"]
        assert result["est_extra_fuel_usd"] == 0

    def test_unknown_route_returns_empty(self):
        assert estimate_reroute_cost("LHR", "ZZZ", 500) == {}


class TestBatchEstimate:
    def test_sorts_worst_deviation_first(self):
        results = batch_estimate([
            {"origin": "LHR", "destination": "DXB", "actual_duration_mins": 430},
            {"origin": "LHR", "destination": "DEL", "actual_duration_mins": 700},
        ])
        assert [r["destination"] for r in results] == ["DEL", "DXB"]

    def test_drops_unknown_routes(self):
        results = batch_estimate([
            {"origin": "LHR", "destination": "ZZZ", "actual_duration_mins": 500},
            {"origin": "LHR", "destination": "DXB", "actual_duration_mins": 430},
        ])
        assert len(results) == 1

    def test_empty_input(self):
        assert batch_estimate([]) == []
