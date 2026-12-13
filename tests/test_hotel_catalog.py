import json
from pathlib import Path

import yaml

from scripts.build_hotel_catalog import sync_location_tracking


NEW_TAIPEI_HOTELS = {
    "episode_daan_taipei": "Da'an",
    "courtyard_taipei_downtown": "Zhongshan",
    "hotel_proverbs_taipei": "Da'an",
    "renaissance_taipei_shihlin": "Shilin",
    "doubletree_taipei_zhongshan": "Zhongshan",
    "howard_plaza_taipei": "Da'an",
}


def test_intercontinental_taipei_keeps_official_block_and_browser_snapshot_status():
    payload = yaml.safe_load(
        Path("config/hotels.candidates.yaml").read_text(encoding="utf-8")
    )
    hotel = next(row for row in payload["hotels"] if row["id"] == "intercontinental_taipei")

    assert hotel["city"] == "Taipei"
    assert hotel["district"] == "Xinyi"
    assert hotel["adapter"] == "ihg"
    assert hotel["enabled"] is False
    assert hotel["automation_status"] == "browser_snapshot"
    assert "403" in hotel["automation_note"]
    assert "Hotels.com" in hotel["automation_note"]
    assert hotel["priority"] == "high"


def test_new_taipei_high_end_hotels_are_registered_once_with_source_status():
    payload = yaml.safe_load(
        Path("config/hotels.candidates.yaml").read_text(encoding="utf-8")
    )
    hotels = payload["hotels"]
    ids = [hotel["id"] for hotel in hotels]

    assert len(ids) == len(set(ids))
    for hotel_id, district in NEW_TAIPEI_HOTELS.items():
        hotel = next(hotel for hotel in hotels if hotel["id"] == hotel_id)
        assert hotel["city"] == "Taipei"
        assert hotel["district"] == district
        assert hotel["enabled"] is False
        expected_status = (
            "browser_snapshot"
            if hotel_id in {
                "episode_daan_taipei",
                "courtyard_taipei_downtown",
                "hotel_proverbs_taipei",
                "renaissance_taipei_shihlin",
                "doubletree_taipei_zhongshan",
                "howard_plaza_taipei",
            }
            else "skipped"
        )
        assert hotel["automation_status"] == expected_status
        assert hotel["automation_note"]


def test_published_hotel_catalog_contains_all_new_taipei_hotels():
    payload = json.loads(Path("public/data/hotels.json").read_text(encoding="utf-8"))
    ids = {hotel["id"] for hotel in payload["hotels"]}

    assert set(NEW_TAIPEI_HOTELS) | {"intercontinental_taipei"} <= ids
    assert len(payload["hotels"]) == 81


def test_published_catalog_matches_registered_source_ids():
    source_ids = set()
    for source in (
        Path("config/hotels.daily.yaml"),
        Path("config/hotels.candidates.yaml"),
    ):
        rows = yaml.safe_load(source.read_text(encoding="utf-8"))["hotels"]
        ids = [row["id"] for row in rows]
        assert len(ids) == len(set(ids)), source
        source_ids.update(ids)

    catalog = json.loads(Path("public/data/hotels.json").read_text(encoding="utf-8"))
    catalog_ids = {hotel["id"] for hotel in catalog["hotels"]}

    assert catalog_ids == source_ids


def test_published_catalog_matches_registered_operational_metadata():
    registered = {}
    for source in (
        Path("config/hotels.daily.yaml"),
        Path("config/hotels.candidates.yaml"),
    ):
        rows = yaml.safe_load(source.read_text(encoding="utf-8"))["hotels"]
        for row in rows:
            registered[row["id"]] = {**registered.get(row["id"], {}), **row}

    catalog = json.loads(Path("public/data/hotels.json").read_text(encoding="utf-8"))
    published = {hotel["id"]: hotel for hotel in catalog["hotels"]}
    operational_fields = (
        "booking_url",
        "adapter",
        "automation_status",
        "automation_note",
        "priority",
        "market_scope",
        "collection_frequency",
    )

    for hotel_id, expected in registered.items():
        for field in operational_fields:
            if field in expected:
                assert published[hotel_id][field] == expected[field], (hotel_id, field)


def test_published_hotel_sources_do_not_label_candidates_permanently_unsupported():
    visible_sources = (
        Path("public/data/hotels.json"),
        Path("public/data/hotel_profiles.json"),
        Path("public/index.html"),
    )
    banned_phrases = (
        "暫不支援",
        "尚未支援",
        "currently unsupported",
        "previously unsupported",
        "not automatable",
        "現在未対応",
        "自動取得対象外",
    )

    for source in visible_sources:
        content = source.read_text(encoding="utf-8").lower()
        assert all(phrase.lower() not in content for phrase in banned_phrases), source


def test_location_tracking_is_derived_from_catalog(tmp_path):
    target = tmp_path / "hotel_locations.json"
    target.write_text(
        json.dumps({
            "updated_at": "old",
            "locations": [
                {"hotel_id": "a", "daily_tracked": False},
                {"hotel_id": "b", "daily_tracked": True},
            ],
        }),
        encoding="utf-8",
    )
    sync_location_tracking(
        [{"id": "a", "enabled": True}, {"id": "b", "enabled": False}],
        target,
    )
    locations = json.loads(target.read_text(encoding="utf-8"))["locations"]
    assert {row["hotel_id"]: row["daily_tracked"] for row in locations} == {
        "a": True,
        "b": False,
    }


def test_every_sourced_opening_year_is_valid_without_inferring_unknown_years():
    source = yaml.safe_load(
        Path("config/hotel_openings.yaml").read_text(encoding="utf-8")
    )["hotels"]
    payload = json.loads(Path("public/data/hotels.json").read_text(encoding="utf-8"))
    source_by_id = {hotel["id"]: hotel for hotel in source}
    published_by_id = {hotel["id"]: hotel for hotel in payload["hotels"]}

    assert set(source_by_id) <= set(published_by_id)
    assert len(source_by_id) == 68
    assert all(1900 <= hotel["opened_year"] <= 2026 for hotel in source)
    assert all(
        published_by_id[hotel_id]["opened_year"] == opening["opened_year"]
        for hotel_id, opening in source_by_id.items()
    )


def test_published_location_cache_exactly_covers_registered_hotels():
    catalog = json.loads(Path("public/data/hotels.json").read_text(encoding="utf-8"))
    locations = json.loads(
        Path("public/data/hotel_locations.json").read_text(encoding="utf-8")
    )

    catalog_ids = {hotel["id"] for hotel in catalog["hotels"]}
    location_ids = {location["hotel_id"] for location in locations["locations"]}
    assert len(catalog_ids) == len(catalog["hotels"]) == 81
    assert len(location_ids) == len(locations["locations"]) == 81
    assert location_ids == catalog_ids


def test_episode_hotels_keep_official_profiles_and_source_status():
    catalog = json.loads(Path("public/data/hotels.json").read_text(encoding="utf-8"))["hotels"]
    profiles = json.loads(
        Path("public/data/hotel_profiles.json").read_text(encoding="utf-8")
    )["profiles"]
    hotels = {row["id"]: row for row in catalog}
    profile_by_id = {row["hotel_id"]: row for row in profiles}

    for hotel_id, inventory, room_types in (
        ("episode_daan_taipei", 136, 10),
        ("episode_hsinchu", 140, 7),
    ):
        assert hotels[hotel_id]["enabled"] is False
        expected_status = "browser_snapshot" if hotel_id == "episode_daan_taipei" else "skipped"
        assert hotels[hotel_id]["automation_status"] == expected_status
        assert profile_by_id[hotel_id]["room_inventory"] == inventory
        assert len(profile_by_id[hotel_id]["room_snapshot"]["rooms"]) == room_types
        assert profile_by_id[hotel_id]["room_snapshot"]["source_type"] == "official"


def test_published_catalog_contains_hotel_royal_hsinchu_manual_link():
    payload = json.loads(Path("public/data/hotels.json").read_text(encoding="utf-8"))
    hotel = next(item for item in payload["hotels"] if item["id"] == "hotel_royal_hsinchu")

    assert hotel["city"] == "Hsinchu"
    assert hotel["enabled"] is True
    assert hotel["automation_status"] == "verified"
    assert hotel["adapter"] == "ec_hotel_v4"
    assert "+30 and +60 days" in hotel["automation_note"]
    assert "Promoted to daily tracking" in hotel["automation_note"]
    assert "webhotel-v4/0232" in hotel["booking_url"]


def test_published_catalog_contains_gaia_as_verified_daily_hotel():
    payload = json.loads(Path("public/data/hotels.json").read_text(encoding="utf-8"))
    hotel = next(item for item in payload["hotels"] if item["id"] == "the_gaia_taipei")

    assert hotel["district"] == "Beitou"
    assert hotel["enabled"] is True
    assert hotel["automation_status"] == "verified"
    assert "Official SiteMinder daily tracking remains active" in hotel["automation_note"]
    assert "Hotels.com/Expedia" in hotel["automation_note"]


def test_published_catalog_contains_miramar_with_public_ota_coverage():
    payload = json.loads(Path("public/data/hotels.json").read_text(encoding="utf-8"))
    hotel = next(item for item in payload["hotels"] if item["id"] == "miramar_garden_taipei")

    assert hotel["district"] == "Zhongshan"
    assert hotel["enabled"] is False
    assert hotel["automation_status"] == "browser_snapshot"
    assert "403" in hotel["automation_note"]
    assert "Hotels.com" in hotel["automation_note"]


def test_published_catalog_records_okura_official_and_ota_coverage():
    payload = json.loads(Path("public/data/hotels.json").read_text(encoding="utf-8"))
    hotel = next(item for item in payload["hotels"] if item["id"] == "okura_prestige_taipei")

    assert hotel["enabled"] is True
    assert hotel["automation_status"] == "verified"
    assert "Official Okura daily tracking remains active" in hotel["automation_note"]
    assert "Hotels.com/Expedia" in hotel["automation_note"]


def test_published_catalog_records_palais_official_and_ota_coverage():
    payload = json.loads(Path("public/data/hotels.json").read_text(encoding="utf-8"))
    hotel = next(item for item in payload["hotels"] if item["id"] == "palais_de_chine")

    assert hotel["enabled"] is True
    assert hotel["automation_status"] == "verified"
    assert "Official GoBooking daily tracking remains active" in hotel["automation_note"]
    assert "Hotels.com/Expedia" in hotel["automation_note"]


def test_published_catalog_records_gracery_multi_ota_coverage():
    payload = json.loads(Path("public/data/hotels.json").read_text(encoding="utf-8"))
    hotel = next(item for item in payload["hotels"] if item["id"] == "hotel_gracery_taipei")
    registry = yaml.safe_load(
        Path("config/hotels.candidates.yaml").read_text(encoding="utf-8")
    )
    candidate = next(
        item for item in registry["hotels"] if item["id"] == "hotel_gracery_taipei"
    )

    assert hotel["enabled"] is False
    assert hotel["automation_status"] == candidate["automation_status"]
    assert hotel["automation_note"] == candidate["automation_note"]
    assert hotel["automation_status"] == "blocked_http_403_captcha"
    assert "Booking.com plus Hotels.com/Expedia" in hotel["automation_note"]
    assert "strict canonical comparison" in hotel["automation_note"]
    assert "HTTP 403" in hotel["automation_note"]
    assert "captcha-delivery challenge" in hotel["automation_note"]
    assert "No bypass was attempted" in hotel["automation_note"]


def test_published_catalog_records_mitsui_multi_ota_coverage():
    payload = json.loads(Path("public/data/hotels.json").read_text(encoding="utf-8"))
    hotel = next(
        item for item in payload["hotels"]
        if item["id"] == "mitsui_garden_taipei_zhongxiao"
    )

    assert hotel["enabled"] is True
    assert hotel["automation_status"] == "verified"
    assert "Booking.com plus Hotels.com/Expedia" in hotel["automation_note"]
    assert "six complete refundable two-adult" in hotel["automation_note"]


def test_published_catalog_records_landis_multi_ota_and_lounge_evidence():
    payload = json.loads(Path("public/data/hotels.json").read_text(encoding="utf-8"))
    hotel = next(item for item in payload["hotels"] if item["id"] == "the_landis_taipei")

    assert hotel["enabled"] is False
    assert hotel["automation_status"] == "browser_snapshot"
    assert "Booking.com plus Hotels.com/Expedia" in hotel["automation_note"]
    assert "Proust Lounge access" in hotel["automation_note"]


def test_published_catalog_records_grand_hilai_kaohsiung_ota_coverage():
    payload = json.loads(Path("public/data/hotels.json").read_text(encoding="utf-8"))
    hotel = next(
        item for item in payload["hotels"]
        if item["id"] == "grand_hilai_kaohsiung"
    )

    assert hotel["enabled"] is True
    assert hotel["automation_status"] == "verified"
    assert "Official daily tracking remains active" in hotel["automation_note"]
    assert "Hotels.com/Expedia" in hotel["automation_note"]


def test_voco_chiayi_is_listed_without_daily_rates_and_shihlin_remains_upcoming():
    public = Path("public/data")
    hotels = json.loads((public / "hotels.json").read_text(encoding="utf-8"))["hotels"]
    hotel = next(item for item in hotels if item["id"] == "voco_chiayi")
    assert (hotel["city"], hotel["district"], hotel["enabled"]) == ("Chiayi", "West", False)
    assert "/voco/" in hotel["booking_url"]
    assert hotel["booking_url"] in hotel["source_urls"]
    latest = json.loads((public / "latest_details/index.json").read_text(encoding="utf-8"))
    assert all(item["hotel_id"] != "voco_chiayi" for item in latest["hotels"])
    upcoming = json.loads((public / "upcoming_hotels.json").read_text(encoding="utf-8"))["hotels"]
    assert any(item["id"] == "voco_taipei_shihlin" and item["opening_status"] == "upcoming"
               for item in upcoming)



def test_upcoming_mitsui_and_lukang_keep_dated_planning_evidence_separate_from_rates():
    data = Path("public/data")
    upcoming = json.loads((data / "upcoming_hotels.json").read_text(encoding="utf-8"))["hotels"]
    by_id = {hotel["id"]: hotel for hotel in upcoming}
    mitsui = by_id["mitsui_garden_taipei_dunhua_north"]
    indigo = by_id["hotel_indigo_lukang"]
    assert mitsui["planned_rooms"] is None
    assert "185" in mitsui["project_highlights_zh"][1]
    assert "472" in mitsui["project_highlights_zh"][1]
    assert indigo["planned_rooms"] == 115
    assert "2028" in indigo["expected_opening_zh"]
    assert "Neighborhood café" in indigo["planned_facilities"]

    ids = {mitsui["id"], indigo["id"]}
    registered = json.loads((data / "hotels.json").read_text(encoding="utf-8"))["hotels"]
    latest = json.loads((data / "latest_details/index.json").read_text(encoding="utf-8"))["hotels"]
    assert not ids.intersection(hotel["id"] for hotel in registered)
    assert not ids.intersection(hotel["hotel_id"] for hotel in latest)
    for hotel in (mitsui, indigo, by_id["voco_taipei_shihlin"]):
        assert hotel["opening_status"] == "upcoming"
        assert any(item["source_type"] == "field_report" for item in hotel["planning_evidence"])
        for item in hotel["planning_evidence"]:
            assert item["source_url"] in hotel["source_urls"]
            assert len(item["published_at"]) == 10
            assert all(item[f"note_{lang}"] for lang in ("zh", "en", "ja"))


def test_upcoming_ihg_projects_preserve_confirmed_inventory_and_site_precision():
    data = Path("public/data")
    upcoming = json.loads((data / "upcoming_hotels.json").read_text(encoding="utf-8"))
    hotels = {hotel["id"]: hotel for hotel in upcoming["hotels"]}
    pins = json.loads((data / "upcoming_hotel_locations.json").read_text(encoding="utf-8"))
    locations = {point["hotel_id"]: point for point in pins["locations"]}

    pingtung = hotels["holiday_inn_pingtung_city_center"]
    assert pingtung["planned_rooms"] == 159
    assert (pingtung["planned_room_size_min_sqm"], pingtung["planned_room_size_max_sqm"]) == (26, 54)
    assert "館內目前無餐廳" in pingtung["project_highlights_zh"][-1]
    assert locations[pingtung["id"]]["accuracy"] == "project_site"

    taitung = hotels["crowne_plaza_taitung_zhiben_hot_spring"]
    assert taitung["planned_rooms"] is None
    assert not taitung["planned_facilities"]
    assert locations[taitung["id"]]["accuracy"] == "announced_area_approximation"

    latest = json.loads((data / "latest_details/index.json").read_text(encoding="utf-8"))
    live_ids = {hotel["hotel_id"] for hotel in latest["hotels"]}
    for hotel in (pingtung, taitung):
        assert hotel["opening_status"] == "upcoming"
        assert hotel["id"] not in live_ids
        assert locations[hotel["id"]]["coordinate_source_url"] in hotel["source_urls"]
        evidence, = hotel["planning_evidence"]
        assert evidence["source_type"] == "official"
        assert evidence["published_at"] == "2026-08-18"
        assert evidence["source_url"] in hotel["source_urls"]
        assert all(evidence[f"note_{lang}"] for lang in ("zh", "en", "ja"))
