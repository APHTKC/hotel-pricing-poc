from datetime import date, datetime, timedelta

from config.loader import load_hotels
from scripts.taipei_luxury import coverage, freshness_report, pilot_report, report, source_report

NOW = datetime.fromisoformat("2026-12-18T00:30:00+08:00")
KEY = "mo_taipei"


def quote(**changes):
    row = dict({
        "hotel_id": KEY, "source_platform": "official", "status": "live",
        "adults": 2, "children": 0, "rooms": 1, "nights": 1, "run_id": "current",
        "queried_at": "2026-12-17T16:00:00Z", "check_in": "2026-12-19",
        "total_price": 8000, "currency": "TWD",
    }, **changes)
    row.setdefault("check_out", (date.fromisoformat(row["check_in"]) + timedelta(days=1)).isoformat())
    return row


def test_luxury_thresholds_and_run_isolation():
    rows = [quote(total_price=n) for n in (7999, 8000, 10000, 15000, 20000)]
    rows.append(quote(run_id="prior", check_in="2026-12-20"))
    item = coverage(rows, NOW, "current")[KEY]
    assert item["new"] == 5
    assert len(item["dates"]) == 2
    assert "|2|6|5|3|2|1|" in report({KEY: item}, {KEY: "MO"})


def test_luxury_taipei_cutoff_and_expired_stays():
    rows = [quote(queried_at="2026-12-16T04:30:00Z"),
            quote(queried_at="2026-12-16T04:29:59Z"), quote(check_in="2026-12-18"),
            quote(queried_at="2026-12-17T16:31:00Z"), quote(adults=1), quote(children=1)]
    item = coverage(rows, NOW, "other")[KEY]
    assert item["new"] == 0
    assert item["prices"] == [8000]


def test_luxury_ota_never_fills_official_gaps():
    item = coverage([quote(source_platform="expedia_group"), quote(status="demo")], NOW, "current")[KEY]
    assert item["new"] == 0 and item["official"] is None
    assert "|—|—|—|—|2026-12-18 00:00|" in report({KEY: item}, {KEY: "MO"})


def test_today_leads_exclude_previous_taipei_day_ota_and_duplicate_rooms():
    rows = [quote(), quote(run_id="earlier"), quote(check_in="2026-12-21"),
            quote(check_in="2026-12-25", queried_at="2026-12-17T15:59:59Z"),
            quote(check_in="2026-12-25", source_platform="booking_com")]
    item = coverage(rows, NOW, "current")[KEY]
    assert item["today_leads"] == {1, 3}
    assert len(item["dates"]) == 3
    assert "|MO|1/3|+7、+14|" in report({KEY: item}, {KEY: "MO"}, (1, 7, 14))


def test_today_leads_include_recovery_and_prior_run_without_double_counting():
    rows = [quote(run_id="morning"), quote(check_in="2026-12-25")]
    item = coverage(rows, NOW, "current")[KEY]
    assert item["new"] == 1
    assert "|MO|2/2|已齊全|" in report({KEY: item}, {KEY: "MO"}, (1, 7))


def test_inconsistent_stays_cannot_mark_a_missing_date_covered():
    for source in ("official", "booking_com"):
        rows = [quote(source_platform=source, check_out=end)
                for end in (None, "invalid", "2026-12-19", "2026-12-21")]
        item = coverage(rows, NOW, "current")[KEY]
        assert item["new"] == 0 and not item["today_leads"] and not item["prices"]
        assert item["official"] is None and item["ota"] is None


def test_pilot_report_separates_regular_gaps_from_missing_extra_quotes():
    regular = (1, 7, 14, 30, 60, 90)
    item = coverage([quote()], NOW, "current")[KEY]
    hotels = load_hotels()

    def render():
        return pilot_report({KEY: item}, {KEY: "MO"}, hotels, regular, NOW.date())

    assert "|MO|+45|2027-02-01|常規日期未齊|" in render()
    item["today_leads"].update(regular)
    assert "未取得試行報價" in render()
    item["today_leads"].add(45)
    assert "已有官網報價" in render()


def test_all_taipei_pilots_are_monitored_and_inactive_event_dates_are_omitted():
    hotels = load_hotels()
    stats = coverage([], NOW, "current")
    pilots = [h for h in hotels if h.city == "Taipei" and h.extra_lead_day and h.enabled]
    assert all(h.id in stats for h in pilots)
    result = pilot_report(stats, {k: k for k in stats}, pilots, (1, 7, 14, 30, 60, 90), NOW.date())
    assert "|palais_de_chine|+180|" in result
    assert "|grand_hilai_taipei|+21|2027-01-08|常規日期未齊|0/1|2026-12-18|" in result
    inactive = pilot_report(stats, {k: k for k in stats}, pilots, (1, 7, 14, 30, 60, 90), date(2026, 9, 1))
    assert "grand_hilai_taipei" not in inactive


def test_source_report_uses_current_adapter_and_only_active_cooldowns():
    hotel = next(h for h in load_hotels() if h.id == KEY)
    state = {"last_status": "failed", "last_attempt_at": "2026-12-17T16:00:00Z",
             "cooldown_until": "2026-12-18T16:00:00Z"}
    adapters = {f"{hotel.adapter}:{KEY}": state, f"old:{KEY}": {"last_status": "success"}}
    stats = {KEY: {"today_leads": {1}}}
    result = source_report(stats, {KEY: "MO"}, [hotel], adapters, NOW)
    assert "|MO|失敗|2026-12-18 00:00|2026-12-19 00:00|" in result
    state["cooldown_until"] = NOW.isoformat()
    assert result != source_report(stats, {KEY: "MO"}, [hotel], adapters, NOW)
    assert "|MO|失敗|2026-12-18 00:00|—|" in source_report(stats, {KEY: "MO"}, [hotel], adapters, NOW)


def test_source_report_does_not_mislabel_unscheduled_hotels_as_failures():
    old = {"old:regent_taipei": {"last_status": "failed"}}
    result = source_report({"regent_taipei": {}}, {"regent_taipei": "晶華"}, [], old, NOW)
    assert "|晶華|未納入每日排程|—|—|" in result


def test_week_counts_distinct_taipei_query_days_with_future_stays_only():
    first = quote(queried_at="2026-12-11T16:00:00Z", check_in="2026-12-13")
    rows = [first, first, quote(), quote(queried_at="2026-12-11T15:59:59Z"),
            quote(queried_at="2026-12-13T03:00:00Z", check_in="2026-12-13"),
            quote(queried_at="2026-12-14T03:00:00Z", source_platform="agoda")]
    stats = coverage(rows, NOW, None)
    assert len(stats["capella_taipei"]["missing_days"]) == 7
    assert stats[KEY]["missing_days"] == {date(2026, 12, n) for n in range(13, 18)}
    assert "|MO|2/7|2026-12-13、2026-12-14" in report({KEY: stats[KEY]}, {KEY: "MO"})


def test_luxury_floor_uses_lowest_fresh_direct_quote_per_stay():
    later = "2026-12-20"
    rows = [quote(total_price=17000), quote(run_id="prior", total_price=8000),
            quote(check_in=later, total_price=8001), quote(check_in=later, total_price=9000),
            quote(check_in=later, total_price=5000, source_platform="agoda"),
            quote(check_in=later, total_price=4000, queried_at="2026-12-16T04:29:59Z")]
    for batch in (rows, reversed(rows)):
        item = coverage(batch, NOW, "current")[KEY]
        assert "|MO|1/2|2026-12-20|" in report({KEY: item}, {KEY: "MO"})


def test_luxury_floor_separates_no_quotes_from_no_qualifying_dates():
    for rows, expected in [([], "|MO|—|無資料|"), ([quote()], "|MO|0/1|無|")]:
        item = coverage(rows, NOW, None)[KEY]
        assert expected in report({KEY: item}, {KEY: "MO"})


def test_recent_ota_dates_are_distinct_per_source_and_isolated():
    ota = quote(source_platform="booking_com", queried_at="2026-12-16T16:30:00Z")
    rows = [ota, ota, dict(ota, source_platform="expedia_group"),
            quote(source_platform="agoda", queried_at="2026-12-16T16:29:59Z"),
            quote(source_platform="agoda", check_in="2026-12-18")]
    item = coverage(rows, NOW, "current")[KEY]
    assert item["ota_dates"] == {s: {date(2026, 12, 19)} for s in ("booking_com", "expedia_group")}
    assert not item["prices"] and not item["dates"] and item["new"] == 0
    assert "|MO|booking_com|1|" in report({KEY: item}, {KEY: "MO"})


def test_invalid_ota_prices_do_not_refresh_last_quote():
    rows = [quote(source_platform="booking_com", total_price=p) for p in (None, 0, "NaN")]
    item = coverage(rows, NOW, None)[KEY]
    assert item["ota"] is None
    assert "無符合條件的近期 OTA 報價" in report({KEY: item}, {KEY: "MO"})


def test_source_report_includes_other_daily_core_without_expanding_luxury_stats():
    hotels = load_hotels()
    names = {h.id: h.id for h in hotels}
    stats = {KEY: {}}
    state = {"gobooking:solaria_nishitetsu_taipei": {
        "last_status": "failed", "cooldown_until": "2026-12-18T01:35:00Z"}}
    result = source_report(stats, names, hotels, state, NOW)
    assert "|solaria_nishitetsu_taipei|失敗|—|2026-12-18 09:35|" in result
    assert result.count(f"|{KEY}|") == 1
    assert "united_hotel_taipei" not in result
    taipei, national = result.split("### 全台每日來源最近成功時間")
    assert "windsor_taichung" not in taipei
    assert "windsor_taichung" in national
    assert stats == {KEY: {}}


def test_failed_source_retains_last_success_in_taipei_time():
    hotel = next(h for h in load_hotels() if h.id == KEY)
    record = {"last_status": "failed", "last_success_at": "2026-12-16T18:50:00Z"}
    adapters = {f"{hotel.adapter}:{KEY}": record}
    result = source_report({KEY: {}}, {KEY: "MO"}, [hotel], adapters, NOW)
    assert "|MO|失敗|—|—|2026-12-17 02:50|" in result
    for invalid in (None, "2026-12-17T10:00:00", "2026-12-19T00:00:00Z"):
        record["last_success_at"] = invalid
        assert "|MO|失敗|—|—|—|" in source_report({KEY: {}}, {KEY: "MO"}, [hotel], adapters, NOW)


def test_current_run_cannot_mask_missing_fresh_future_rates_at_taipei_midnight():
    rows = [quote(check_in="2026-12-18", queried_at="2026-12-17T15:59:00Z"),
            quote(queried_at="2026-12-16T04:29:59Z"), quote(run_id="previous")]
    item = coverage(rows, NOW, "current")[KEY]
    assert item["new"] == 0
    assert item["prices"] == [8000]
    assert date(2026, 12, 17) not in item["missing_days"]
    rows.append(quote(queried_at="2026-12-16T04:30:00Z"))
    assert coverage(rows, NOW, "current")[KEY]["new"] == 1


def test_same_stay_sample_counts_each_observed_hotel_once():
    names = {KEY: "MO", "capella_taipei": "嘉佩樂", "regent_taipei": "晶華"}

    def summary(rows):
        stats = coverage(rows, NOW, None)
        return report({key: stats[key] for key in names}, names)

    rows = [quote(total_price=9000), quote(total_price=8000),
            quote(hotel_id="capella_taipei", total_price=8001),
            quote(hotel_id="regent_taipei", source_platform="agoda"),
            quote(check_in="2026-12-20")]
    result = summary(rows)
    assert "|2026-12-19|1/2|嘉佩樂|" in result
    assert "|2026-12-20|0/1|無|" in result
    assert "無符合條件的官網入住日樣本。" in summary([])


def test_source_failures_keep_partial_success_and_separate_weekly_utc_buckets():
    hotels = [h for h in load_hotels() if h.id in {KEY, "united_hotel_taipei"}]
    names = {KEY: "MO", "united_hotel_taipei": "國聯"}
    adapters = {f"{h.adapter}:{h.id}": {"daily": {
        "2026-12-17": {"failures": 1, "successes": 6 if h.id == KEY else 0},
        "2026-12-18": {"failures": 9, "successes": 0},
    }} for h in hotels}
    result = source_report({}, names, hotels, adapters, NOW)
    assert "|daily|mandarin_oriental|1|1|6|MO|" in result
    assert "|weekly|gobooking|1|1|0|國聯|" in result


def test_boolean_counts_do_not_close_official_or_ota_coverage_gaps():
    from jobs.daily_rates import priority_nightly_price

    for invalid in ({"rooms": True}, {"children": False}):
        official = quote(**invalid)
        ota = quote(source_platform="booking_com", **invalid)
        assert priority_nightly_price(official) is None
        item = coverage([official, ota], NOW, "current")[KEY]
        assert item["official"] is None and item["ota"] is None
        assert item["new"] == 0 and len(item["missing_days"]) == 7


def test_priority_floor_counts_distinct_stays_strictly_above_5000():
    rows = [quote(total_price=5000), quote(total_price=9500),
            quote(check_in="2026-12-20", total_price=5001),
            quote(check_in="2026-12-20", total_price=4500, source_platform="agoda")]
    item = coverage(rows, NOW, None)[KEY]
    assert "|MO|0/2|無|1/2|2026-12-20|" in report({KEY: item}, {KEY: "MO"})
    empty = coverage([], NOW, None)[KEY]
    assert "|MO|—|無資料|—|無資料|" in report({KEY: empty}, {KEY: "MO"})


def test_ota_overlap_uses_distinct_stays_and_24_hours_on_both_sides():
    booking = quote(source_platform="booking_com")
    later = "2026-12-20"
    rows = [
        booking, booking, quote(source_platform="booking_com", check_in=later),
        quote(source_platform="expedia_group", check_in=later),
        quote(queried_at="2026-12-16T16:30:00Z"),
        quote(check_in=later, queried_at="2026-12-16T16:29:59Z"),
    ]
    item = coverage(rows, NOW, "current")[KEY]
    assert len(item["dates"]) == 2
    output = report({KEY: item}, {KEY: "MO"})
    assert "|MO|booking_com|2|1|" in output
    assert "|MO|expedia_group|1|0|" in output


def test_empty_only_day_excludes_partial_success_and_unattempted_sources():
    hotel = next(h for h in load_hotels() if h.id == KEY)
    counts = {"attempts": 6, "empty": 6, "successes": 0}
    adapters = {f"{hotel.adapter}:{KEY}": {"daily": {"2026-12-17": counts}}}

    def summary():
        return source_report({}, {KEY: "MO"}, [hotel], adapters, NOW)

    assert "|daily|mandarin_oriental|MO|6|" in summary()
    assert "全台有失敗紀錄" not in summary()
    counts.update(empty=2, successes=4)
    assert "全為空" not in summary()
    counts.update(attempts=0, empty=0, successes=0)
    assert "全為空" not in summary()


def test_weekly_standard_leads_combine_runs_by_taipei_day_and_exclude_extras():
    rows = [
        quote(), quote(), quote(check_in="2026-12-25", run_id="prior"),
        quote(queried_at="2026-12-17T15:59:59Z", check_in="2026-12-18"),
        quote(queried_at="2026-12-16T01:00:00Z", check_in="2026-12-19"),
        quote(queried_at="2026-12-17T15:59:59Z", check_in="2026-12-24", source_platform="agoda"),
    ]
    item = coverage(rows, NOW, "current")[KEY]
    assert "|MO|1|1|5|" in report({KEY: item}, {KEY: "MO"}, (1, 7))


def test_failed_leads_are_numeric_and_scoped_to_current_utc_day():
    hotel = next(h for h in load_hotels() if h.id == KEY)
    adapters = {f"{hotel.adapter}:{KEY}": {"daily": {
        "2026-12-17": {"failures": 3, "successes": 2, "failures_by_lead_days": {"30": 1, "7": 2}},
        "2026-12-18": {"failures": 1, "successes": 0, "failures_by_lead_days": {"60": 1}},
    }}}
    output = source_report({}, {KEY: "MO"}, [hotel], adapters, NOW)
    assert "|daily|mandarin_oriental|MO|+7 天 × 2、+30 天 × 1|" in output
    assert "+60 天" not in output


def test_pilot_week_counts_distinct_query_days_for_exact_lead():
    row = quote(check_in="2027-02-01")
    prior = quote(queried_at="2026-12-17T15:59:59Z", check_in="2027-01-31")
    stats = coverage([row, row, prior, dict(prior, source_platform="agoda")], NOW, "current")
    output = pilot_report({KEY: stats[KEY]}, {KEY: "MO"}, load_hotels(), (1, 7, 30, 60), NOW.date())
    assert "|已有官網報價|2/7|2026-12-12、2026-12-13、2026-12-14、2026-12-15、2026-12-16|" in output


def test_event_week_survives_an_inactive_day_without_showing_a_false_arrival():
    key = "grand_hilai_taipei"
    now = NOW + timedelta(days=4)
    row = quote(hotel_id=key, check_in="2027-01-08")
    item = coverage([row], now, "current")[key]
    output = pilot_report({key: item}, {key: "H"}, load_hotels(), (1, 7, 14, 30, 60, 90), now.date())
    assert "|H|+21|—|今日不適用|1/3|2026-12-19、2026-12-20|" in output
    assert "2027-01-12" not in output


def test_synxis_summary_keeps_partial_stage_evidence_by_stay_lead():
    hotel = next(h for h in load_hotels() if h.id == "mitsui_garden_taipei_zhongxiao")
    counts = {
        "failures": 4, "successes": 1, "failures_by_lead_days": {"7": 3, "1": 1},
        "failure_stages_by_lead_days": {"7": {"price": 1, "room_cards": 1}, "1": {"navigation": 1}},
    }
    adapters = {f"synxis:{hotel.id}": {"daily": {"2026-12-17": counts}}}
    output = source_report({}, {hotel.id: "三井"}, [hotel], adapters, NOW)
    assert "|三井|+1 天 × 1（載入訂房頁 × 1）、+7 天 × 3（等待房型 × 1、讀取價格 × 1、階段未記錄 × 1）|" in output


def test_package_report_preserves_units_and_stay_conditions():
    import json
    from datetime import date
    from pathlib import Path
    from scripts.taipei_luxury import package_report

    offers = json.loads(Path("config/official_package_prices.json").read_bytes())
    names = json.loads(Path("public/data/hotel_names_zh.json").read_bytes())["names"]
    assert all(o["source_type"] == "official" and o["hotel_id"] in names for o in offers)
    output = package_report(offers, names, date(2026, 12, 29))
    assert "行政客房，2 人，1 晚|每房每晚 TWD 9,000" in output
    assert "行政客房，2 人，3 晚|每房每晚 TWD 7,700" in output
    assert "菁英客房，4 人，2 晚|每房每晚 TWD 14,000" in output
    assert "每人 TWD 3,130 起" in output and "每人每晚 TWD 6,839 起" in output
    assert "入住日未確認" in output and "13,678" not in output


def test_package_report_expires_campaign_without_assuming_stay_dates():
    from datetime import date
    from scripts.taipei_luxury import package_report

    offer = dict(hotel_id="sample", observed_at="2026-12-29", campaign_through="2027-01-03",
                 name="test", source_url="https://example.com", terms="", currency="TWD",
                 prices=[dict(room=None, guests=2, nights=None, unit="每人", amount=100)])
    assert package_report([offer], {}, date(2027, 1, 3))
    assert not package_report([offer], {}, date(2027, 1, 4))
    assert not package_report([offer], {}, date(2026, 12, 28))


def test_package_coverage_deduplicates_properties_without_inflating_live_counts():
    import json
    from datetime import date
    from pathlib import Path
    from scripts.taipei_luxury import package_report

    offers = json.loads(Path("config/official_package_prices.json").read_bytes())
    stats = {key: {"dates": {}, "ota_dates": {}} for key in
             ("grand_mayfull_taipei", "regent_taipei", "shangrila_taipei")}
    stats["grand_mayfull_taipei"]["dates"] = {date(2027, 1, 5): 8000}
    stats["regent_taipei"]["ota_dates"] = {"agoda": {date(2027, 1, 6)}}
    output = package_report(offers, {"shangrila_taipei": "香格里拉"}, date(2026, 12, 29), stats)
    assert "（36 小時）1 館、OTA（24 小時）1 館、未過期公告價 3 館" in output
    assert "僅有公告價 1 館：香格里拉" in output
    assert "人數未明，2 晚|兩晚合計 USD 1,586 起" in output
    assert "未過期公告價 0 館" in package_report(offers, {}, date(2027, 3, 1), stats)


def test_new_year_rates_keep_linked_discounts_and_local_eligibility_separate():
    import json
    from datetime import date
    from pathlib import Path
    from scripts.taipei_luxury import package_report

    offers = json.loads(Path("config/official_package_prices.json").read_bytes())
    output = package_report(offers, {}, date(2026, 12, 31))
    assert output.count("限連住含 12/31") == 5
    assert "兩中床），人數未明，1 晚|每房每晚 TWD 19,000" in output
    assert "含早餐 4 客。限連住含 12/31，12/30、1/1、1/2 每晚 TWD 14,500" in output
    assert "|每房每晚 TWD 10,999|" not in output
    later = package_report(offers, {}, date(2027, 1, 1))
    assert "跨年住房專案（跨年夜）" not in later
    assert "每房每晚 TWD 10,000|含稅及服務費，不含早餐" in later
    assert "限電話或電郵預訂" in later


def test_kagaya_nonconsecutive_tariffs_never_fill_the_peak_dates():
    import json
    from datetime import date
    from pathlib import Path
    from scripts.taipei_luxury import package_report

    key = "radium_kagaya_taipei"
    offers = [o for o in json.loads(Path("config/official_package_prices.json").read_bytes())
              if o["hotel_id"] == key]
    stats = {key: {"dates": {}, "ota_dates": {}}}
    output = package_report(offers, {}, date(2027, 2, 5), stats)
    assert "未過期公告價 1 館" in output
    assert output.count("另加 10% 服務費") == 8
    assert "2027-02-04" not in output
    assert "入住 2027-02-08、2027-02-09、2027-02-10|溫馨標準，人數未明，1 晚|每晚 TWD 16,000 起|一泊一食" in output
    assert "入住 2027-02-05、2027-02-06、2027-02-07|園景雅緻，人數未明，1 晚|每晚 TWD 31,800 起|一泊二食" in output
    assert "31,800" not in package_report(offers, {}, date(2027, 2, 8))
    assert not package_report(offers, {}, date(2027, 2, 11))


def test_completed_days_detect_hotel_turnover_even_when_total_is_flat():
    other = "regent_taipei"
    rows = [
        quote(queried_at="2026-12-16T15:59:59Z"),
        quote(queried_at="2026-12-16T16:00:00Z", hotel_id=other),
        quote(queried_at="2026-12-17T01:00:00Z", hotel_id=other),
        quote(queried_at="2026-12-17T01:00:00Z", source_platform="agoda"),
        quote(),
    ]
    stats = coverage(rows, NOW, "current")
    output = report({key: stats[key] for key in (KEY, other)}, {KEY: "文華", other: "晶華"})
    assert "2026-12-16 → 2026-12-17，有" in output
    assert "官網報價 1 → 1 館（共 2 館）" in output
    assert "前日無報價、昨日有（1 館）：晶華" in output
    assert "前日有報價、昨日無（1 館）：文華" in output


def test_jr_east_annual_floor_expires_independently_of_dated_meal_plans():
    import json
    from pathlib import Path
    from scripts.taipei_luxury import package_report

    key = "hotel_metropolitan_premier_taipei"
    offers = [o for o in json.loads(Path("config/official_package_prices.json").read_bytes())
              if o["hotel_id"] == key]
    stats = {key: {"dates": {}, "ota_dates": {}}}
    output = package_report(offers, {}, date(2027, 1, 27), stats)
    assert "未過期公告價 1 館" in output
    assert "5,580 起|全房型適用" in output
    assert "起價是否含早餐未確認" in output
    later = package_report(offers, {}, date(2027, 1, 28))
    assert "5,580" not in later
    assert "5,500 起|不含早餐" in later and "7,100 起|含早餐" in later
    assert not package_report(offers, {}, date(2027, 3, 30))


def test_daily_staleness_separates_unknown_cooldown_and_weekly():
    hotels = [h for h in load_hotels() if h.collection_frequency == "daily"][:4]
    weekly = next(h for h in load_hotels() if h.collection_frequency == "weekly")
    adapters = {}
    for i, hotel in enumerate(hotels[:3]):
        adapters[f"{hotel.adapter}:{hotel.id}"] = {
            "last_success_at": (NOW - timedelta(hours=72, seconds=i)).isoformat(),
            "cooldown_until": (NOW + timedelta(seconds=i - 1)).isoformat(),
        }
    names = {h.id: str(i) for i, h in enumerate(hotels)}
    output = source_report({}, names, hotels + [weekly], adapters, NOW)
    assert "每日 4 館，超過 72 小時 2 館（其中冷卻中 1 館），無有效成功時間 1 館" in output
    assert "逾時且冷卻中：2" in output and "逾時且未冷卻：1" in output
    assert "無有效成功時間：3" in output



def test_daily_prewarning_deadlines_and_cooldowns_use_taipei_time():
    from zoneinfo import ZoneInfo

    hotels = [h for h in load_hotels() if h.collection_frequency == "daily"][:6]
    names = {h.id: f"H{i}" for i, h in enumerate(hotels)}
    adapters = {}
    for h, hours in zip(hotels, (36, 37, 72, 73, 48, -1)):
        adapters[f"{h.adapter}:{h.id}"] = {
            "last_success_at": (NOW - timedelta(hours=hours)).isoformat(),
            "last_status": "failed",
            "cooldown_until": (NOW + timedelta(hours=25)).isoformat(),
        }
    adapters[f"{hotels[2].adapter}:{hotels[2].id}"]["cooldown_until"] = NOW.isoformat()
    output = source_report({}, names, hotels, adapters, NOW.astimezone(ZoneInfo("UTC")))
    table = output.split("尚未逾 72 小時（3 館）")[1]
    assert table.index("|H2|") < table.index("|H4|") < table.index("|H1|")
    assert "|失敗|2026-12-18 00:30:00|未冷卻|" in table
    assert "|2026-12-19 00:30:00|冷卻超過期限，至 2026-12-19 01:30:00|" in table
    assert "|2026-12-19 11:30:00|冷卻中，至 2026-12-19 01:30:00|" in table
    assert all(name not in table for name in ("H0", "H3", "H5"))


def test_grand_hotel_dual_meal_tariffs_do_not_expand_fixed_live_sample():
    import json
    from pathlib import Path
    from scripts.taipei_luxury import package_report

    offers = json.loads(Path("config/official_package_prices.json").read_bytes())
    grand = [o for o in offers if o["hotel_id"] == "grand_hotel_taipei"]
    assert sum(o["source_url"] == "https://grand-hotel.org/TW/official/news-detail.aspx?gh=TP&id=2888"
               for o in grand) == 1
    names = {"grand_hotel_taipei": "台北圓山大飯店"}
    stats = coverage([], NOW, None)
    output = package_report(grand, names, date(2027, 3, 31), stats)
    assert "追蹤名單外另有公告價 1 館（不計入上述涵蓋率）：台北圓山大飯店" in output
    assert "未過期公告價 0 館" in output
    assert "金龍客房，2 人，1 晚|每房每晚 TWD 11,600|" in output
    assert "金龍天際套房，2 人，1 晚|每房每晚 TWD 14,600|" in output
    assert "早餐及金龍餐廳晚餐各兩客" in output and "加收 NT$1,000" in output
    assert "12,600" not in output and "15,600" not in output
    assert not package_report(grand, names, date(2027, 4, 1))


def test_overdue_details_sort_by_success_and_distinguish_expired_cooldown():
    from zoneinfo import ZoneInfo

    hotels = [h for h in load_hotels() if h.collection_frequency == "daily"][:3]
    names = {h.id: f"H{i}" for i, h in enumerate(hotels)}
    adapters = {}
    for h, hours, offset in zip(hotels, (74, 121, 100), (0, 1, None)):
        adapters[f"{h.adapter}:{h.id}"] = {
            "last_status": "empty",
            "last_success_at": (NOW - timedelta(hours=hours)).isoformat(),
            "cooldown_until": (NOW + timedelta(hours=offset)).isoformat() if offset is not None else None,
        }
    result = source_report({}, names, hotels, adapters, NOW.astimezone(ZoneInfo("UTC")))
    table = result.split("每日來源逾 72 小時明細")[1]
    assert table.index("|H1|") < table.index("|H2|") < table.index("|H0|")
    assert "|無報價|2026-12-12 23:30:00|121|冷卻至 2026-12-18 01:30:00|" in table
    assert "|74|已結束 2026-12-18 00:30:00|" in table
    assert "|100|無有效冷卻時間|" in table


def test_grand_yuan_yuan_tariffs_expire_and_remain_separate_from_other_meal_plans():
    import json
    from pathlib import Path
    from scripts.taipei_luxury import package_report

    offers = json.loads(Path("config/official_package_prices.json").read_bytes())
    hotel = "grand_hotel_taipei"
    names = {hotel: "台北圓山大飯店"}
    grand = [o for o in offers if o["hotel_id"] == hotel]
    yuan, = [o for o in grand if o["source_url"] == "https://www.grand-hotel.org/TW/official/news-detail.aspx?gh=TP&id=2874"]
    assert [(p["room"], p["amount"]) for p in yuan["prices"]] == [
        ("精緻無窗客房", 7160), ("高級客房", 8160), ("豪華客房", 8760), ("天際客房", 9960), ("金龍客房", 10560),
    ]
    assert not package_report([yuan], names, date(2026, 12, 31))
    assert not package_report([yuan], names, date(2027, 4, 1))
    output = package_report(grand, names, date(2027, 1, 1), coverage([], NOW, None))
    rows = [line for line in output.splitlines() if "id=2874" in line]
    assert len(rows) == 5 and "追蹤名單外另有公告價 1 館" in output
    assert all("2 人，1 晚|每房每晚 TWD" in r and "含稅金及服務費" in r and "加收 NT$1,000" in r for r in rows)
    assert "10,560|含松鶴廳早餐及圓苑餐廳晚餐" in output
    assert "11,600|含松鶴廳早餐及金龍餐廳晚餐" in output


def test_mayfull_multi_night_tariffs_keep_unconfirmed_billing_basis_out_of_live_prices():
    import json
    from pathlib import Path
    from scripts.taipei_luxury import package_report

    offers = json.loads(Path("config/official_package_prices.json").read_bytes())
    hotel = "grand_mayfull_taipei"
    names = {hotel: "台北美福大飯店"}
    mayfull = [o for o in offers if o["hotel_id"] == hotel]
    offer, = [o for o in mayfull if o["source_url"] == "https://www.grandmayfull.com/posts/1590"]
    assert [(p["guests"], p["nights"], p["amount"]) for p in offer["prices"]] == [
        (2, 1, 6200), (2, 2, 6000), (2, 3, 5800),
        (4, 1, 10000), (4, 2, 9500), (4, 3, 9000),
    ]
    assert not package_report([offer], names, date(2026, 12, 31))
    assert not package_report([offer], names, date(2027, 3, 1))
    output = package_report([offer], names, date(2027, 2, 28))
    assert "行政客房，2 人，3 晚|連住三晚優惠價 TWD 5,800" in output
    assert "菁英客房，4 人，2 晚|連住二晚優惠價 TWD 9,500" in output
    assert "每房每晚 TWD" not in output and "合計 TWD" not in output
    assert "另加 10% 服務費及 5% 稅" in output and "2027/2/6–8 不適用" in output
    assert "不含早餐" in output and "未註明按晚或整段計費" in output
    stats = {hotel: {"dates": {}, "ota_dates": {}}}
    summary = package_report(mayfull, names, date(2027, 1, 1), stats)
    assert "（36 小時）0 館、OTA（24 小時）0 館、未過期公告價 1 館" in summary


def test_mayfull_suite_package_does_not_infer_occupancy_from_two_breakfasts():
    import json
    from pathlib import Path
    from scripts.taipei_luxury import package_report

    offers = json.loads(Path("config/official_package_prices.json").read_bytes())
    suite, = [o for o in offers if o["source_url"] == "https://www.grandmayfull.com/public/posts/1605"]
    assert suite["hotel_id"] == "grand_mayfull_taipei"
    assert not package_report([suite], {}, date(2026, 12, 31))
    assert not package_report([suite], {}, date(2027, 3, 1))
    output = package_report([suite], {}, date(2027, 2, 28))
    assert "尊爵套房（一大床），人數未明，晚數未明|專案價 TWD 11,111|" in output
    assert "皇家套房（一大床），人數未明，晚數未明|專案價 TWD 22,222|" in output
    assert output.count("含早餐 2 客") == 2
    assert "另加 10% 服務費及 5% 稅" in output and "2027/2/5–8 不適用" in output
    assert "活動至 2027-02-28，入住日未確認" in output
    assert "每房每晚 TWD" not in output


def test_recovery_is_new_only_for_the_collecting_run():
    rows = [quote(run_id="morning"), quote(run_id="supplement:morning:current", check_in="2026-12-20")]
    item = coverage(rows, NOW, "current")[KEY]
    assert "本批新增有效官網報價 1 筆。" in report({KEY: item}, {KEY: "MO"})
    assert coverage(rows, NOW, "morning")[KEY]["new"] == 1
    assert coverage(rows + [quote()], NOW, "current")[KEY]["new"] == 2


def test_recovery_requires_valid_link_and_eligible_official_quote():
    rows = [quote(run_id=value) for value in (
        None, 42, "supplement::current", "supplement: :current", "supplement:current:current",
        "supplement:parent:other", "supplement:a:b:current", "other:parent:current",
    )]
    rows.extend(quote(run_id="supplement:parent:current", **changes) for changes in (
        {"source_platform": "booking_com"}, {"check_in": "2026-12-18"},
        {"queried_at": "2026-12-17T16:31:00Z"}, {"queried_at": "2026-12-16T04:29:59Z"},
    ))
    assert coverage(rows, NOW, "current")[KEY]["new"] == 0


def test_watch_freshness_separates_unpriced_overdue_and_first_success():
    names = {KEY: "MO", "w_taipei": "W", "intercontinental_taipei": "IC", "regent_taipei": "R"}
    rows = [quote(), quote(hotel_id="w_taipei", source_platform="booking_com"),
            quote(hotel_id="intercontinental_taipei", queried_at=(NOW - timedelta(hours=72)).isoformat(), run_id="old"),
            quote(hotel_id="regent_taipei", queried_at=(NOW - timedelta(hours=73)).isoformat(), run_id="old")]
    stats = coverage(rows, NOW, "current")
    result = freshness_report({key: stats[key] for key in names}, names, NOW)
    assert "共 4 館，近 72 小時有官網紀錄 2 館" in result
    assert "本批恢復（0 館）" in result
    assert "仍逾 72 小時（1 館）：R" in result
    assert "無符合條件的官網紀錄（1 館）：W" in result


def test_recovery_gap_uses_first_new_quote_and_most_recent_prior_run():
    rows = [quote(), quote(run_id="supplement:morning:current", queried_at=(NOW - timedelta(hours=1)).isoformat()),
            quote(run_id="old", queried_at=(NOW - timedelta(hours=100)).isoformat())]
    for seconds in (0, 1):
        prior = quote(run_id="morning", queried_at=(NOW - timedelta(hours=73, seconds=seconds)).isoformat())
        stats = coverage([prior, *rows], NOW, "current")
        result = freshness_report({KEY: stats[KEY]}, {KEY: "MO"}, NOW)
        assert f"本批恢復（{seconds} 館）" in result
