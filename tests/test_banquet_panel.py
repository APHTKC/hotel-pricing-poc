import json
from pathlib import Path
import shutil
import subprocess

import pytest


def test_benchmark_venue_evidence_and_counts():
    profiles = json.loads(Path("public/data/hotel_profiles.json").read_bytes())["profiles"]
    evidence = {p["hotel_id"]: p["banquet_evidence"] for p in profiles if "banquet_evidence" in p}
    for hotel, count in {
        "radium_kagaya_taipei": 5,
        "humble_house_taipei": 1,
        "capella_taipei": 1, "intercontinental_taipei": 1, "regent_taipei": 2,
        "mo_taipei": 2, "grand_hyatt_taipei": 2, "w_taipei": 2,
        "shangrila_taipei": 2, "taipei_marriott": 2, "sheraton_grand_taipei": 3,
        "le_meridien_taipei": 1, "renaissance_taipei_shihlin": 1, "le_meridien_taichung": 2,
        "kaohsiung_marriott": 1, "sheraton_hsinchu": 4, "okura_prestige_taipei": 2, "grand_hilai_taipei": 1,
        "hotel_metropolitan_premier_taipei": 5,
    }.items():
        e = evidence[hotel]
        sources = next(p["source_urls"] for p in profiles if p["hotel_id"] == hotel)
        assert e["source_type"] == "official" and e["source_url"] in sources
        assert sum(v["venue_group"] == "banquet" for v in e["venues"]) == count
        for v in e["venues"]:
            assert v["area_sqm"] > 0
            for key in ("source_url", "floor_plan_url"):
                if key in v:
                    assert v[key].startswith("https://") and v[key] in sources
    ic = evidence["intercontinental_taipei"]["venues"][0]
    assert ic["area_sqm"] == 1300 and "banquet_capacity" not in ic
    assert len({v["floor_plan_url"] for v in evidence["regent_taipei"]["venues"]}) == 2
    grand = evidence["grand_hyatt_taipei"]["venues"][0]
    assert grand["area_conflict"] and (grand["area_sqm"], grand["description_area_sqm"]) == (1022, 1021)


@pytest.mark.skipif(not shutil.which("node"), reason="Node required for rendering test")
def test_facility_panel_excludes_meeting_rooms_from_banquet_count():
    html = Path("public/hotels.html").read_text("utf8")
    assert "${banquetDetail(p)}" in html
    script = html[html.index("const venueLabels="):html.index("function renderDetail()")]
    script += """
const assert=require('node:assert/strict');
const esc=String, locale={zh:'zh-TW', en:'en-US', ja:'ja-JP'};
const data=JSON.parse(require('fs').readFileSync('public/data/hotel_profiles.json','utf8'));
const render=id=>banquetDetail(data.profiles.find(p=>p.hotel_id===id));
for(const langCode of Object.keys(locale)){
  global.lang=langCode;
  const kagaya=render('radium_kagaya_taipei');
  assert.ok(kagaya.includes(venueLabels[lang][1]+' 5 ·'));
  assert.ok(kagaya.includes('青雲廳') && kagaya.includes('74.85') && kagaya.includes('aogumo-hall/'));
  const hh=render('humble_house_taipei');
  assert.ok(hh.includes('702') && hh.includes('The Cypress') && hh.includes('720') && hh.includes('360'));
  assert.ok(hh.includes('id=122') && hh.includes('tsaqqqq-humble-house-taipei/events/'));
  const pdc=render('palais_de_chine');
  assert.ok(pdc.includes('5F 亮廳 Grand Hall') && pdc.includes('5 m') && pdc.includes('>32</td>'));
  assert.ok(pdc.includes('1QIHX8d7gJT1yt3d4V-UTILjk0fDbMqK6') && pdc.includes('pdc_tw/rooms/grandhall'));
  const mf=render('grand_mayfull_taipei');
  assert.ok(mf.includes('230 ') && mf.includes('> 300 ') && !mf.includes('(m²)'));
  assert.ok(mf.includes('20260420_173651_543.pdf') && mf.includes('20240722_133418_715.pdf'));
  const hilai=render('grand_hilai_taipei');
  assert.ok(hilai.includes(venueLabels[lang][1]+' 1 ·'));
  assert.ok(hilai.includes('鉑金廳 A+B+C') && hilai.includes('1,548') && hilai.includes('#page=2'));
  const jr=render('hotel_metropolitan_premier_taipei');
  assert.ok(jr.includes(venueLabels[lang][1]+' 5 ·'));
  assert.ok(jr.includes('櫻3 Sakura3') && jr.includes('3F_CN-01.jpg') && jr.includes('2F_CN-01.jpg'));
  assert.equal(jr.split('CAPACITY.pdf').length-1,2);
  assert.ok(jr.includes({zh:'官方資料不一致',en:'Official figures differ',ja:'公式資料で人数が異なる'}[lang]));
  const okura=render('okura_prestige_taipei');
  assert.ok(okura.includes(venueLabels[lang][1]+' 2 ·'));
  assert.ok(okura.includes('(4)') && okura.includes('久和廳 II'));
  assert.equal(okura.split('/download/').length-1,7);
  const w=render('w_taipei');
  assert.ok(w.includes(venueLabels[lang][1]+' 2 ·'));
  assert.ok(w.includes('(8)') && !w.split('<details>')[0].includes('STUDIO'));
  assert.ok(w.includes('902.7') && w.includes('1,038'));
  assert.ok(render('intercontinental_taipei').includes(venueLabels[lang][6]));
  assert.equal(render('regent_taipei').split('.pdf"').length,3);
  const marriott=render('taipei_marriott');
  assert.ok(marriott.includes(venueLabels[lang][1]+' 2 ·'));
  assert.ok(marriott.includes('Grand Ballroom II') && marriott.includes('9.9 m'));
  assert.ok(render('regent_taipei').includes('2.4 m'));
  assert.ok(!render('grand_hyatt_taipei').includes('venue-layout'));
  assert.ok(w.includes('<dd>66</dd>') && w.includes('<dd>950</dd>'));
  const taichung=render('le_meridien_taichung');
  assert.ok(taichung.includes(' 330<br>') && taichung.includes(' 500</td>'));
  assert.ok(render('sheraton_hsinchu').includes('<dd>72</dd>'));
  assert.ok(render('le_meridien_taipei').includes('860 / 868 *'));
  assert.equal(banquetDetail({}),'');
}
"""
    subprocess.run(["node", "-"], input=script.encode(), check=True)


def test_layout_capacities_distinguish_sections_and_unknown_values():
    profiles = json.loads(Path("public/data/hotel_profiles.json").read_bytes())["profiles"]
    venues = {p["hotel_id"]: {v["venue"]: v for v in p["banquet_evidence"]["venues"]}
              for p in profiles if "banquet_evidence" in p}
    grand = venues["taipei_marriott"]["Grand Ballroom"]
    assert (grand["banquet_capacity"], grand["theater_capacity"]) == (850, 1200)
    assert [(v["area_sqm"], v["banquet_capacity"]) for v in grand["sections"]] == [(721, 450), (526, 300)]
    assert "Grand Ballroom I" not in venues["taipei_marriott"]
    assert "reception_capacity" not in venues["sheraton_grand_taipei"]["Grand Ballroom"]
    assert venues["mo_taipei"]["Grand Ballroom"]["divisible"] is True
    assert venues["intercontinental_taipei"]["大宴會廳"]["pillar_free"] is True
    assert venues["shangrila_taipei"]["遠東宴會廳"]["schoolroom_capacity"] == 350
    hall = venues["regent_taipei"]["宴會廳"]
    assert (hall["ceiling_high_m"], hall["ceiling_low_m"]) == (5, 2.4)


def test_regional_banquet_capacity_units_and_partitions():
    profiles = json.loads(Path("public/data/hotel_profiles.json").read_bytes())["profiles"]
    evidence = {p["hotel_id"]: p["banquet_evidence"] for p in profiles if "banquet_evidence" in p}
    for hotel, code in (
        ("le_meridien_taipei", "tpedm"), ("renaissance_taipei_shihlin", "tpesh"),
        ("le_meridien_taichung", "rmqmd"), ("kaohsiung_marriott", "khhmc"),
        ("sheraton_hsinchu", "tpehs"),
    ):
        assert f"/hotels/{code}-" in evidence[hotel]["source_url"]
    for hotel in ("le_meridien_taipei", "sheraton_hsinchu"):
        assert all("banquet_capacity" not in v for v in evidence[hotel]["venues"])
    hsinchu = evidence["sheraton_hsinchu"]["venues"][0]
    assert (hsinchu["chinese_banquet_round_tables"], hsinchu["partition_count"]) == (72, 3)
    grand, skylight = evidence["le_meridien_taichung"]["venues"]
    assert (grand["banquet_capacity"], grand["wedding_description_capacity"]) == (330, 500)
    assert [v["banquet_capacity"] for v in skylight["sections"]] == [110, 150]
    assert skylight["banquet_capacity"] == 250
    shihlin = evidence["renaissance_taipei_shihlin"]["venues"][0]
    assert shihlin["banquet_capacity"] == 330 and len(shihlin["sections"]) == 2
    khh = evidence["kaohsiung_marriott"]["venues"][0]
    assert (khh["area_sqm"], khh["ceiling_m"], khh["banquet_capacity"]) == (2877.1, 11, 2000)


@pytest.mark.skipif(not shutil.which("node"), reason="Node required for comparison test")
def test_banquet_comparison_filters_only_documented_main_venue_capacities():
    html = Path("public/hotels.html").read_text("utf8")
    assert "renderVenueComparison(items)" in html
    script = html[html.index("function compareVenues"):html.index("function renderVenueComparison")]
    script += """
const assert=require('node:assert/strict');
const profiles=JSON.parse(require('fs').readFileSync('public/data/hotel_profiles.json','utf8')).profiles;
const items=profiles.map(p=>({h:{id:p.hotel_id},p}));
const all=compareVenues(items,'banquet_capacity',0);
assert.ok(all.length>=26);
assert.ok(all.every(({v})=>v.venue_group==='banquet'));
assert.ok(all.some(r=>r.h.id==='intercontinental_taipei' && r.capacity===null));
assert.ok(!all.some(r=>r.v.venue==='Grand Ballroom I'));
const jr=items.filter(({h})=>h.id==='hotel_metropolitan_premier_taipei');
assert.deepEqual(compareVenues(jr,'schoolroom_capacity',1).map(r=>r.capacity),[90,72,36]);
assert.deepEqual(compareVenues(jr,'banquet_capacity',1).map(r=>r.capacity),[100,80,40,40,20]);
const selected=items.filter(({h})=>['w_taipei','le_meridien_taichung','intercontinental_taipei'].includes(h.id));
assert.deepEqual(compareVenues(selected,'banquet_capacity',400).map(r=>r.capacity),[804]);
assert.deepEqual(compareVenues(selected,'theater_capacity',400).map(r=>r.capacity),[950,680]);
assert.deepEqual(compareVenues(selected,'schoolroom_capacity',388).map(r=>r.capacity),[610,388]);
assert.deepEqual(compareVenues(selected,'reception_capacity',900).map(r=>r.capacity),[900]);
assert.equal(compareVenues(selected,'banquet_capacity',805).length,0);
assert.equal(compareVenues([{h:{},p:null}],'banquet_capacity',0).length,0);
"""
    subprocess.run(["node", "-"], input=script.encode(), check=True)


def test_okura_ballroom_divisions_and_meeting_layouts():
    profiles = json.loads(Path("public/data/hotel_profiles.json").read_bytes())["profiles"]
    hotel = next(p for p in profiles if p["hotel_id"] == "okura_prestige_taipei")
    chart = hotel["banquet_evidence"]
    assert chart["source_url"] == "https://www.okurataipei.com.tw/meeting-detail/business/"
    hall, small, *meetings = chart["venues"]
    assert (hall["area_sqm"], hall["banquet_capacity"], hall["theater_capacity"]) == (356, 286, 320)
    assert hall["partition_count"] == len(hall["sections"]) == 2
    assert [(v["area_sqm"], v["banquet_capacity"]) for v in hall["sections"]] == [(202, 117), (154, 104)]
    assert (small["area_sqm"], small["banquet_capacity"]) == (150, 26)
    assert "theater_capacity" not in small
    assert [m["area_sqm"] for m in meetings] == [37, 37, 37, 42]
    assert all(m["venue_group"] == "meeting" and m["schoolroom_capacity"] == 20 for m in meetings)
    plans = {v["floor_plan_url"] for v in [hall, *hall["sections"], *meetings]}
    assert len(plans) == 7 and plans.issubset(hotel["source_urls"])


def test_hilai_full_venue_does_not_sum_combined_layouts_or_infer_guest_counts():
    profiles = json.loads(Path("public/data/hotel_profiles.json").read_bytes())["profiles"]
    hotel = next(p for p in profiles if p["hotel_id"] == "grand_hilai_taipei")
    hall, = hotel["banquet_evidence"]["venues"]
    assert hall["source_url"] == "https://taipei.grand-hilai.com.tw/wedding/"
    assert hall["floor_plan_url"] == hotel["banquet_evidence"]["source_url"] + "#page=2"
    assert (hall["area_sqm"], hall["banquet_capacity"], hall["chinese_banquet_round_tables"]) == (2216, 1200, 120)
    assert "theater_capacity" not in hall
    sections = {v["venue"]: v for v in hall["sections"]}
    combined = sections["鉑金廳 A+B+C"]
    assert (combined["area_sqm"], combined["chinese_banquet_round_tables"]) == (1550, 91)
    assert (combined["theater_capacity"], combined["schoolroom_capacity"]) == (1548, 882)
    assert [sections[f"鉑金{k}廳"]["chinese_banquet_round_tables"] for k in "ABC"] == [23, 35, 23]
    assert sections["水晶D廳+E廳"]["chinese_banquet_round_tables"] == 8
    assert all("banquet_capacity" not in section for section in sections.values())


def test_jr_banquet_uses_documented_full_area_and_preserves_conflicting_classroom_counts():
    profiles = json.loads(Path("public/data/hotel_profiles.json").read_bytes())["profiles"]
    hotel = next(p for p in profiles if p["hotel_id"] == "hotel_metropolitan_premier_taipei")
    halls = hotel["banquet_evidence"]["venues"]
    assert [v["area_sqm"] for v in halls] == [218, 194, 104, 93, 84]
    assert [v["area_sqm"] for v in halls[0]["sections"]] == [69, 74, 76]
    for v, capacities in zip(halls[-2:], ([36, 30], [24, 30]), strict=True):
        assert "schoolroom_capacity" not in v
        assert [entry["capacity"] for entry in v["schoolroom_conflict"]] == capacities
        urls = {entry["source_url"] for entry in v["schoolroom_conflict"]}
        assert len(urls) == 2 and urls.issubset(hotel["source_urls"])

def test_mayfull_rental_area_and_description_have_distinct_sources():
    profiles = json.loads(Path("public/data/hotel_profiles.json").read_bytes())["profiles"]
    hotel = next(p for p in profiles if p["hotel_id"] == "grand_mayfull_taipei")
    evidence = hotel["banquet_evidence"]
    hall = next(v for v in evidence["venues"] if "Grand Ballroom" in v["venue"])
    assert evidence["source_type"] == "official"
    assert evidence["source_url"].endswith("/public/events/ballroom")
    assert hall["source_url"].endswith("/20240722_133418_715.pdf")
    assert {evidence["source_url"], hall["source_url"], hall["floor_plan_url"]} <= set(hotel["source_urls"])
    assert hall["pillar_free"] and hall["area_ping"] == 230
    assert hall["description_area_ping_greater_than"] == 300
    assert "area_sqm" not in hall


def test_palais_de_chine_keeps_wedding_tables_separate_from_general_capacity():
    profiles = json.loads(Path("public/data/hotel_profiles.json").read_bytes())["profiles"]
    hotel = next(p for p in profiles if p["hotel_id"] == "palais_de_chine")
    evidence = hotel["banquet_evidence"]
    hall = next(v for v in evidence["venues"] if v["venue"] == "5F 亮廳 Grand Hall")
    assert evidence["source_type"] == "official"
    assert {evidence["source_url"], hall["source_url"], hall["floor_plan_url"]} <= set(hotel["source_urls"])
    assert hall["ceiling_m"] == 5 and hall["chinese_banquet_round_tables"] == 32
    assert "banquet_capacity" not in hall


def test_humble_house_layouts_do_not_infer_banquet_guests_or_sum_partitions():
    profiles = json.loads(Path("public/data/hotel_profiles.json").read_bytes())["profiles"]
    hotel = next(p for p in profiles if p["hotel_id"] == "humble_house_taipei")
    hall = hotel["banquet_evidence"]["venues"][0]
    assert (hall["area_sqm"], hall["partition_count"]) == (702, 4)
    assert (hall["theater_capacity"], hall["schoolroom_capacity"]) == (720, 360)
    assert [s["area_sqm"] for s in hall["sections"]] == [482, 455, 241, 234, 221, 158, 82]
    for venue in [hall, *hall["sections"]]:
        assert "banquet_capacity" not in venue and "chinese_banquet_round_tables" not in venue


def test_kagaya_separate_halls_exclude_combined_setup_and_performance_stage():
    profiles = json.loads(Path("public/data/hotel_profiles.json").read_bytes())["profiles"]
    hotel = next(p for p in profiles if p["hotel_id"] == "radium_kagaya_taipei")
    halls = hotel["banquet_evidence"]["venues"]
    assert {v["venue"]: v["area_sqm"] for v in halls} == {
        "山嵐廳": 71.2, "松風廳": 100.2, "青雲廳": 74.85, "初雪廳": 41.14, "喜雨廳": 103.8,
    }
    assert len({v["source_url"] for v in halls}) == 5
    assert all("banquet_capacity" not in v for v in halls)
