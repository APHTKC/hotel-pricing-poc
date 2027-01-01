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


def test_profile_questions_keep_lounge_types_and_sources_separate():
    run_questions("""
const data=JSON.parse(require('fs').readFileSync('public/data/hotel_profiles.json','utf8'));
const profile=id=>data.profiles.find(h=>h.hotel_id===id);
const facts=(id,q,lang='zh')=>HotelQuestions.profileFacts(profile(id),intent(q),lang);
const w=facts('w_taipei','行政酒廊');
assert.equal(w[0].title,'酒吧 · WOOBAR');
assert.ok(w[0].url.endsWith('/tpewh-w-taipei/dining/'));
assert.ok(w[0].note.includes('01:00'));
assert.equal(w[1].title,'行政酒廊 · 待確認');
const ic=facts('intercontinental_taipei','行政酒廊費用');
assert.ok(ic[0].title.includes('洲際行政俱樂部'));
assert.equal(ic[1].url,'https://ictaipei.com/club/');
assert.ok(ic[1].note.includes('06:30'));
assert.equal(intent('行政酒廊費用').price,false);
assert.equal(intent('房價和餐廳').price,true);
assert.equal(facts('missing','有貴賓廳嗎')[0].title,'貴賓廳或酒廊 · 待確認');
""")


def test_question_stay_and_dining_details_across_languages():
    run_questions("""
const data=JSON.parse(require('fs').readFileSync('public/data/hotel_profiles.json','utf8'));
const p=data.profiles.find(h=>h.hotel_id==='intercontinental_taipei');
for(const [lang,question] of [['zh','入住時間和餐廳'],['en','check-out and dining'],['ja','チェックインとレストラン']]){
  const details=HotelQuestions.profileFacts(p,intent(question),lang);
  assert.ok(details[0].title.includes('15:00') && details[0].title.includes('12:00'));
  assert.equal(details[0].url,p.stay_times.source_url);
  assert.equal(details[0].note,p.stay_times.notes[lang]);
  assert.equal(details.length,p.restaurants.length+2);
  assert.equal(details[2].note,p.restaurants[0]['type_'+lang]);
}
const gds={stay_times:{source_type:'gds_directory',check_out:'11:00'}};
assert.equal(HotelQuestions.profileFacts(gds,intent('退房'),'zh')[0].label,'第三方資料');
assert.equal(intent('有什麼餐廳').facilities,false);
""")


def test_room_question_inventory_and_localized_sizes():
    run_questions("""
const {profiles}=JSON.parse(require('fs').readFileSync('public/data/hotel_profiles.json','utf8'));
const ic=profiles.find(h=>h.hotel_id==='intercontinental_taipei');
const w=profiles.find(h=>h.hotel_id==='w_taipei');
const facts=HotelQuestions.roomFacts;
const suite=facts(ic,'台北洲際開放式套房幾坪','zh');
assert.equal(suite.inventory,347);
assert.equal(suite.rows.length,1);
assert.equal(suite.rows[0].size,'43–48 m²（換算約 13.0–14.5 坪）');
assert.equal(facts(w,'W Taipei 房型','zh').rows[0].source,'OTA');
for(const [lang,q] of [['zh','房型'],['en','room sizes'],['ja','客室タイプ']]){
  assert.ok(intent(q).rooms);
  for(const p of profiles){
    const rows=facts(p,q,lang).rows;
    assert.deepEqual(rows.map(r=>r.name),p.room_snapshot.rooms.map(r=>r['name_'+lang]));
  }
}
""")


def test_room_questions_preserve_area_limits_and_scope():
    run_questions("""
assert.ok(intent('晶華有幾間客房').inventory);
assert.equal(intent('宴會廳面積').rooms,false);
assert.equal(intent('總房數').facilities,false);
const rooms=[{}, {size_sqm_min:76}, {size_sqm_max:40},
  {average_area_evidence:{average_sqm:39}}, {size_sqm:32,size_evidence:{approximate:true}}];
const result=HotelQuestions.roomFacts({room_snapshot:{rooms}},'房型','zh');
assert.equal(result.inventory,'待確認');
assert.deepEqual(result.rows.map(r=>r.size),['待確認','至少 76 m²','至多 40 m²','平均 39 m²','約 32 m²']);
""")


def test_banquet_questions_distinguish_capacity_and_conflicting_areas():
    run_questions("""
const {profiles}=JSON.parse(require('fs').readFileSync('public/data/hotel_profiles.json','utf8'));
const ask=(id,q)=>HotelQuestions.profileFacts(profiles.find(p=>p.hotel_id===id),intent(q),'zh');
const kagaya=ask('radium_kagaya_taipei','加賀屋宴會廳面積');
assert.ok(kagaya.some(v=>v.title==='初雪廳' && v.note.includes('41.14 m²') && v.url.endsWith('/hatuyuki-hall/')));
const pdc=ask('palais_de_chine','君品宴會廳桌數');
assert.ok(pdc[1].note.includes('中式圓桌數 32') && !pdc[1].note.includes('宴會人數'));
const mf=ask('grand_mayfull_taipei','美福宴會廳面積');
assert.ok(mf[1].note.includes('規格表 230 坪')&&mf[1].note.includes('場地介紹 > 300 坪'));
assert.ok(!mf[1].note.includes('m²'));
const w=ask('w_taipei','W Taipei 宴會廳面積和桌數');
assert.equal(w.length,3);
assert.equal(w[0].label,'場地平面圖');
for(const term of ['規格表 902.7 m²','場地介紹 > 1038 m²','宴會人數 804','中式圓桌數 66']){
  assert.ok(w[1].note.includes(term));
}
const ic=ask('intercontinental_taipei','台北洲際宴會廳照片');
assert.equal(ic[0].label,'場地照片');
assert.ok(ic[1].url.includes('ihg.com'));
assert.ok(ic[1].note.includes('宴會人數 待確認'));
const tc=ask('le_meridien_taichung','婚宴');
assert.equal(tc.length,3);
assert.ok(tc[1].note.includes('宴會人數 330')&&tc[1].note.includes('婚宴介紹人數 500'));
""")


def test_banquet_intent_and_missing_venue_evidence():
    run_questions("""
for(const [q,lang,missing] of [['婚宴場地多大','zh','待確認'],['How big is the ballroom?','en','Unknown'],['宴会場の広さ','ja','未確認']]){
  const topics=intent(q);
  assert.ok(topics.banquet&&!topics.rooms&&!topics.facilities);
  assert.ok(HotelQuestions.profileFacts(null,topics,lang)[0].title.includes(missing));
}
assert.equal(intent('婚宴多少錢').price,false);
assert.ok(intent('宴會廳與房價').price);
""")


def test_question_taipei_stay_date_and_unsupported_filters():
    run_questions("""
const now=Date.parse('2026-12-31T15:59:59Z');
const parse=(q,t=now)=>HotelQuestions.stayDate(q,t);
for(const q of ['明天房價','tomorrow rates','明日の料金','2027-01-01','1月1日','１／１','2027年1月1日']){
  assert.equal(parse(q).date,'2027-01-01');
}
assert.equal(parse('今晚').date,'2026-12-31');
assert.equal(parse('今天',now+1000).date,'2027-01-01');
assert.equal(parse('明後日').date,'2027-01-02');
assert.equal(parse('最近房價').date,null);
for(const q of ['今天和明天','明天三人房價','明天套房','明天含早','2027-02-29','2026-12-30','1/2到1/3','明天最低房價']){
  assert.ok(parse(q).unsupported,q);
}
""")


def test_question_requested_date_never_borrows_other_prices_or_timestamps():
    run_questions("""
const now=Date.parse('2026-12-31T15:00:00Z');
const row={hotel_id:'a',adults:2,rooms:1,children:0,nights:1,total_twd:8500,
  check_in:'2027-01-01',check_out:'2027-01-02',source_platform:'official',
  queried_at:new Date(now-3600000).toISOString()};
const rows=[row,{...row,source_platform:'booking_com',total_twd:7200},
  {...row,check_in:'2027-01-02',check_out:'2027-01-03',total_twd:1,queried_at:new Date(now).toISOString()}];
const [direct,ota]=quotes(rows,'a',now,'2027-01-01');
assert.equal(direct.row.total_twd,8500);
assert.equal(ota.row.total_twd,7200);
assert.ok(quotes(rows,'a',now,'2027-01-03').every(r=>!r.row&&r.last===null));
""")


def test_cross_hotel_capacity_by_city_and_layout():
    run_questions("""
const read=file=>JSON.parse(require('fs').readFileSync('public/data/'+file+'.json','utf8'));
const hotels=read('hotels').hotels;
const profiles=new Map(read('hotel_profiles').profiles.map(p=>[p.hotel_id,p]));
const search=q=>HotelQuestions.venueSearch(q,hotels,profiles);
const cy=q=>search(q).hits.filter(x=>x.h.id==='voco_chiayi');
assert.deepEqual(cy('宴會廳 40 桌').map(x=>[x.capacity,x.overview]),[[42,40]]);
assert.equal(cy('宴會廳 41 桌').length,0);
assert.equal(cy('宴會廳 40 人').length,0);
const q='臺北哪些宴會廳能坐 500 人？';
assert.equal(match(q,hotels,read('hotel_names_zh').names).length,0);
const result=search(q);
assert.ok(result.unknown>0);
assert.ok(result.hits.every(x=>x.h.city==='Taipei'&&x.capacity>=500&&x.url.startsWith('https://')));
assert.ok(result.hits.some(x=>x.h.id==='w_taipei'&&x.capacity===804));
assert.ok(!result.hits.some(x=>x.h.id==='intercontinental_taipei'));
assert.deepEqual(result.hits.map(x=>x.capacity),result.hits.map(x=>x.capacity).sort((a,b)=>a-b));
assert.ok(search('Taipei theater banquet 950 guests').hits.some(x=>x.venue==='MEGA'));
assert.ok(!search('台北の宴会場 ９５０名').hits.some(x=>x.venue==='MEGA'));
assert.ok(search('Taipei theater banquet 720 guests').hits.some(x=>x.h.id==='humble_house_taipei'));
assert.ok(!search('台北宴會廳 50 人').hits.some(x=>x.h.id==='humble_house_taipei'));
assert.ok(search('台北宴會廳 32 桌').hits.some(x=>x.h.id==='palais_de_chine'));
assert.ok(!search('台北宴會廳 33 桌').hits.some(x=>x.h.id==='palais_de_chine'));
assert.ok(!search('台北宴會廳 320 人').hits.some(x=>x.h.id==='palais_de_chine'));
assert.ok(search('台北宴會廳 66 桌').hits.some(x=>x.venue==='MEGA'));
assert.equal(search('New Taipei banquet 500 guests').hits.length,0);
assert.equal(search('台中宴會廳 500 人').hits.length,0);
""")


def test_venue_search_rejects_ambiguous_limits_and_never_sums_sections():
    run_questions("""
const h={id:'a',city:'Taipei'};
const hall={venue_group:'banquet',banquet_capacity:200,sections:[{banquet_capacity:999}]};
const profiles=new Map([['a',{banquet_evidence:{source_type:'official',venues:[
  hall,hall,{venue_group:'meeting',banquet_capacity:999}
]}}]]);
const search=q=>HotelQuestions.venueSearch(q,[h],profiles);
assert.equal(search('宴會廳 300 人').hits.length,0);
assert.equal(search('台北宴會廳'),null);
for(const q of ['宴會廳 500 人以下','台北高雄宴會廳 500 人','宴會廳 300-500 人','宴會廳 400 人 40 桌','宴會廳 500 人價格']){
  assert.ok(search(q).unsupported,q);
}
""")


def test_lodging_filters_require_explicit_supported_conditions():
    run_questions("""
const parse=HotelQuestions.lodgingFilter;
const q='台北有哪些飯店有泳池、行政酒廊，房價低於一萬元？';
assert.deepEqual(parse(q),{fields:['pool','club'],city:'Taipei',limit:10000,exclusive:true});
assert.equal(parse('Taipei hotels with pool under TWD 10,000').limit,10000);
assert.equal(parse('台北のプール付きホテル 10000台湾ドル以下').exclusive,false);
assert.equal(parse('新北有健身房的飯店').city,'New Taipei');
for(const q of ['台北沒有泳池的飯店','台中泳池房價','台北泳池 100 美元以下','台北泳池或健身房','泳池套房低於10000']){
  assert.ok(parse(q).unsupported,q);
}
""")


def test_lodging_screen_excludes_old_rates_ota_and_unconfirmed_access():
    run_questions("""
const {lodgingFilter,lodgingResults}=HotelQuestions;
const now=Date.parse('2027-01-01T00:00Z');
const hotels=['ok','bar','unknown','old','ota','equal'].map(id=>({id,city:'Taipei'}));
const profiles=new Map(hotels.map(({id})=>[id,{facilities:{pool:id==='unknown'?null:true},
  lounge:{available:true,kind:id==='bar'?'bar_lounge':'executive_club'}}]));
const rows=async id=>[{
  hotel_id:id,source_platform:id==='ota'?'booking_com':'official',total_twd:id==='equal'?10000:9800,
  check_in:'2027-01-02',check_out:'2027-01-03',adults:2,rooms:1,nights:1,children:0,
  queried_at:new Date(now-36*3600000-(id==='old'?1:0)).toISOString()
}];
(async()=>{
  const filter=lodgingFilter('台北泳池行政酒廊低於10000');
  const search=()=>lodgingResults(filter,hotels,profiles,rows,now);
  const result=await search();
  assert.deepEqual(result.hits.map(x=>x.h.id),['ok']);
  assert.equal(result.unknown,2);
  assert.equal(result.missing,2);
  filter.exclusive=false;
  assert.deepEqual((await search()).hits.map(x=>x.h.id),['ok','equal']);
})().catch(e=>{console.error(e);process.exitCode=1});
""")


def test_date_and_budget_are_parsed_independently_for_lodging():
    run_questions("""
const now=Date.parse('2026-12-31T12:00Z');
const parse=q=>HotelQuestions.lodgingFilter(q,now);
for(const q of ['台北明天有泳池的飯店房價低於一萬元','Taipei hotels with pool tomorrow under TWD 10000','台北のプール付きホテル 1月1日 10000台湾ドル未満']){
  assert.deepEqual(parse(q),{fields:['pool'],city:'Taipei',date:'2027-01-01',limit:10000,exclusive:true});
}
assert.deepEqual(parse('台北 2027-01-01 入住房價').fields,[]);
for(const q of ['台北昨天泳池房價','台北 2/30 泳池房價','台北今天和明天房價','台北 1/1 到 1/2 房價']){
  assert.ok(parse(q).unsupported,q);
}
""")


def test_city_search_never_falls_back_to_a_different_checkin():
    run_questions("""
const now=Date.parse('2026-12-31T12:00Z');
const hotels=[{id:'a',city:'Taipei'},{id:'b',city:'Taipei'},{id:'c',city:'New Taipei'}];
const row={adults:2,rooms:1,children:0,nights:1,source_platform:'official',
  check_in:'2026-12-31',check_out:'2027-01-01',queried_at:new Date(now).toISOString(),total_twd:1};
const rows=async id=>[{...row,hotel_id:id},{...row,hotel_id:'a',check_in:'2027-01-01',
  check_out:'2027-01-02',queried_at:new Date(now-3600000).toISOString(),total_twd:6200}];
(async()=>{
  const search=q=>HotelQuestions.lodgingResults(HotelQuestions.lodgingFilter(q,now),hotels,new Map(),rows,now);
  const result=await search('台北明天房價');
  assert.deepEqual(result.hits.map(hit=>hit.row.total_twd),[6200]);
  assert.equal(result.missing,1);
  assert.equal((await search('台北明天房價低於6000元')).hits.length,0);
})().catch(e=>{console.error(e);process.exitCode=1});
""")


def test_history_question_uses_taipei_calendar_months():
    run_questions("""
const parse=q=>HotelQuestions.historyPeriod(q,Date.parse('2026-12-31T16:00:00Z'));
for(const q of ['晶華上個月房價','last month rates','先月の料金']){
  assert.deepEqual(parse(q),{period:'2026-12',days:31});
}
assert.deepEqual(parse('本月房價'),{period:'2027-01',days:1});
assert.deepEqual(parse('2024年2月均價'),{period:'2024-02',days:29});
for(const q of ['上月入住房價','明天房價','2027-02-01 rates','2026-12-01 房價','上月早餐房價']){
  assert.equal(parse(q),null);
}
""")


def test_history_question_uses_verified_period_samples_and_missing_days():
    run_questions("""
const data={metric_scope:'verified_official_only',periods:{'2027-01':{hotels:[
  {hotel_id:'a',observations:99,median_twd:5000,average_twd:6900}]}},
  daily:[{hotel_id:'a',queried_date:'2027-01-01',observations:99},
         {hotel_id:'b',queried_date:'2027-01-02',observations:5}]};
const get=id=>HotelQuestions.historyStats(data,id,{period:'2027-01',days:2});
assert.deepEqual(get('a').missing,['2027-01-02']);
assert.equal(get('a').item.median_twd,5000);
assert.equal(get('c'),null);
data.metric_scope='all';
assert.throws(()=>get('a'));
""")


def test_rate_center_separates_ota_staleness_and_daily_lows():
    run_questions(Path("public/assets/js/rate-center.js").read_text("utf8") + """
const now=Date.parse('2026-12-31T16:00:00Z');
const row=(id,hours,price=5000,source='official',day=2)=>({
  hotel_id:id,nightly_adr_twd:price,source_platform:source,
  queried_at:new Date(now-hours*3600000).toISOString(),check_in:'2027-01-0'+day
});
const rows=[row('old',73),row('old',0,1,'booking_com'),row('edge',72),
  row('ota',300,2,'expedia_group'),row('future',-1),row('new',0),row('yesterday',1),
  ...[2,3,4,5,6].map(d=>row('sample',36,d===6?6250:5000,'official',d)),
  row('sample',36,99999),row('sample',37,1,'official',6)];
const result=RateCenter.analyze(rows,now);
assert.deepEqual(result.updates.map(r=>r[0]),['new']);
assert.deepEqual(result.overdue.map(r=>r[0]),['old']);
assert.deepEqual(result.ota.map(r=>r[0]),['ota']);
assert.deepEqual(result.peaks,[{id:'sample',date:'2027-01-06',value:6250,base:5000,count:5}]);
""")


def test_jr_localized_room_names_keep_official_sources_and_area_ranges():
    run_questions("""
const read=file=>JSON.parse(require('fs').readFileSync('public/data/'+file+'.json','utf8'));
const id='hotel_metropolitan_premier_taipei';
const hotel=read('hotel_profiles').profiles.find(p=>p.hotel_id===id);
const facts=(name,lang)=>HotelQuestions.roomFacts(hotel,name,lang).rows;
const ja=facts('デラックスツイン','ja');
assert.equal(ja.length,1);
assert.equal(ja[0].size,'36–39 m²');
assert.equal(ja[0].url,'https://taipei.hotel-metropolitan.com/ja/stay/rooms/');
assert.equal(ja[0].date,'2027-01-01');
assert.equal(facts('Deluxe Twin','en')[0].url,'https://taipei.hotel-metropolitan.com/stay/rooms/');
assert.equal(facts('房型','zh')[0].url,hotel.room_snapshot.source_url);
assert.equal(facts('Deluxe Premier Twin with Extra Bed','ja')[0].name,'デラックスプレミアトリプル');
const dim=read('room_type_dimension').room_types.filter(r=>r.hotel_id===id);
assert.equal(dim.length,21);
for(const r of dim){
  const source=hotel.room_snapshot.rooms.find(x=>x.name_en===r.name_en);
  assert.equal(r.stable_room_type_id,source.stable_room_type_id);
  assert.notEqual(r.name_ja,r.name_en);
  assert.equal(r.evidence.name_sources.ja,ja[0].url);
}
""")
