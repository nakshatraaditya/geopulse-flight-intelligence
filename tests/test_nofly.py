from geopulse.analysis.nofly import (
    NO_FLY_ZONES,
    check_path,
    check_point,
    get_zone_description,
)


class TestCheckPoint:
    def test_moscow_is_inside_russian_airspace(self):
        assert "russian_airspace" in check_point(55.75, 37.62)

    def test_kyiv_is_inside_ukrainian_airspace(self):
        assert "ukrainian_airspace" in check_point(50.45, 30.52)

    def test_tehran_is_inside_iranian_airspace(self):
        assert "iranian_airspace" in check_point(35.69, 51.39)

    def test_london_is_clear(self):
        assert check_point(51.47, -0.45) == []

    def test_south_atlantic_is_clear(self):
        assert check_point(-30.0, -20.0) == []

    def test_returns_known_zone_names_only(self):
        assert set(check_point(55.75, 37.62)) <= set(NO_FLY_ZONES)


class TestCheckPath:
    def test_path_crossing_a_zone_is_flagged(self):
        result = check_path([(51.47, -0.45), (50.45, 30.52)])
        assert result["crosses_no_fly_zone"]
        assert "ukrainian_airspace" in result["zones"]

    def test_clear_path_is_not_flagged(self):
        result = check_path([(51.47, -0.45), (40.64, -73.78)])
        assert not result["crosses_no_fly_zone"]
        assert result["zones"] == []

    def test_empty_path_is_not_flagged(self):
        assert check_path([]) == {"crosses_no_fly_zone": False, "zones": []}

    def test_zones_are_deduplicated_across_waypoints(self):
        result = check_path([(55.75, 37.62), (56.0, 38.0), (57.0, 39.0)])
        assert result["zones"].count("russian_airspace") == 1


class TestZoneDescriptions:
    def test_every_zone_has_a_description(self):
        for zone in NO_FLY_ZONES:
            assert get_zone_description(zone) != zone

    def test_unknown_zone_falls_back_to_its_name(self):
        assert get_zone_description("atlantis") == "atlantis"
