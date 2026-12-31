import shutil
import subprocess
from pathlib import Path

import pytest


def run_questions(script):
    if not shutil.which("node"):
        pytest.skip("Node required for local question tests")
    html = Path("public/hotels.html").read_text("utf8")
    assert 'id="hotelAsk"' in html and 'src="./assets/js/hotel-questions.js"' in html
    code = Path("public/assets/js/hotel-questions.js").read_text("utf8")
    subprocess.run(["node", "-"], input=(code + """
const assert=require('node:assert/strict');
const {match,intent,quotes}=HotelQuestions;
""" + script).encode(), check=True)


def test_question_names_and_scope():
    run_questions("""
const read=file=>JSON.parse(require('fs').readFileSync('public/data/'+file+'.json','utf8'));
const hotels=read('hotels').hotels,names=read('hotel_names_zh').names;
const ids=q=>match(q,hotels,names).map(h=>h.id);
assert.deepEqual(ids('臺北洲際有什麼設施？'),['intercontinental_taipei']);
assert.deepEqual(ids('W Taipei 最近房價多少？'),['w_taipei']);
assert.deepEqual(ids('文華東方房價'),['mo_taipei']);
assert.ok(ids('洲際').length>=3);
assert.deepEqual(ids('完全未知的旅館'),[]);
assert.equal(intent('最近房價').price,true);
assert.equal(intent('W Taipeiの宿泊料金').price,true);
assert.equal(intent('pool and rates').facilities,true);
for(const q of ['明天房價','三人房價','2027-02-01 rates','suite price','平均房價']){
  assert.ok(intent(q).specific);
}
""")


def test_question_rates_respect_taipei_midnight_freshness_and_sources():
    run_questions("""
const now=Date.parse('2026-12-31T16:00:00Z');
const sample={hotel_id:'a',adults:2,rooms:1,children:0,nights:1,total_twd:6500,
  check_in:'2027-01-01',check_out:'2027-01-02',source_platform:'official',
  queried_at:new Date(now-36*3600000).toISOString()};
const rows=[sample,...[{hotel_id:'b'},{adults:1},{rooms:2},{children:1},{nights:2},
  {check_in:'2026-12-31',check_out:'2027-01-01'},{check_out:'2027-01-04'},
  {queried_at:'2027-01-01T01:00:00Z'},{queried_at:'bad'},{total_twd:0}].map(
  change=>({...sample,total_twd:1,...change})),{...sample,total_twd:4000,source_platform:'booking_com'}];
const [official,ota,missing]=quotes(rows,'a',now);
assert.equal(official.row.total_twd,6500);
assert.equal(official.age,36);
assert.equal(ota.row.total_twd,4000);
assert.equal(missing.last,null);
const future={...sample,check_in:"2027-01-04",check_out:"2027-01-05"};
assert.ok(quotes([future],'a',now+36*3600000)[0].row);
assert.equal(quotes([future],'a',now+36*3600000+1)[0].row,null);
assert.equal(quotes([sample],'a',now+86400000)[0].row,null);
""")


def test_question_pair_keeps_order_and_ambiguous_brands_separate():
    run_questions("""
const read=file=>JSON.parse(require('fs').readFileSync('public/data/'+file+'.json','utf8'));
const hotels=read('hotels').hotels,names=read('hotel_names_zh').names;
const pair=q=>HotelQuestions.pair(q,hotels,names)?.map(group=>group.map(h=>h.id));
assert.deepEqual(pair('晶華跟台北洲際有哪些設施？'),[['regent_taipei'],['intercontinental_taipei']]);
assert.deepEqual(pair('文華東方跟 W Taipei 最近房價'),[['mo_taipei'],['w_taipei']]);
assert.deepEqual(pair('台北洲際跟W哪家比較便宜'),[['intercontinental_taipei'],['w_taipei']]);
assert.deepEqual(pair('Regent Taipei vs W Taipei facilities'),[['regent_taipei'],['w_taipei']]);
assert.deepEqual(pair('台北洲際とW Taipeiの設備'),[['intercontinental_taipei'],['w_taipei']]);
assert.deepEqual(pair('洲際跟晶華最近房價')[1],['regent_taipei']);
assert.ok(pair('洲際跟晶華最近房價')[0].length>=3);
assert.equal(pair('洲際最近房價'),undefined);
assert.equal(pair('晶華跟晶華'),undefined);
assert.equal(pair('W Taipei pool and gym'),undefined);
assert.equal(pair('和苑三井花園飯店台北忠孝'),undefined);
assert.equal(intent('哪間比較便宜').price,true);
""")
