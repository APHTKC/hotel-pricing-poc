import json
from pathlib import Path

from services.hotel_profile_quality import build_hotel_profile_quality


def _profile(hotel_id="hotel-a", *, verified_at="2026-10-01"):
    return {
        "hotel_id": hotel_id,
        "verified_at": verified_at,
        "stay_times": {
            "check_in": "15:00",
            "check_out": "11:00",
            "source_type": "official",
            "source_url": "https://example.com/stay",
        },
        "room_inventory": 100,
        "restaurants": [{"name": "Restaurant"}],
        "facilities": {"pool": True, "fitness": False},
        "lounge": {"available": False},
        "room_snapshot": {
            "observed_at": "2026-10-01",
            "source_type": "official",
            "source_url": "https://example.com/rooms",
            "rooms": [
                {
                    "name_zh": "豪華客房",
                    "name_en": "Deluxe Room",
                    "name_ja": "デラックスルーム",
                    "size_sqm": 40,
                }
            ],
        },
        "source_urls": ["https://example.com/hotel"],
    }


def test_profile_quality_counts_only_explicit_evidence():
    complete = _profile()
    complete["michelin_restaurants"] = [
        {
            "name": "Restaurant",
            "guide_year": 2026,
            "distinction": "one_star",
            "verified_at": "2026-10-01",
            "source_url": "https://guide.michelin.com/example",
        },
        {"name": "Incomplete entry", "distinction": "selected"},
    ]
    incomplete = _profile("hotel-b", verified_at="2026-08-01")
    incomplete.pop("stay_times")
    incomplete["lounge"] = {}
    incomplete["room_snapshot"]["rooms"][0]["name_ja"] = None
    incomplete["room_snapshot"]["rooms"][0].pop("size_sqm")

    report = build_hotel_profile_quality(
        {"updated_at": "2026-10-15", "profiles": [complete, incomplete]}
    )

    assert report["as_of"] == "2026-10-15"
    assert report["profile_count"] == 2
    assert report["room_count"] == 2
    assert report["profile_coverage"]["monthly_review_current"]["count"] == 1
    assert report["profile_coverage"]["stay_times_sourced"]["count"] == 1
    assert report["profile_coverage"]["lounge_status_explicit"]["count"] == 1
    assert report["room_coverage"]["trilingual_names"]["count"] == 1
    assert report["room_coverage"]["area_documented"]["count"] == 1
    assert report["facility_evidence"]["pool"]["count"] == 2
    assert report["facility_evidence"]["spa"]["count"] == 0
    assert report["michelin"]["restaurant_count"] == 1
    assert report["michelin"]["hotel_count"] == 1
    assert report["michelin"]["latest_guide_year"] == 2026
    assert report["michelin"]["distinction_counts"] == {"one_star": 1}
    assert report["hotels"][0]["hotel_id"] == "hotel-b"
    assert "stay_times_sourced" in report["hotels"][0]["missing_evidence"]


def test_profile_quality_uses_latest_source_evidence_date_deterministically():
    older = _profile("hotel-old", verified_at="2026-09-01")
    newer = _profile("hotel-new", verified_at="2026-10-10")

    report = build_hotel_profile_quality(
        {"updated_at": "2026-10-01", "profiles": [older, newer]}, review_days=31
    )

    assert report["as_of"] == "2026-10-10"
    assert report["profile_coverage"]["monthly_review_current"]["count"] == 1
    old_row = next(row for row in report["hotels"] if row["hotel_id"] == "hotel-old")
    assert old_row["review_age_days"] == 39
    assert "monthly_review_current" in old_row["missing_evidence"]


def test_priority_central_taiwan_profiles_have_official_stay_times():
    payload = json.loads(
        Path("public/data/hotel_profiles.json").read_text(encoding="utf-8")
    )
    profiles = {item["hotel_id"]: item for item in payload["profiles"]}
    expected = {
        "grand_hilai_kaohsiung": ("15:00", "11:00", "grand-hilai.com"),
        "hotel_nikko_kaohsiung": ("15:00", "12:00", "nikkokaohsiung.com"),
        "intercontinental_kaohsiung": ("15:00", "12:00", "ihg.com"),
        "hoshinoya_guguan": ("15:00", "12:00", "hoshinoresorts.com"),
        "sheraton_hsinchu": ("16:00", "11:00", "marriott.com"),
        "windsor_taichung": ("16:00", "11:00", "windsortaiwan.com"),
        "kaohsiung_marriott": ("15:00", "12:00", "marriott.com"),
        "mu_jiaoxi_reserve": ("15:00", "11:00", "muhotels.com"),
        "wyndham_sun_moon_lake": ("15:00", "11:00", "ezhotel.cloud"),
        "the_lalu_sun_moon_lake": ("14:30", "12:00", "thelalu.com.tw"),
    }

    for hotel_id, (check_in, check_out, source_host) in expected.items():
        stay_times = profiles[hotel_id]["stay_times"]
        assert stay_times["check_in"] == check_in
        assert stay_times["check_out"] == check_out
        assert stay_times["source_type"] == "official"
        assert source_host in stay_times["source_url"]


def test_committed_profile_quality_has_complete_sourced_stay_times():
    profiles = json.loads(
        Path("public/data/hotel_profiles.json").read_text(encoding="utf-8")
    )
    report = build_hotel_profile_quality(profiles)
    lalu_row = next(
        hotel
        for hotel in report["hotels"]
        if hotel["hotel_id"] == "the_lalu_sun_moon_lake"
    )
    episode = next(
        profile
        for profile in profiles["profiles"]
        if profile["hotel_id"] == "episode_daan_taipei"
    )
    fuhsing = next(
        profile
        for profile in profiles["profiles"]
        if profile["hotel_id"] == "tango_hotel_taipei_fuhsing"
    )
    changan = next(
        profile
        for profile in profiles["profiles"]
        if profile["hotel_id"] == "k_hotel_taipei_changan"
    )
    united = next(
        profile
        for profile in profiles["profiles"]
        if profile["hotel_id"] == "united_hotel_taipei"
    )
    eslite = next(
        profile
        for profile in profiles["profiles"]
        if profile["hotel_id"] == "eslite_hotel"
    )
    w_taipei = next(
        profile
        for profile in profiles["profiles"]
        if profile["hotel_id"] == "w_taipei"
    )
    millennium = next(
        profile
        for profile in profiles["profiles"]
        if profile["hotel_id"] == "millennium_taichung"
    )
    the_lin = next(
        profile
        for profile in profiles["profiles"]
        if profile["hotel_id"] == "the_lin_taichung"
    )
    tai_urban = next(
        profile
        for profile in profiles["profiles"]
        if profile["hotel_id"] == "tai_urban_resort"
    )

    assert "stay_times_sourced" not in lalu_row["missing_evidence"]
    assert episode["stay_times"] == {
        "check_in": "15:00",
        "check_out": "12:00",
        "source_type": "gds_directory",
        "source_url": "https://www.travelweekly.com/Hotels/Taipei-Taiwan/EPISODE-Daan-Taipei-p59542287",
        "observed_at": "2026-11-09",
    }
    assert fuhsing["room_inventory"] == 70
    assert fuhsing["stay_times"] == {
        "check_in": "16:00",
        "check_out": "11:00",
        "source_type": "official",
        "source_url": "https://fh.tango-hotels.com/_tw/06faq/faq.php",
    }
    assert len(fuhsing["room_snapshot"]["rooms"]) == 9
    assert {room["size_sqm"] for room in fuhsing["room_snapshot"]["rooms"]} == {
        23,
        26,
        33,
        39,
    }
    assert fuhsing["service_charge_source_type"] == "pending"
    assert changan["room_inventory"] == 103
    assert changan["stay_times"] == {
        "check_in": "15:00",
        "check_out": "12:00",
        "source_type": "official",
        "source_url": "https://changan.khotels.com.tw/zh-TW/about-us",
    }
    assert changan["service_charge_percent"] is None
    assert changan["service_charge_source_type"] == "pending"
    assert len(changan["room_snapshot"]["rooms"]) == 5
    assert {room["size_sqm"] for room in changan["room_snapshot"]["rooms"]} == {
        26,
        30,
        46,
    }
    assert all(
        room["name_zh"] and room["name_en"] and room["name_ja"]
        for room in changan["room_snapshot"]["rooms"]
    )
    assert united["room_inventory"] == 228
    assert united["stay_times"] == {
        "check_in": "15:00",
        "check_out": "12:00",
        "source_type": "official_booking",
        "source_url": "https://hotel.gobooking.com.tw/zh-TW/UNITED-TP/Booking",
    }
    assert united["service_charge_percent"] is None
    assert united["service_charge_source_type"] == "pending"
    assert len(united["room_snapshot"]["rooms"]) == 9
    assert {room["size_sqm"] for room in united["room_snapshot"]["rooms"]} == {
        26,
        30,
        33,
        53,
    }
    assert all(
        room["name_zh"] and room["name_en"] and room["name_ja"]
        for room in united["room_snapshot"]["rooms"]
    )
    assert eslite["verified_at"] == "2026-12-14"
    assert eslite["room_inventory"] == 104
    assert eslite["lounge"] == {
        "available": True,
        "name": "The Lounge",
        "kind": "lobby_lounge",
        "source_type": "official",
        "source_url": "https://www.eslitehotel.com/restaurant/the-lounge/",
        "observed_at": "2026-12-14",
    }
    assert eslite["facilities"] == {
        "pool": None,
        "fitness": True,
        "spa": None,
        "sauna": None,
        "steam_room": None,
    }
    assert "06:00" in eslite["facility_notes"]["en"]
    assert "22:00" in eslite["facility_notes"]["en"]
    assert "24-hour" not in eslite["facility_notes"]["en"]
    eslite_rooms = eslite["room_snapshot"]["rooms"]
    assert len(eslite_rooms) == 5
    assert sum(room["room_count"] for room in eslite_rooms) == 104
    assert {
        room["name_en"]: room["name_ja"]
        for room in eslite_rooms
        if room["name_en"] != "Family Suite"
    } == {
        "Deluxe": "デラックスルーム",
        "Studio": "スタジオルーム",
        "Suite": "スイートルーム",
        "Library Suite": "ライブラリールーム",
    }
    assert w_taipei["verified_at"] == "2026-11-12"
    assert w_taipei["lounge"] == {
        "available": True,
        "name": "WOOBAR",
        "kind": "bar_lounge",
    }
    yen = next(
        restaurant
        for restaurant in w_taipei["restaurants"]
        if restaurant["name"] == "YEN Chinese Restaurant"
    )
    assert yen["status"] == "temporarily_closed"
    assert yen["expected_reopening"] == "2027-06"
    w_room_names = {
        room["name_en"]: room["name_ja"]
        for room in w_taipei["room_snapshot"]["rooms"]
    }
    assert w_room_names == {
        "Wonderful Room, 1 King Bed, City View": "ワンダフルルーム・シティビュー・キング1台",
        "Wonderful Room, 2 Double Beds, City View": "ワンダフルルーム・シティビュー・ダブル2台",
        "Fabulous Room, 1 King Bed, City View": "ファビュラスルーム・シティビュー・キング1台",
        "Fabulous Room, 2 Double Beds, City View": "ファビュラスルーム・シティビュー・ダブル2台",
        "Wonderful Room": "ワンダフルルーム",
        "Spectacular Room": "スペクタキュラールーム",
        "Fabulous Room": "ファビュラスルーム",
        "Cool Corner Room": "クールコーナールーム",
        "Fantastic Suite": "Fantastic Suite",
        "Marvelous Suite": "マーヴェラススイート",
        "WOW Suite": "WOWスイート",
        "Extreme WOW Suite": "エクストリームWOWスイート",
    }
    assert millennium["verified_at"] == "2026-11-21"
    assert millennium["room_snapshot"]["observed_at"] == "2026-11-21"
    assert millennium["lounge"]["source_type"] == "official"
    assert millennium["lounge"]["observed_at"] == "2026-11-21"
    assert the_lin["verified_at"] == "2026-11-21"
    assert the_lin["service_charge_source_type"] == "official"
    assert "service_charge_source" not in the_lin
    assert the_lin["lounge"]["source_type"] == "official"
    assert the_lin["room_snapshot"]["observed_at"] == "2026-11-21"
    assert tai_urban["verified_at"] == "2026-11-21"
    assert tai_urban["service_charge_percent"] is None
    assert tai_urban["service_charge_source_type"] == "pending"
    assert tai_urban["lounge"]["source_type"] == "official"
    assert tai_urban["room_snapshot"]["observed_at"] == "2026-11-21"
    assert report["profile_coverage"]["monthly_review_current"] == {
        "count": 16,
        "total": 73,
        "percent": 21.92,
    }
    assert report["profile_coverage"]["all_rooms_have_area"] == {
        "count": 73,
        "total": 73,
        "percent": 100.0,
    }
    assert report["profile_coverage"]["lounge_status_explicit"] == {
        "count": 58,
        "total": 73,
        "percent": 79.45,
    }
    library_suite = next(
        room for room in eslite_rooms if room["name_en"] == "Library Suite"
    )
    assert (library_suite["size_sqm_min"], library_suite["size_sqm_max"]) == (
        89,
        182,
    )
    assert report["profile_coverage"]["stay_times_sourced"] == {
        "count": 73,
        "total": 73,
        "percent": 100.0,
    }


def test_sheraton_hsinchu_lounge_eligibility_and_light_bar_status_are_sourced():
    payload = json.loads(
        Path("public/data/hotel_profiles.json").read_text(encoding="utf-8")
    )
    profile = next(item for item in payload["profiles"] if item["hotel_id"] == "sheraton_hsinchu")
    lounge = profile["lounge"]
    assert lounge["access_source_url"] in profile["source_urls"]
    assert lounge["access_observed_at"] == "2026-12-08"
    assert "可攜一位同行旅客" in lounge["access_zh"]
    assert "one guest" in lounge["access_en"]
    assert "同伴者1名" in lounge["access_ja"]
    light_bar = next(venue for venue in profile["restaurants"] if venue["name"] == "光吧 Light Bar")
    assert light_bar["status"] == "temporarily_closed"
    assert light_bar["source_type"] == "official"
    assert light_bar["source_url"] in profile["source_urls"]
    assert "expected_reopening" not in light_bar


def test_gracery_taipei_stay_and_parking_terms_have_official_sources():
    payload = json.loads(
        Path("public/data/hotel_profiles.json").read_text(encoding="utf-8")
    )
    profile = next(
        item for item in payload["profiles"] if item["hotel_id"] == "hotel_gracery_taipei"
    )
    assert profile["stay_times"]["source_url"] == "https://tw.gracery.com/taipei/faq/"
    assert "https://tw.gracery.com/taipei/access/" in profile["source_urls"]
    assert profile.get("service_charge_percent") is None
    for language in ("zh", "en", "ja"):
        policy = profile["stay_times"]["notes"][language]
        parking = profile["facility_notes"][language]
        assert "80%" in policy and "100%" in policy
        assert "175" in parking and "350" in parking and "QR" in parking


def test_solaria_contract_evidence_keeps_the_service_charge_percentage_pending():
    payload = json.loads(Path("public/data/hotel_profiles.json").read_text(encoding="utf-8"))
    profile = next(
        item for item in payload["profiles"] if item["hotel_id"] == "solaria_nishitetsu_taipei"
    )
    assert profile["service_charge_percent"] is None
    assert profile["service_charge_source_type"] == "pending"
    assert profile["service_charge_source_url"].endswith("/tw/accommodation-contract.html")
    assert profile["service_charge_source_url"] in profile["source_urls"]
    for language in ("zh", "en", "ja"):
        assert "12" in profile[f"service_charge_note_{language}"]
        assert "18" in profile["facility_notes"][language]


def test_courtyard_downtown_december_notice_preserves_normal_lounge_hours():
    payload = json.loads(Path("public/data/hotel_profiles.json").read_text(encoding="utf-8"))
    profile = next(
        item for item in payload["profiles"] if item["hotel_id"] == "courtyard_taipei_downtown"
    )
    assert (
        "https://www.courtyardtaipeidowntown.com.tw/news-detail/HotelNotice/"
        in profile["source_urls"]
    )
    assert profile["lounge"]["hours"] == "10:30–22:00"
    for language in ("zh", "en", "ja"):
        lounge = profile["lounge"][f"access_{language}"]
        facilities = profile["facility_notes"][language]
        assert "14:00" in lounge and "THE Lounge" in lounge
        assert "Drift Lounge & Bar" in facilities and "14:00" in facilities



def test_capella_glasshouse_lists_each_official_venue_separately():
    payload = json.loads(Path("public/data/hotel_profiles.json").read_text(encoding="utf-8"))
    capella = next(row for row in payload["profiles"] if row["hotel_id"] == "capella_taipei")
    venues = {row["name"]: row for row in capella["restaurants"]}
    assert "The Glasshouse" not in venues
    for venue, floor in (("Tilt", "1 樓"), ("Cooper", "2 樓"), ("Playback", "地下 1 樓")):
        assert venues[venue]["type_zh"].startswith(floor)
        assert venues[venue]["type_en"] and venues[venue]["type_ja"]
        assert venues[venue]["source_type"] == "official"
        assert venues[venue]["source_url"] == "https://capellahotels.com/zh-tc/capella-taipei/the-glasshouse"
    assert capella["lounge"]["name"] == "Capella Living Room"
    assert capella["service_charge_source_type"] == "pending"



def test_capella_official_category_inventory_does_not_allocate_view_subtypes():
    payload = json.loads(Path("public/data/hotel_profiles.json").read_text(encoding="utf-8"))
    capella = next(row for row in payload["profiles"] if row["hotel_id"] == "capella_taipei")
    snapshot = capella["room_snapshot"]
    groups = snapshot["inventory_by_category"]
    assert groups["source_type"] == "official"
    assert groups["source_url"] == snapshot["source_url"]
    counts = {row["name_en"]: row["room_count"] for row in groups["categories"]}
    assert counts == {
        "Superior Rooms": 34, "Deluxe Rooms": 28, "Premier Rooms": 12,
        "Pool Terrace Rooms": 4, "Deluxe Suites": 4, "Pool Terrace Suites": 2, "Capella Suites": 2,
    }
    assert sum(counts.values()) == capella["room_inventory"] == 86
    exact = {row["name_en"]: row["room_count"] for row in snapshot["rooms"] if "room_count" in row}
    assert exact == {"Capella Suite": 2}



def test_shangrila_publishes_official_room_counts_without_double_counting_connecting_rooms():
    payload = json.loads(Path("public/data/hotel_profiles.json").read_text(encoding="utf-8"))
    profile = next(row for row in payload["profiles"] if row["hotel_id"] == "shangrila_taipei")
    snapshot = profile["room_snapshot"]
    counts = {row["name_en"]: row["room_count"] for row in snapshot["rooms"] if "room_count" in row}
    assert len(counts) == 12 and sum(counts.values()) == profile["room_inventory"] == 420
    assert counts["Horizon Premier Room"] == 14
    assert "Two Deluxe Rooms Inter-Connecting" not in counts
    assert "Plaza Suite with adjoining Superior Twin Room" not in counts
    assert snapshot["room_count_evidence"]["source_type"] == "official"
    assert snapshot["room_count_evidence"]["source_url"] in profile["source_urls"]
    assert all("58" in snapshot[f"count_note_{lang}"] and "60" in snapshot[f"count_note_{lang}"]
               for lang in ("zh", "en", "ja"))


def test_mandarin_oriental_inventory_preserves_official_room_and_suite_totals():
    payload = json.loads(Path("public/data/hotel_profiles.json").read_text(encoding="utf-8"))
    profile = next(row for row in payload["profiles"] if row["hotel_id"] == "mo_taipei")
    snapshot = profile["room_snapshot"]
    inventory = snapshot["inventory_by_category"]
    assert inventory["source_type"] == "official"
    assert inventory["source_url"] == "https://www.mandarinoriental.com/en/taipei/songshan/about"
    counts = {row["name_en"]: row["room_count"] for row in inventory["categories"]}
    assert counts == {"Guest Rooms": 256, "Suites": 47}
    assert sum(counts.values()) == profile["room_inventory"] == 303
    assert all("room_count" not in row for row in snapshot["rooms"])


def test_indigo_official_suite_count_does_not_assign_counts_to_individual_types():
    payload = json.loads(Path("public/data/hotel_profiles.json").read_text(encoding="utf-8"))
    profile = next(row for row in payload["profiles"] if row["hotel_id"] == "indigo_taipei_north")
    snapshot = profile["room_snapshot"]
    inventory = snapshot["inventory_by_category"]
    assert profile["room_inventory"] == 149
    assert [(row["name_en"], row["room_count"]) for row in inventory["categories"]] == [("Suites", 9)]
    assert inventory["source_type"] == "official"
    assert inventory["source_url"] in profile["source_urls"]
    assert all("room_count" not in row for row in snapshot["rooms"])
    assert [row["type_en"] for row in profile["restaurants"]] == ["Thai seafood buffet", "Cocktail bar"]
    assert all(row["source_type"] == "official" and row["source_url"] in profile["source_urls"]
               for row in profile["restaurants"])


def test_resonance_opening_inventory_preserves_category_scope_and_provenance():
    payload = json.loads(Path("public/data/hotel_profiles.json").read_text(encoding="utf-8"))
    hotel = next(row for row in payload["profiles"] if row["hotel_id"] == "hotel_resonance_taipei")
    inventory = hotel["room_snapshot"]["inventory_by_category"]
    assert inventory["source_type"] == "dated_media"
    assert inventory["published_at"] == "2020-12-03"
    assert inventory["source_url"] in hotel["source_urls"]
    assert hotel["room_inventory_evidence"]["source_type"] == "official"
    counts = {row["name_en"]: row["room_count"] for row in inventory["categories"]}
    assert counts == {"Guest Rooms": 118, "Corner Rooms": 41, "Deluxe Rooms": 3,
                      "Premium Rooms": 4, "Accessible Rooms": 2, "Times Suites": 7}
    assert sum(counts.values()) == hotel["room_inventory"] == 175
    assert all("room_count" not in row for row in hotel["room_snapshot"]["rooms"])


def test_renaissance_shihlin_profile_review_preserves_verified_inventory_scope():
    payload = json.loads(Path("public/data/hotel_profiles.json").read_text(encoding="utf-8"))
    hotel = next(row for row in payload["profiles"] if row["hotel_id"] == "renaissance_taipei_shihlin")
    assert hotel["room_inventory"] == 104
    inventory = hotel["room_inventory_evidence"]
    assert inventory["source_type"] == "official"
    assert inventory["source_url"] in hotel["source_urls"]
    assert inventory["observed_at"] == hotel["verified_at"] == "2026-12-13"

    snapshot = hotel["room_snapshot"]
    assert snapshot["observed_at"] == hotel["verified_at"]
    assert sorted(room["size_sqm"] for room in snapshot["rooms"]) == [31, 31, 31, 31, 31, 86, 126]
    assert all("room_count" not in room for room in snapshot["rooms"])
    assert len(hotel["restaurants"]) == 4
    assert all(
        entry["source_type"] == "official"
        and entry["source_url"] in hotel["source_urls"]
        and entry["observed_at"] == hotel["verified_at"]
        for entry in hotel["restaurants"]
    )
    assert hotel["facilities"]["spa"] is None
    assert hotel["facilities"]["steam_room"] is None


def test_w_taipei_banquet_capacity_keeps_table_units():
    import json
    from pathlib import Path

    profiles = json.loads(Path("public/data/hotel_profiles.json").read_bytes())["profiles"]
    hotel = next(row for row in profiles if row["hotel_id"] == "w_taipei")
    evidence = hotel["banquet_evidence"]
    assert evidence["source_type"] == "official"
    assert evidence["source_url"] in hotel["source_urls"]
    assert evidence["venue"] == "Mega Room"
    assert evidence["pillar_free"] is True
    assert evidence["area_sqm_greater_than"] == 1038
    assert evidence["chinese_banquet_round_tables"] == 66
    assert all("66" in note for note in hotel["facility_notes"].values())



def test_ic_taipei_local_dining_hours_and_ballroom_sources():
    path = Path(__file__).resolve().parents[1] / "public/data/hotel_profiles.json"
    profiles = json.loads(path.read_bytes())["profiles"]
    ic = next(row for row in profiles if row["hotel_id"] == "intercontinental_taipei")
    venues = {v["name"]: v for v in ic["restaurants"]}
    assert len(venues) == 7
    for v in venues.values():
        assert v["source_url"] == "https://ictaipei.com/dining/"
        assert v["source_url"] in ic["source_urls"]
        assert v["source_type"] == "official"
    for name, day in (("Akira Back", "11"), ("DOSA", "12")):
        assert venues[name]["announced_opening_date"] == f"2026-11-{day}"
        assert venues[name]["announcement_url"] == "https://ictaipei.com/news/"
    for lang, guest, booking in zip(("zh", "en", "ja"), ("僅限住客", "hotel guests only", "宿泊者限定"),
                                    ("僅接受預約", "reservation only", "完全予約制")):
        assert guest in venues["逸匯 Yi Social"][f"type_{lang}"]
        assert booking in venues["DOSA"][f"type_{lang}"]
        assert "08:00–00:00" in venues["NTD Eatery"][f"type_{lang}"]
    assert "Walk-ins only" in venues["Simple Sips"]["type_en"]
    assert ic["banquet_evidence"]["source_url"] == "https://ictaipei.com/meetings/"
    assert ic["banquet_evidence"]["pillar_free_grand_ballroom"] is True


def test_w_taipei_dining_hours_and_facilities_have_separate_official_sources():
    path = Path(__file__).resolve().parents[1] / "public/data/hotel_profiles.json"
    w = next(h for h in json.loads(path.read_bytes())["profiles"] if h["hotel_id"] == "w_taipei")
    venues = {v["name"]: v for v in w["restaurants"]}
    base = "https://www.marriott.com/en-us/hotels/tpewh-w-taipei/"
    for venue in venues.values():
        assert venue["source_type"] == "official"
        assert venue["source_url"] == base + "dining/"
        assert venue["source_url"] in w["source_urls"]
    for lang in ("zh", "en", "ja"):
        seasons = venues["Seasons by olivier e."]["type_" + lang]
        assert all(t in seasons for t in ("06:30–10:00", "06:30–10:30", "12:00–14:30", "12:00–15:00", "18:00–21:30"))
        assert "01:00" in venues["WOOBAR"]["type_" + lang]
        assert "14:00–20:00" in venues["WET® Bar"]["type_" + lang]
        assert "14:00–20:00" not in w["facility_notes"][lang]
    for key in ("pool", "fitness", "spa"):
        evidence = w["facilities_evidence"][key]
        assert evidence["source_type"] == "official"
        assert evidence["source_url"] == base + "overview/"
        assert evidence["source_url"] in w["source_urls"]


def test_fleur_translations_and_mountain_area_variants_stay_scoped_to_official_evidence():
    data = Path(__file__).resolve().parents[1] / "public/data"
    profiles = json.loads((data / "hotel_profiles.json").read_bytes())["profiles"]
    hotel = next(h for h in profiles if h["hotel_id"] == "fleur_de_chine")
    rooms = hotel["room_snapshot"]["rooms"]
    assert len({room["name_ja"] for room in rooms}) == 18
    assert all(r["name_ja"] != r["name_en"] and r["name_ja_source_type"] == "translation" for r in rooms)
    variants = [r for r in rooms if r.get("size_sqm_min") == 42]
    assert {r["name_zh"] for r in variants} == {
        level + kind for level in ("經典", "尊榮") for kind in ("山景家庭房－二中床", "山景和式房")
    }
    for room in variants:
        evidence = room["average_area_evidence"]
        assert evidence["source_url"] in hotel["source_urls"]
        assert evidence["source_url"].endswith("/Packages/Details/FLEXIRATE")
        assert room["size_sqm_max"] == evidence["average_sqm"] == 43
        assert "size_sqm" not in room
    assert next(r for r in rooms if r["name_zh"] == "經典湖景和式房")["size_sqm"] == 42
    dimension = json.loads((data / "room_type_dimension.json").read_bytes())
    published = {r["name_zh"]: r["stable_room_type_id"] for r in dimension["room_types"]
                 if r["hotel_id"] == "fleur_de_chine"}
    assert len(published) == 18
    assert published == {r["name_zh"]: r["stable_room_type_id"] for r in rooms}


def test_taipei_fitness_equipment_and_access_have_property_specific_evidence():
    data = json.loads(Path("public/data/hotel_profiles.json").read_bytes())
    profiles = {profile["hotel_id"]: profile for profile in data["profiles"]}
    for hotel_id, url, terms in (
        ("w_taipei", "https://www.marriott.com/en-us/hotels/tpewh-w-taipei/experiences/",
         ("免費", "no charge", "無料")),
        ("intercontinental_taipei",
         "https://www.ihg.com/intercontinental/hotels/us/en/taipei/tpepi/hoteldetail/amenities",
         ("健身車", "stationary bike", "エアロバイク")),
    ):
        profile = profiles[hotel_id]
        evidence = profile["facilities_evidence"]["fitness_equipment"]
        assert evidence["source_type"] == "official"
        assert evidence["source_url"] == url and url in profile["source_urls"]
        assert profile["facilities"]["fitness"] is True
        for lang, term in zip(("zh", "en", "ja"), terms):
            assert term in profile["facility_notes"][lang]


def test_taipei_banquet_capacities_keep_each_venue_and_layout_separate():
    data = json.loads(Path("public/data/hotel_profiles.json").read_bytes())
    profiles = {profile["hotel_id"]: profile for profile in data["profiles"]}
    for hotel_id, url, venues in (
        ("taipei_marriott", "https://www.marriott.com/en-us/hotels/tpetm-taipei-marriott-hotel/events/",
         {"Grand Ballroom": (1260, 850), "Junior Ballroom": (260, 150)}),
        ("sheraton_grand_taipei", "https://www.marriott.com/en-us/hotels/tpest-sheraton-grand-taipei-hotel/events/",
         {"Grand Ballroom": (2323, 1240), "Joyful Room": (512, 300), "Prosperity Room": (538, 300)}),
        ("shangrila_taipei", "https://www.shangri-la.com/tc/taipei/fareasternplazashangrila/meetings-events/event-spaces/",
         {"遠東宴會廳": (648, 480), "香格里拉宴會廳": (476, 324)}),
        ("regent_taipei", "https://www.regenttaiwan.com/occasions/event-venues",
         {"宴會廳": (888, 600), "萬象廳": (470, 276)}),
        ("mo_taipei", "https://www.mandarinoriental.com/en/taipei/songshan/celebrate",
         {"Grand Ballroom": (960, 780), "Mandarin Ballroom": (500, 336)}),
    ):
        profile = profiles[hotel_id]
        evidence = profile["banquet_evidence"]
        assert evidence["source_type"] == "official"
        assert evidence["source_url"] == url and url in profile["source_urls"]
        if hotel_id == "shangrila_taipei":
            assert url.replace("/tc/", "/") in profile["source_urls"]
        actual = {v["venue"]: (v["area_sqm"], v["banquet_capacity"]) for v in evidence["venues"]}
        for name, dimensions in venues.items():
            assert actual[name] == dimensions
            for lang in ("zh", "en", "ja"):
                assert all(f"{n:,}" in profile["facility_notes"][lang] for n in dimensions)


def test_taipei_intercontinental_dining_fee_is_scoped_to_room_service():
    data = json.loads(Path("public/data/hotel_profiles.json").read_bytes())
    hotel = next(h for h in data["profiles"] if h["hotel_id"] == "intercontinental_taipei")
    dining = hotel["in_room_dining"]
    assert dining["source_type"] == "official"
    assert dining["source_url"] == "https://ictaipei.com/faq/" in hotel["source_urls"]
    assert dining["effective_from"] == "2026-12-01"
    assert dining["service_charge_percent"] == 15
    assert dining["delivery_fee_twd"] == 0
    for lang, scope in (("zh", "客房餐飲"), ("en", "in-room dining"), ("ja", "ルームサービス")):
        note = hotel["facility_notes"][lang]
        assert scope in note and "15%" in note and "NT$350" in note


def test_w_taipei_capacity_chart_preserves_conflicting_area_and_layouts():
    profiles = json.loads(Path("public/data/hotel_profiles.json").read_bytes())["profiles"]
    hotel = next(h for h in profiles if h["hotel_id"] == "w_taipei")
    evidence = hotel["banquet_evidence"]
    assert evidence["source_url"] == "https://www.marriott.com/en-us/hotels/tpewh-w-taipei/events/"
    assert evidence["area_status"] == "conflicting_official_figures"
    assert evidence["area_sqm_greater_than_source"] == "venue_description"
    assert evidence["venues_source"] == "metric_capacity_chart"
    venues = {v["venue"]: v for v in evidence["venues"]}
    assert len(venues) == len(evidence["venues"]) == 10
    assert "u_shape_capacity" not in venues["MEGA"]
    assert venues["MEGA"]["theater_capacity"] == 950
    assert venues["MEGA"]["reception_capacity"] == 900
    assert {k: (v["area_sqm"], v["banquet_capacity"]) for k, v in venues.items()} == {
        "MEGA": (902.7, 804), "GREAT ROOM": (212.6, 168),
        "STUDIO 1": (60.8, 48), "STUDIO 2": (52.3, 48),
        "STUDIO 3": (55.6, 48), "STUDIO 4": (52.3, 48),
        "STRATEGY 1": (97.6, 72), "STRATEGY 2": (51.9, 36),
        "STRATEGY 3": (63, 48), "STRATEGY 4": (63, 48),
    }
    for lang in ("zh", "en", "ja"):
        assert all(value in hotel["facility_notes"][lang] for value in ("1,038", "902.7", "804", "66", "168"))


def test_voco_chiayi_room_sources_and_banquet_units():
    profiles = json.loads(Path("public/data/hotel_profiles.json").read_bytes())["profiles"]
    hotel = next(h for h in profiles if h["hotel_id"] == "voco_chiayi")
    assert hotel["room_inventory"] == 369
    assert hotel["service_charge_percent"] == 10
    assert hotel["lounge"]["available"] is None
    rooms = hotel["room_snapshot"]["rooms"]
    assert len(rooms) == 8
    assert all(set(r["room_evidence"]["name_sources"]) == {"zh", "en", "ja"} for r in rooms)
    assert sum(r.get("size_evidence", {}).get("approximate", False) for r in rooms) == 2
    kids = next(r for r in rooms if r["name_en"] == "2 King Suite Kids Theme")
    assert (kids["size_sqm_min"], kids["size_sqm_max"]) == (50, 60)
    chart = hotel["banquet_evidence"]
    assert chart["overview_max_tables"] == 40
    full, east, west = chart["venues"]
    assert full["chinese_banquet_round_tables"] == 42 and len(full["sections"]) == 7
    assert full["area_ping"] == 201 and "area_sqm" not in full
    assert (east["theater_capacity"], west["theater_capacity"]) == (288, 280)
    assert all("banquet_capacity" not in v for v in chart["venues"])


def test_identical_room_labels_are_reviewable_even_when_all_name_fields_exist():
    hotel = _profile("example")
    hotel["room_snapshot"]["rooms"] = [
        {"name_zh": "套房", "name_en": "Suite", "name_ja": "Suite"},
        {"name_zh": "雙床房", "name_en": "Twin", "name_ja": "ツイン"},
        {},
    ]
    report = build_hotel_profile_quality({"profiles": [hotel]})
    assert report["room_coverage"]["trilingual_names"]["count"] == 2
    assert report["room_coverage"]["identical_ja_en_names"]["count"] == 1
    assert report["hotels"][0]["identical_ja_en_room_count"] == 1
