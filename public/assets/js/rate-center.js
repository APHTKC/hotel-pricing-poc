// All-property snapshot. A filter or OTA refresh must not reset official freshness.
const RateCenter=(()=>{
  const day=ms=>new Date(ms+8*3600000).toISOString().slice(0,10);
  function analyze(rows,now){
    const today=day(now),until=day(now+30*86400000);
    const direct=new Map(),otas=new Map(),floors=new Map();
    for(const r of rows){
      const id=r.hotel_id,ms=Date.parse(r.queried_at),price=Number(r.nightly_adr_twd);
      if(!id||!Number.isFinite(ms)||ms>now||!Number.isFinite(price)||price<=0)continue;
      const official=r.source_platform==='official';
      if(!official&&!['booking_com','expedia_group'].includes(r.source_platform))continue;
      const stamps=official?direct:otas;
      if(!stamps.has(id)||stamps.get(id)<ms)stamps.set(id,ms);
      if(!official||now-ms>36*3600000||!(r.check_in>today&&r.check_in<=until))continue;
      if(!floors.has(id))floors.set(id,new Map());
      const dates=floors.get(id);
      dates.set(r.check_in,Math.min(price,dates.get(r.check_in)??Infinity));
    }
    const peaks=[];
    for(const [id,dates] of floors){
      if(dates.size<5)continue;
      const sorted=[...dates.values()].sort((a,b)=>a-b),mid=Math.floor(sorted.length/2);
      const base=sorted.length%2?sorted[mid]:(sorted[mid-1]+sorted[mid])/2;
      for(const [date,value] of dates){
        if(value>=1.25*base)peaks.push({id,date,value,base,count:dates.size});
      }
    }
    return {
      today, eligible:[...floors.values()].filter(d=>d.size>=5).length,
      updates:[...direct].filter(([,ms])=>day(ms)===today).sort((a,b)=>b[1]-a[1]),
      overdue:[...direct].filter(([,ms])=>now-ms>72*3600000).sort((a,b)=>a[1]-b[1]),
      ota:[...otas].filter(([id])=>!direct.has(id)).sort((a,b)=>b[1]-a[1]),
      peaks:peaks.sort((a,b)=>a.date.localeCompare(b.date)||b.value/b.base-a.value/a.base)
    };
  }
  function render(root,rows,digest,catalog,lang,hotelName,money,esc,now){
    const l={
      zh:['房價情報中心','今日官網更新','官網逾 72 小時','僅有 OTA 紀錄','同商品調價 >10%','未來 30 天高價日','全站 · 台北時間','最後查價','無符合紀錄','同入住日、同商品，官網每晚中位價','可比商品','無可比商品','近 36 小時官網樣本，逐館比較未來 30 天各入住日最低每晚房價。至少 5 天，較中位數高 25% 以上才列出。房型及方案可能不同。','中位數','天','歷史紀錄，請核對日期','入住','缺少調價資料'],
      en:['Rate intelligence','Updated today','Over 72h old','OTA records only','Changes >10%','High dates · 30d','All hotels · Taipei time','Last checked','No matches','Same stay and product, median direct nightly rate','Matched products','No comparable products','Official samples within 36h. Daily lows at least 25% above the hotel median across 5+ stay dates in the next 30 days. Rooms and plans may vary.','Median','days','Historical records. Check dates.','Check-in','No repricing data'],
      ja:['料金情報','本日の公式更新','公式 72時間超','OTA記録のみ','同一商品変動 >10%','30日間の高値日','全施設・台北時間','最終取得','該当なし','同じ宿泊日・商品の公式1泊料金の中央値','比較商品数','比較可能な商品なし','36時間以内の公式料金。今後30日で5日以上の宿泊日があり、各日の最安値が施設別中央値を25%以上上回る日。客室やプランは異なる場合があります。','中央値','日','過去の記録です。日付をご確認ください。','宿泊日','変動データなし']
    }[lang];
    const info=analyze(rows,now);
    const names=new Map(catalog.map(h=>[h.id,hotelName(h.id,h.name)]));
    const line=(id,text)=>`<li><a href="./hotels.html#${encodeURIComponent(id)}">${esc(names.get(id)||id)}</a><span>${esc(text)}</span></li>`;
    const times=items=>items.map(([id,ms])=>line(id,new Date(ms+28800000).toISOString().slice(0,16).replace('T',' ')));
    const alerts=digest?.product_alerts;
    const changes=(alerts?.changes||[]).map(r=>line(r.hotel_id,
      `${l[16]} ${r.check_in} – ${r.check_out} · ${r.room_name||r.room_id} · ${r.plan} · ${money(r.previous_twd)} → ${money(r.current_twd)} (${r.change_pct>0?'+':''}${(100*r.change_pct).toFixed(1)}%)`));
    const peaks=info.peaks.map(r=>line(r.id,`${r.date} · ${money(r.value)} · ${l[13]} ${money(r.base)} (${r.count} ${l[14]})`));
    const groups=[times(info.updates),times(info.overdue),times(info.ota),changes,peaks];
    const notes=[l[7],l[7],l[15]+' · '+l[7],alerts?`${digest.comparison_date} → ${digest.latest_date} · ${l[9]} · ${l[10]} ${alerts.matched}`:l[17],l[12]+' · '+({zh:'達樣本門檻的飯店',en:'Eligible hotels',ja:'対象施設数'}[lang])+' '+info.eligible];
    const active=Number(root.querySelector('[aria-expanded=true]')?.dataset.group??-1);
    root.innerHTML=`<div class="rate-title"><strong>${l[0]}</strong><small>${l[6]} · ${info.today}</small></div><div class="rate-choices">${groups.map((items,i)=>
      `<button type="button" data-group="${i}" aria-controls="rateResults" aria-expanded="false">${l[i+1]}<b>${(i===3&&!alerts?.matched)||(i===4&&!info.eligible)?'—':items.length}</b></button>`).join('')}</div><div id="rateResults" hidden></div>`;
    const result=root.querySelector('#rateResults');
    const buttons=[...root.querySelectorAll('button')];
    function select(i){
      const open=buttons[i].getAttribute('aria-expanded')!=='true';
      buttons.forEach((b,j)=>b.setAttribute('aria-expanded',String(open&&i===j)));
      result.hidden=!open;
      const empty=i===4&&!info.eligible?l[11]:i===3&&!alerts?.matched?(alerts?l[11]:''):l[8];
      result.innerHTML='<p>'+esc(notes[i])+'</p>'+(groups[i].length?'<ul>'+groups[i].join('')+'</ul>':empty);
    }
    buttons.forEach((b,i)=>b.onclick=()=>select(i));
    if(active>=0)select(active);
  }
  return {analyze,render};
})();
