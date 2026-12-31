import json
from pathlib import Path
import shutil
import subprocess

import pytest


def test_benchmark_venue_evidence_and_counts():
    profiles = json.loads(Path("public/data/hotel_profiles.json").read_bytes())["profiles"]
    evidence = {p["hotel_id"]: p["banquet_evidence"] for p in profiles if "banquet_evidence" in p}
    for hotel, count in {
        "capella_taipei": 1, "intercontinental_taipei": 1, "regent_taipei": 2,
        "mo_taipei": 2, "grand_hyatt_taipei": 2, "w_taipei": 2,
        "shangrila_taipei": 2, "taipei_marriott": 2, "sheraton_grand_taipei": 3,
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
  const w=render('w_taipei');
  assert.ok(w.includes(venueLabels[lang][1]+' 2 ·'));
  assert.ok(w.includes('(8)') && !w.split('<details>')[0].includes('STUDIO'));
  assert.ok(w.includes('902.7') && w.includes('1,038'));
  assert.ok(render('intercontinental_taipei').includes(venueLabels[lang][6]));
  assert.equal(render('regent_taipei').split('.pdf"').length,3);
  assert.equal(banquetDetail({}),'');
}
"""
    subprocess.run(["node", "-"], input=script.encode(), check=True)
