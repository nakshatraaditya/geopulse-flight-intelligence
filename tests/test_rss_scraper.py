from datetime import datetime, timezone

from geopulse.news.rss_scraper import is_geopolitical, parse_rss_date


class TestIsGeopolitical:
    def test_matches_conflict_keyword(self):
        assert is_geopolitical("Airstrike reported near border")

    def test_matches_on_summary_too(self):
        assert is_geopolitical("Market update", "New sanctions announced today")

    def test_is_case_insensitive(self):
        assert is_geopolitical("MISSILE launch detected")

    def test_rejects_unrelated_headline(self):
        assert not is_geopolitical("Local bakery wins award")


class TestParseRssDate:
    def test_parses_rfc822_with_offset(self):
        out = parse_rss_date("Mon, 02 Mar 2026 10:30:00 +0200")
        assert out == "2026-03-02T08:30:00+00:00"

    def test_parses_gmt_suffix_as_utc(self):
        out = parse_rss_date("Mon, 02 Mar 2026 10:30:00 GMT")
        assert out == "2026-03-02T10:30:00+00:00"

    def test_parses_zulu_iso(self):
        assert parse_rss_date("2026-03-02T10:30:00Z") == "2026-03-02T10:30:00+00:00"

    def test_always_returns_timezone_aware_iso(self):
        for value in (
            "Mon, 02 Mar 2026 10:30:00 +0200",
            "Mon, 02 Mar 2026 10:30:00 GMT",
            "2026-03-02T10:30:00Z",
            "",
            "not a date",
        ):
            assert datetime.fromisoformat(parse_rss_date(value)).tzinfo is not None

    def test_unparseable_falls_back_to_now(self):
        parsed = datetime.fromisoformat(parse_rss_date("garbage"))
        assert abs((datetime.now(timezone.utc) - parsed).total_seconds()) < 60

    def test_offsets_are_normalised_so_cutoffs_compare_correctly(self):
        east = datetime.fromisoformat(parse_rss_date("Mon, 02 Mar 2026 01:00:00 +1200"))
        west = datetime.fromisoformat(parse_rss_date("Mon, 02 Mar 2026 01:00:00 -1200"))
        assert east < west
