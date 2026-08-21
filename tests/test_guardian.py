from geopulse.news.guardian import normalise


class TestNormalise:
    def test_maps_expected_fields(self):
        out = normalise({
            "webTitle": "Strikes reported",
            "sectionName": "World news",
            "webUrl": "https://theguardian.com/a",
            "fields": {
                "firstPublicationDate": "2026-03-01T10:00:00Z",
                "trailText": "Summary text.",
            },
        })
        assert out["source"] == "The Guardian"
        assert out["title"] == "Strikes reported"
        assert out["section"] == "World news"
        assert out["url"] == "https://theguardian.com/a"
        assert out["published_at"] == "2026-03-01T10:00:00Z"
        assert out["first_paragraph"] == "Summary text."

    def test_missing_fields_block_yields_empty_strings(self):
        out = normalise({"webTitle": "T"})
        assert out["published_at"] == ""
        assert out["first_paragraph"] == ""

    def test_null_fields_block_is_tolerated(self):
        out = normalise({"webTitle": "T", "fields": None})
        assert out["published_at"] == ""
        assert out["first_paragraph"] == ""

    def test_empty_payload(self):
        out = normalise({})
        assert out["title"] == ""
        assert out["url"] == ""
