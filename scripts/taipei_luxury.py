"""Read-only Taipei luxury coverage for the daily and recovery job summaries."""
import json
import os
import sys
from datetime import datetime, timedelta
from itertools import chain
from pathlib import Path
from zoneinfo import ZoneInfo

from config.loader import load_hotels
from jobs.daily_rates import PRIORITY_MIN_ADR_TWD, extra_stay_days, parse_lead_days, priority_nightly_price
from services.pricing import nightly_adr_twd, one_night_arrival, standard_occupancy
from services.rate_batches import collected_by_run
from services.rate_parity import OTA_PLATFORMS
from services.timezones import utc_now
from storage.local_jsonl import iter_jsonl_records, jsonl_partition_paths

TAIPEI = ZoneInfo("Asia/Taipei")
WATCH = (
    "capella_taipei", "mo_taipei", "shangrila_taipei", "grand_mayfull_taipei",
    "okura_prestige_taipei", "regent_taipei", "grand_hyatt_taipei", "w_taipei",
    "taipei_marriott", "le_meridien_taipei", "sheraton_grand_taipei",
    "kimpton_da_an", "humble_house_taipei", "intercontinental_taipei",
    "radium_kagaya_taipei", "hotel_metropolitan_premier_taipei", "the_gaia_taipei",
    "palais_de_chine", "grand_hilai_taipei", "mitsui_garden_taipei_zhongxiao",
)
FLOORS = (8000, 10000, 15000, 20000)


def coverage(rows, now, run_id):
    today = now.astimezone(TAIPEI).date()
    week = {today - timedelta(days=i) for i in range(7)}
    stats = {key: dict(missing_days=week.copy(), weekly_leads={d: set() for d in week}, new=0, first_new=None, prior_official=None, today_leads=set(), dates={}, prices=[], official=None, ota=None, ota_dates={}, official_dates_24h=set()) for key in WATCH}
    for row in rows:
        item = stats.get(row.get("hotel_id"))
        if item is None or row.get("status") != "live":
            continue
        if not standard_occupancy(row):
            continue
        try:
            queried = datetime.fromisoformat(row["queried_at"])
        except (KeyError, TypeError, ValueError):
            continue
        stay = one_night_arrival(row)
        if stay is None or queried.tzinfo is None or queried > now:
            continue
        source = row.get("source_platform")
        if isinstance(source, str) and source in OTA_PLATFORMS:
            if nightly_adr_twd(row) is None:
                continue
            if stay > today and now - queried <= timedelta(hours=24):
                item["ota_dates"].setdefault(source, set()).add(stay)
            if item["ota"] is None or queried > item["ota"]:
                item["ota"] = queried
            continue
        price = priority_nightly_price(row)
        if price is None or price <= 0:
            continue
        if item["official"] is None or queried > item["official"]:
            item["official"] = queried
        current = collected_by_run(row, run_id)
        if not current and (item["prior_official"] is None or queried > item["prior_official"]):
            item["prior_official"] = queried
        query_day = queried.astimezone(TAIPEI).date()
        if stay > query_day:
            item["missing_days"].discard(query_day)
            if query_day in week:
                item["weekly_leads"][query_day].add((stay - query_day).days)
        if query_day == today and stay > today:
            item["today_leads"].add((stay - today).days)
        if now - queried <= timedelta(hours=36) and stay > today:
            if current:
                if item["first_new"] is None or queried < item["first_new"]:
                    item["first_new"] = queried
                item["new"] += 1
            if now - queried <= timedelta(hours=24):
                item["official_dates_24h"].add(stay)
            minimums = item["dates"]
            minimums[stay] = min(price, minimums.get(stay, price))
            item["prices"].append(price)
    return stats


def freshness_report(stats, names, now):
    """Measure quote gaps across the fixed watch list, including disabled sources."""
    limit = timedelta(hours=72)
    overdue, missing, recovered = [], [], []
    for key, item in stats.items():
        latest = item["official"]
        if latest is None:
            missing.append(names[key])
        elif now - latest > limit:
            overdue.append(names[key])
        elif item["first_new"] and item["prior_official"] and item["first_new"] - item["prior_official"] > limit:
            recovered.append(names[key])
    recent = len(stats) - len(overdue) - len(missing)
    lines = [
        "### 台北追蹤名單官網查價間隔",
        f"共 {len(stats)} 館，近 72 小時有官網紀錄 {recent} 館。按查價時間統計，入住日可能已過。",
        "恢復指本批首筆有效未來入住報價距前批最後一筆官網紀錄超過 72 小時。首次取得報價另計入近期館數。",
    ]
    for label, group in (("本批恢復", recovered), ("仍逾 72 小時", overdue), ("無符合條件的官網紀錄", missing)):
        lines.append(f"- {label}（{len(group)} 館）：{'、'.join(group) or '無'}")
    return "\n".join(lines)


def report(stats, names, lead_days=()):
    def stamp(value):
        return value.astimezone(TAIPEI).strftime("%Y-%m-%d %H:%M") if value else "無紀錄"

    total = sum(item["new"] for item in stats.values())
    lines = [
        "## 台北高端飯店追蹤（台北時間）",
        f"本批新增有效官網報價 {total} 筆。近 36 小時僅計未來入住、雙人一房一晚，含不同查價批次。",
        "各價位欄為達門檻的官網報價筆數，可重疊。— 表示缺資料，不能推定售罄。本表 OTA 僅列時間。",
        "",
        "|飯店|本批新增|官網末次|入住日數|有效筆數|" + "".join(f"≥{n:,}|" for n in FLOORS) + "OTA 末次|",
        "|---|" + "---:|" * (5 + len(FLOORS)),
    ]
    # Compare complete Taipei calendar days so a partial run cannot imply a loss.
    days = sorted(next(iter(stats.values()))["weekly_leads"]) if stats else []
    if len(days) >= 3:
        prior, last = days[-3:-1]
        previous = {key for key, item in stats.items() if item["weekly_leads"][prior]}
        latest = {key for key, item in stats.items() if item["weekly_leads"][last]}
        changes = [
            f"完整查價日 {prior} → {last}，有未來入住官網報價 {len(previous)} → {len(latest)} 館（共 {len(stats)} 館）。"
        ]
        for label, keys in (("前日無報價、昨日有", latest - previous), ("前日有報價、昨日無", previous - latest)):
            hotels = "、".join(names[key] for key in sorted(keys)) or "無"
            changes.append(f"{label}（{len(keys)} 館）：{hotels}")
        lines[3:3] = ["", *changes]
    for key, item in stats.items():
        prices = item["prices"]
        counts = [str(sum(p >= floor for p in prices)) if prices else "—" for floor in FLOORS]
        cells = [names[key], str(item["new"]), stamp(item["official"]), str(len(item["dates"])),
                 str(len(prices)), *counts, stamp(item["ota"])]
        lines.append("|" + "|".join(cells) + "|")
    lines.extend([
        "", "### 各館官網最低報價超過門檻的入住日",
        "近 36 小時內，每館每個未來入住日只計一次，取所有批次、房型及方案中最低的觀測價。兩個門檻分別計算，分母為有報價的入住日數。",
        "", f"|飯店|逾 NT$8,000 日數／總日數|逾 NT$8,000 入住日|逾 NT${PRIORITY_MIN_ADR_TWD:,} 日數／總日數|逾 NT${PRIORITY_MIN_ADR_TWD:,} 入住日|",
        "|---|---:|---|---:|---|",
    ])
    for key, item in stats.items():
        minimums = item["dates"]
        cells = [names[key]]
        for threshold in (8000, PRIORITY_MIN_ADR_TWD):
            above = sorted(day for day, price in minimums.items() if price > threshold)
            ratio = f"{len(above)}/{len(minimums)}" if minimums else "—"
            dates = "、".join(day.isoformat() for day in above) or ("無" if minimums else "無資料")
            cells.extend([ratio, dates])
        lines.append("|" + "|".join(cells) + "|")
    by_stay = {}
    for key, item in stats.items():
        for stay, minimum in item["dates"].items():
            by_stay.setdefault(stay, {})[key] = minimum
    lines.extend([
        "", "### 同一入住日的台北高端官網樣本",
        "近 36 小時每館只計一次。各日樣本可能不同，房型及方案未配對，不能據此判斷調價。",
    ])
    if by_stay:
        lines.extend(["", "|入住日|最低價逾 NT$8,000 的館數／有報價館數|逾門檻飯店|", "|---|---:|---|"])
        for stay, observed in sorted(by_stay.items()):
            above = [names[key] for key, price in observed.items() if price > 8000]
            hotels = "、".join(above) or "無"
            lines.append(f"|{stay}|{len(above)}/{len(observed)}|{hotels}|")
    else:
        lines.append("無符合條件的官網入住日樣本。")
    lines.extend([
        "", "### 近七日官網查價紀錄（台北時間）",
        "含今日截至本批。每天至少有一筆當時可供未來入住的官網報價即計一天，缺報不代表售罄。",
        "", "|飯店|有效查價日數|缺報日期|", "|---|---:|---|",
    ])
    for key, item in stats.items():
        gaps = sorted(item["missing_days"])
        dates = "、".join(day.isoformat() for day in gaps) or "已齊全"
        lines.append(f"|{names[key]}|{7 - len(gaps)}/7|{dates}|")
    lines.extend([
        "", "### 近 24 小時 OTA 報價涵蓋",
        "按平台分列雙人一房一晚的未來入住日數，同日多房型只計一次。未比對商品條件，不計入官網指標或價差。",
    ])
    platforms = [
        f"|{names[key]}|{source}|{len(days)}|{len(days & item['official_dates_24h'])}|"
        for key, item in stats.items()
        for source, days in sorted(item["ota_dates"].items())
    ]
    if platforms:
        lines.extend(["", "|飯店|平台|有報價的入住日數|近 24 小時官網也有報價的入住日數|", "|---|---|---:|---:|", *platforms])
    else:
        lines.append("追蹤名單內無符合條件的近期 OTA 報價。")
    if lead_days:
        targets = set(lead_days)
        lines.extend([
            "", "### 今日官網查價涵蓋（台北時間）",
            "按今天查到的不同入住日計算，含早晚批次。未排程飯店也列入觀察，缺報不代表售罄。",
            "", "|飯店|標準入住日涵蓋|缺報的提前天數|", "|---|---:|---|",
        ])
        for key, item in stats.items():
            missing = targets - item["today_leads"]
            gaps = "、".join(f"+{day}" for day in sorted(missing)) or "已齊全"
            lines.append(f"|{names[key]}|{len(targets) - len(missing)}/{len(targets)}|{gaps}|")
        lines.extend([
            "", "### 近七日標準入住日涵蓋（台北時間）",
            "以目前標準提前天數回看，含今日截至本批。各查價日合併多次查詢，未涵蓋不代表排程失敗。",
            "", "|飯店|全數涵蓋日數|部分涵蓋日數|未涵蓋日數|", "|---|---:|---:|---:|",
        ])
        for key, item in stats.items():
            samples = [targets & leads for leads in item["weekly_leads"].values()]
            full = samples.count(targets)
            absent = samples.count(set())
            lines.append(f"|{names[key]}|{full}|{len(samples) - full - absent}|{absent}|")
    return "\n".join(lines) + "\n"


def pilot_report(stats, names, hotels, regular, today):
    lines = []
    for hotel in hotels:
        if not hotel.enabled or hotel.id not in stats:
            continue
        weekly = stats[hotel.id]["weekly_leads"]
        eligible_by_lead = {}
        for offset in range(6, -1, -1):
            query_day = today - timedelta(days=offset)
            if query_day in weekly:
                for lead in extra_stay_days(hotel, regular, False, query_day):
                    eligible_by_lead.setdefault(lead, []).append(query_day)
        for day, eligible in eligible_by_lead.items():
            covered = stats[hotel.id]["today_leads"]
            arrival = (today + timedelta(days=day)).isoformat() if today in eligible else "—"
            if today not in eligible:
                status = "今日不適用"
            elif day in covered:
                status = "已有官網報價"
            elif set(regular) - covered:
                status = "常規日期未齊"
            else:
                status = "未取得試行報價"
            missing = [d.isoformat() for d in eligible if day not in weekly[d]]
            sample = f"{len(eligible) - len(missing)}/{len(eligible)}" if eligible else "無樣本"
            gaps = "、".join(missing) or "—"
            lines.append(f"|{names[hotel.id]}|+{day}|{arrival}|{status}|{sample}|{gaps}|")
    if not lines:
        return ""
    return "\n".join([
        "### 近七日額外入住日試行",
        "依台北查價日彙整，補查批次不另加查。未取得報價不代表售罄。",
        "近七日依現行試行規則回看，只計符合條件的查價日，含今日。缺報不代表當天曾執行查詢。",
        "", "|飯店|提前天數|今日對應入住日|今日涵蓋|有報價日數／符合日數|缺報查價日|",
        "|---|---:|---|---|---:|---|", *lines,
    ])


def failed_lead_detail(counts):
    labels = {"browser": "啟動瀏覽器", "navigation": "載入訂房頁", "room_cards": "等待房型",
              "offer_details": "讀取方案", "price": "讀取價格"}
    totals = counts["failures_by_lead_days"]
    stages = counts.get("failure_stages_by_lead_days", {})
    parts = []
    for lead in sorted(totals, key=int):
        detail = f"+{lead} 天 × {totals[lead]}"
        known = stages.get(lead, {})
        breakdown = [f"{label} × {known[key]}" for key, label in labels.items() if known.get(key)]
        if breakdown:
            missing = totals[lead] - sum(known.get(key, 0) for key in labels)
            if missing > 0:
                breakdown.append(f"階段未記錄 × {missing}")
            detail += "（" + "、".join(breakdown) + "）"
        parts.append(detail)
    return "、".join(parts)


def source_report(stats, names, hotels, adapters, now):
    """Use the collector state even when a recovery did not rebuild public assets."""
    enabled = {h.id: h.adapter for h in hotels if h.enabled and h.collection_frequency == "daily"}
    header = ["|飯店|最近一次結果|最近嘗試|冷卻至|最近成功|", "|---|---|---|---|---|"]
    lines = ["### 高端飯店查價來源（台北時間）", "最近一次結果與今天已取得的入住日分開統計。",
             "", *header]
    labels = {"failed": "失敗", "blocked": "受阻", "empty": "無報價", "success": "成功"}

    def timestamp(raw):
        try:
            value = datetime.fromisoformat(raw)
        except (TypeError, ValueError):
            return None
        return value.astimezone(TAIPEI) if value.tzinfo else None

    def source_line(key):
        adapter = enabled.get(key)
        record = adapters.get(f"{adapter}:{key}", {}) if adapter else {}
        status = labels.get(record.get("last_status"), "無紀錄") if adapter else "未納入每日排程"
        attempt = timestamp(record.get("last_attempt_at"))
        until = timestamp(record.get("cooldown_until"))
        last = attempt.strftime("%Y-%m-%d %H:%M") if attempt else "—"
        cooldown = until.strftime("%Y-%m-%d %H:%M") if until and until > now else "—"
        name = names.get(key) or "名稱待確認"
        success = timestamp(record.get("last_success_at"))
        succeeded = success.strftime("%Y-%m-%d %H:%M") if success and success <= now else "—"
        return f"|{name}|{status}|{last}|{cooldown}|{succeeded}|"

    lines.extend(source_line(key) for key in stats)
    others = sorted(h.id for h in hotels if h.id in enabled and h.city == "Taipei"
                    and h.market_scope == "core" and h.id not in stats)
    if others:
        lines.extend(["", "### 其他台北每日核心查價來源（台北時間）", "", *header])
        lines.extend(source_line(key) for key in others)
    overdue, unknown, cooling = [], [], []
    overdue_details = []
    at_risk = []
    for key, adapter in enabled.items():
        record = adapters.get(f"{adapter}:{key}", {})
        success = timestamp(record.get("last_success_at"))
        until = timestamp(record.get("cooldown_until"))
        if not success or success > now:
            unknown.append(key)
        elif now - success > timedelta(hours=72):
            overdue.append(key)
            status = labels.get(record.get("last_status"), "無紀錄")
            overdue_details.append((success, key, adapter, status, until))
            if until and until > now:
                cooling.append(key)
        elif now - success > timedelta(hours=36):
            deadline = success + timedelta(hours=72)
            if until and until > now:
                action = "冷卻超過期限" if until > deadline else "冷卻中"
                action += until.strftime("，至 %Y-%m-%d %H:%M:%S")
            else:
                action = "未冷卻"
            status = labels.get(record.get("last_status"), "無紀錄")
            at_risk.append((deadline, key, adapter, status, action))
    lines.extend(["", "### 全台每日來源最近成功時間",
                  f"每日 {len(enabled)} 館，超過 72 小時 {len(overdue)} 館（其中冷卻中 {len(cooling)} 館），"
                  f"無有效成功時間 {len(unknown)} 館。週查與未啟用來源另計。"])
    for label, keys in (("逾時且冷卻中", cooling), ("逾時且未冷卻", sorted(set(overdue) - set(cooling))),
                        ("無有效成功時間", unknown)):
        if keys:
            lines.append("- " + label + "：" + "、".join(names.get(key) or "名稱待確認" for key in sorted(keys)))
    if overdue_details:
        lines.extend(["", "### 每日來源逾 72 小時明細（台北時間）",
                      "依最近成功時間由舊至新排列。冷卻結束仍須確認來源流程有變更，才能重試受阻項目。",
                      "", "|飯店|來源|最近一次結果|最近成功|距成功整小時|冷卻狀態|", "|---|---|---|---|---:|---|"])
        for success, key, adapter, status, until in sorted(overdue_details):
            name = names.get(key) or "名稱待確認"
            hours = (now - success) // timedelta(hours=1)
            action = "無有效冷卻時間"
            if until:
                action = ("冷卻至 " if until > now else "已結束 ") + until.strftime("%Y-%m-%d %H:%M:%S")
            lines.append(f"|{name}|{adapter}|{status}|{success:%Y-%m-%d %H:%M:%S}|{hours}|{action}|")
    if at_risk:
        lines.extend(["", f"### 距上次成功已逾 36 小時、尚未逾 72 小時（{len(at_risk)} 館）",
                      "依最近一次官網查價成功時間排序，列出台北時間的 72 小時期限。未冷卻仍須符合原排程及來源限制。",
                      "", "|飯店|來源|最近一次結果|72 小時期限|冷卻狀態|", "|---|---|---|---|---|"])
        for deadline, key, adapter, status, action in sorted(at_risk):
            name = names.get(key) or "名稱待確認"
            lines.append(f"|{name}|{adapter}|{status}|{deadline:%Y-%m-%d %H:%M:%S}|{action}|")
    # Collector buckets use UTC. Keep weekly failures separate from core runs.
    day = now.astimezone(ZoneInfo("UTC")).date().isoformat()
    failures = {}
    all_empty = []
    lead_failures = []
    for hotel in hotels:
        if not hotel.enabled:
            continue
        record = adapters.get(f"{hotel.adapter}:{hotel.id}", {})
        counts = record.get("daily", {}).get(day, {})
        if counts.get("attempts", 0) > 0 and counts.get("empty") == counts["attempts"]:
            name = names.get(hotel.id) or "名稱待確認"
            all_empty.append(f"|{hotel.collection_frequency}|{hotel.adapter}|{name}|{counts['empty']}|")
        if not counts.get("failures"):
            continue
        by_lead = counts.get("failures_by_lead_days", {})
        if by_lead:
            name = names.get(hotel.id) or "名稱待確認"
            detail = failed_lead_detail(counts)
            lead_failures.append(f"|{hotel.collection_frequency}|{hotel.adapter}|{name}|{detail}|")
        group = (hotel.collection_frequency, hotel.adapter)
        failures.setdefault(group, []).append((hotel.id, counts))
    if all_empty:
        lines.extend(["", f"### 全台查價結果全為空的飯店（UTC {day}）",
                      "每次查詢都未取得報價，無法據此判定售罄或來源故障。",
                      "", "|頻率|來源|飯店|無報價次數|", "|---|---|---|---:|", *sorted(all_empty)])
    if failures:
        lines.extend(["", f"### 全台有失敗紀錄的來源（UTC {day}）",
                      "僅統計發生失敗的飯店，成功次數不等於報價筆數。",
                      "", "|頻率|來源|受影響館數|失敗次數|成功次數|飯店|", "|---|---|---:|---:|---:|---|"])
        for (frequency, adapter), entries in sorted(failures.items()):
            failed = sum(c["failures"] for _, c in entries)
            successes = sum(c["successes"] for _, c in entries)
            affected = "、".join(names.get(key) or "名稱待確認" for key, _ in entries)
            lines.append(f"|{frequency}|{adapter}|{len(entries)}|{failed}|{successes}|{affected}|")
    if lead_failures:
        lines.extend(["", f"### 查價失敗的提前天數（UTC {day}）",
                      "僅列已記錄提前天數的失敗次數。同日其他批次仍可能取得報價。",
                      "", "|頻率|來源|飯店|提前天數與失敗次數|", "|---|---|---|---|", *sorted(lead_failures)])
    return "\n".join(lines)


def package_report(offers, names, today, stats=None):
    """Keep published tariffs separate from live observations and parity."""
    rows = []
    advertised = set()
    day = today.isoformat()
    for offer in offers:
        if day < offer["observed_at"] or any(
            offer.get(field) and day > offer[field]
            for field in ("booking_through", "stay_through", "campaign_through")
        ):
            continue
        name = names.get(offer["hotel_id"]) or "名稱待確認"
        if offer.get("year_round"):
            # No supplier end date. Require a fresh review after 30 calendar days.
            observed = datetime.fromisoformat(offer["observed_at"]).date()
            if (today - observed).days >= 30:
                continue
            period = "全年販售（僅列近 30 日查閱）"
        elif "stay_dates" in offer:
            remaining = sorted({d for d in offer["stay_dates"] if d >= day})
            if not remaining:
                continue
            period = "入住 " + "、".join(remaining)
        elif offer.get("stay_from"):
            period = f"入住 {offer['stay_from']} 至 {offer['stay_through']}"
        else:
            period = f"活動至 {offer['campaign_through']}，入住日未確認"
        for price in offer["prices"]:
            advertised.add(offer["hotel_id"])
            guests = f"{price['guests']} 人" if price["guests"] else "人數未明"
            nights = f"{price['nights']} 晚" if price["nights"] else "晚數未明"
            amount = f"{price['unit']} {offer['currency']} {price['amount']:,}" + (" 起" if price.get("starting") else "")
            terms = offer["terms"]
            if price.get("meal_plan"):
                terms = f"{price['meal_plan']}，{terms}"
            if price.get("breakfast_count"):
                terms += f"，含早餐 {price['breakfast_count']} 客"
            if price.get("linked_night_amount"):
                terms += (f"。限連住含 12/31，12/30、1/1、1/2 每晚 {offer['currency']} "
                          f"{price['linked_night_amount']:,}（另加稅及服務費）")
            rows.append(f"|{name}｜[{offer['name']}]({offer['source_url']})|{period}|"
                        f"{price['room'] or '房型未明'}，{guests}，{nights}|{amount}|"
                        f"{terms}|{offer['observed_at']}|")
    summary = []
    if stats:
        direct = {key for key, item in stats.items() if item["dates"]}
        ota = {key for key, item in stats.items() if any(item["ota_dates"].values())}
        published = advertised.intersection(stats)
        extra = published - direct - ota
        summary = ["", "### 台北高端飯店涵蓋率",
                   f"追蹤 {len(stats)} 館，未來入住官網報價（36 小時）{len(direct)} 館、"
                   f"OTA（24 小時）{len(ota)} 館、未過期公告價 {len(published)} 館。各類可重疊。",
                   f"僅有公告價 {len(extra)} 館：" + "、".join(names.get(k) or "名稱待確認" for k in sorted(extra))
                   if extra else "僅有公告價 0 館。"]
        outside = advertised.difference(stats)
        if outside:
            hotels = "、".join(names.get(key) or "名稱待確認" for key in sorted(outside))
            summary.append(f"追蹤名單外另有公告價 {len(outside)} 館（不計入上述涵蓋率）：{hotels}。")
    if not rows:
        return "\n".join(summary)
    return "\n".join([*summary, "", "### 官網專案參考價",
                      "尚未確認指定日期空房與取消期限，不列入即時報價、市場統計或 OTA 比價。",
                      "", "|飯店與官網專案|期間|住宿條件|公告價|專案條件|查閱日|",
                      "|---|---|---|---|---|---|", *rows])


if __name__ == "__main__":
    paths = jsonl_partition_paths(Path("data/rates"))
    snapshots = Path("data/ota_browser_snapshots.jsonl")
    rows = chain.from_iterable(iter_jsonl_records(path) for path in [*paths, snapshots] if path.exists())
    names = json.loads(Path("public/data/hotel_names_zh.json").read_bytes())["names"]
    run_id = os.environ.get("RATE_RUN_ID")
    now = utc_now()
    stats = coverage(rows, now, run_id)
    if run_id and not any(item["new"] for item in stats.values()):
        print("::warning::台北高端追蹤名單本批無新增有效官網報價，請核對既有涵蓋與冷卻狀態。", file=sys.stderr)
    regular = parse_lead_days(os.environ["LEAD_DAYS"]) if os.getenv("LEAD_DAYS") else ()
    print(report(stats, names, regular))
    hotels = load_hotels()
    print(freshness_report(stats, names, now))
    print(pilot_report(stats, names, hotels, regular, now.astimezone(TAIPEI).date()))
    health = Path("data/adapter_health.json")
    adapters = json.loads(health.read_bytes())["adapters"] if health.exists() else {}
    print()
    print(source_report(stats, names, hotels, adapters, now))
    offers = json.loads(Path("config/official_package_prices.json").read_bytes())
    print(package_report(offers, names, now.astimezone(TAIPEI).date(), stats))
