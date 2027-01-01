// Read-only retrieval from the same profiles and per-hotel snapshots as hotels.html.
const HotelQuestions = (() => {
  const normalize = value => (value || '').normalize('NFKC').toLowerCase()
    .replaceAll('臺','台').replace(/[\s·・,，.、\-＿_]/g,'');
  const aliases = {
    w_taipei:['w飯店','台北w','w台北','wタイペイ'],
    mo_taipei:['文華東方','マンダリンオリエンタル台北'],
    regent_taipei:['晶華','リージェント台北'],
    intercontinental_taipei:['インターコンチネンタル台北'],
    mitsui_garden_taipei_zhongxiao:['三井花園','三井ガーデンホテル台北忠孝']
  };
  function match(query,catalog,names){
    const text=normalize(query);
    const matches=catalog.filter(h=>{
      const zh=normalize(names[h.id]||h.name_zh);
      const short=zh.replace(/(大飯店|飯店|酒店)$/,'');
      if(h.id==='w_taipei' && /(?:^|比較|跟|與|和)w(?:$|的|最近|房價|設施|哪)/.test(text))return true;
      if((aliases[h.id]||[]).some(alias=>text.includes(normalize(alias))))return true;
      return [zh,short,h.name,h.short_name,h.name_ja]
        .map(normalize).some(name=>name.length>=3 && text.includes(name));
    });
    if(matches.length)return matches;
    const brands=['洲際','intercontinental','インターコンチネンタル','萬豪','喜來登','艾美','老爺','漢來','希爾頓','大倉','嘉佩樂','香格里拉','君悅','凱達','寒舍','福華'];
    return catalog.filter(h=>brands.some(b=>text.includes(b)&&normalize((names[h.id]||h.name_zh||'')+h.name).includes(b)));
  }
  function pair(query,catalog,names){
    // Resolve each side separately. A brand alone is not a pair of hotels.
    for(const separator of query.matchAll(/跟|與|和(?!苑)|、|と|\b(?:versus|vs|and)\b/gi)){
      const left=match(query.slice(0,separator.index),catalog,names);
      const right=match(query.slice(separator.index+separator[0].length),catalog,names);
      if(left.length && right.length){
        if(left.length===1 && right.length===1 && left[0].id===right[0].id)return null;
        return [left,right];
      }
    }
    return null;
  }
  function intent(query){
    const stay=/入住時間|入住幾點|退房|幾點.*入住|何時.*入住|辦理入住|check[ -]?(?:in|out)\b|チェック(?:イン|アウト)/i.test(query);
    const lounge=/貴賓廳|俱樂部|行政廳|行政樓層|酒廊|酒吧|交誼廳|lounge|club access|ラウンジ|クラブフロア/i.test(query);
    const dining=/餐廳|餐飲|餐館|美食|用餐|restaurant|dining|レストラン|ダイニング/i.test(query);
    const inventory=/客房數|總房數|幾間房|幾間客房|多少間房|多少間客房|房間數|room count|how many (?:guest )?rooms|客室数|何室/i.test(query);
    const banquet=/宴會|宴客|婚宴|宴席|宴会|披露宴|バンケット|ballroom|banquet|平面圖|floor plan|フロア図/i.test(query);
    const rooms=/房型|客房面積|房間面積/i.test(query)||(!banquet&&!/場地|會議|泳池|pool|ballroom|meeting/i.test(query)&&/面積|坪數|幾坪|幾平方|多大|房間大小|客房大小|room (?:types?|sizes?|areas?|categories)|square met|how (?:big|large)|客室タイプ|部屋タイプ|広さ|平米|何㎡/i.test(query));
    const pricedService=banquet||stay||lounge||dining;
    const roomPrice=/房價|房費|room (?:price|rate)|宿泊費|宿泊料金/i.test(query);
    const price=roomPrice||(!pricedService&&/便宜|較貴|cheaper|expensive|安い|價|多少錢|費用|房費|price|rates?\b|cost|料金|いくら|宿泊費/i.test(query));
    const facilities=/設施|泳池|健身|桑拿|蒸氣|三溫暖|水療|spa|pool|gym|fitness|amenit|facilit|設備|プール|ジム|サウナ|スパ/i.test(query);
    const specific=/\d|明天|今晚|今天|週末|周末|上月|下月|明日|今夜|today|tonight|tomorrow|weekend|suite|套房|[一二兩三四五六七八九十]位|[一二兩三四五六七八九十]人|[一二兩三四五六七八九十]晚|[一二三四五六七八九十]月|歷史|平均|最低|最便宜|去年|last month|cheapest|average|[a-z]+ guests|家族|週末|昨日/i.test(query);
    return {price,banquet,inventory,rooms,facilities:facilities||(!price&&!pricedService&&!inventory&&!rooms),specific,stay,lounge,dining};
  }
  function requestedCities(text){
    const areas=['新北','台北','台中','高雄','新竹','台南','嘉義','南投','宜蘭','花蓮','台東','澎湖'];
    const cities=['New Taipei','Taipei','Taichung','Kaohsiung','Hsinchu','Tainan','Chiayi','Nantou','Yilan','Hualien','Taitung','Penghu'];
    const scope=text.replaceAll('new taipei','新北');
    return cities.filter((city,i)=>scope.includes(areas[i])||scope.includes(city.toLowerCase()));
  }
  function dateTokens(text){
    return [...text.matchAll(/(?<!\d)(?:(\d{4})[-/年])?(\d{1,2})[月/-](\d{1,2})(?!\d)[日號]?|今天|今日|今晚|今夜|明天|明日|後天|明後日|\b(?:today|tonight|tomorrow)\b/gi)];
  }
  function lodgingFilter(query,now=Date.now()){
    let text=query.normalize('NFKC').replaceAll('臺','台').toLowerCase();
    const fields=[];
    for(const [key,pattern] of [
      ['pool',/游泳池|泳池|(?:swimming )?pool|プール/g],
      ['fitness',/健身房|健身中心|gym|fitness center|ジム/g],
      ['spa',/水療|spa|スパ/g],['sauna',/三溫暖|桑拿|sauna|サウナ/g],
      ['club',/行政酒廊|行政俱樂部|executive (?:lounge|club)|エグゼクティブラウンジ/g]
    ]){
      if(pattern.test(text)){fields.push(key);text=text.replace(pattern,' ')}
    }
    const tokens=dateTokens(text);
    if(!fields.length&&!/房價|價格|rates?|prices?|料金/.test(text))return null;
    if(tokens.length>1)return {unsupported:true};
    let date;
    if(tokens.length){
      const token=tokens[0][0];
      date=stayDate(token,now).date;
      if(!date)return {unsupported:true};
      text=text.replace(token,' ').replace(/入住|check[ -]?in|チェックイン/g,' ');
    }
    const cities=requestedCities(text);
    text=text.replace(/新北|台北|台中|高雄|新竹|台南|嘉義|南投|宜蘭|花蓮|台東|澎湖|new taipei|taipei|taichung|kaohsiung|hsinchu|tainan|chiayi|nantou|yilan|hualien|taitung|penghu/g,' ');
    const price=/(低於|不到|小於|不超過|under|below|up to|未満|<=|<)?\s*(?:nt\$|twd|台幣|新台幣)?\s*(\d{1,3}(?:,\d{3})+|\d+|一)(萬)?\s*(?:元|twd|台湾ドル)?\s*(以下|以內|未満)?/.exec(text);
    let limit=null,exclusive=false;
    if(price){
      if(!price[1]&&!price[4]||price[1]&&price[4]||price[2]==='一'&&!price[3])return {unsupported:true};
      limit=Number(price[2].replaceAll(',','').replace('一','1'))*(price[3]?10000:1);
      exclusive=['低於','不到','小於','under','below','未満','<'].includes(price[1]||price[4]);
      text=text.replace(price[0],' ');
    }
    if(!fields.length&&!cities.length)return {unsupported:true};
    if(!limit&&!date&&/房價|價格|price|rate|料金/.test(text))return {unsupported:true};
    const rest=text.replace(/哪些|哪幾家|哪家|有哪些|飯店|酒店|旅館|住宿|有|的|和|與|且|及|同時|提供|附設|設有|請問|全台灣|全台|官網|房價|價格|每晚|市|嗎|which|hotels?|have|with|and|in|rates?|prices?|per night|ホテル|の|と|がある|付き|料金|は|[\s,、?。]/g,'');
    if(rest||cities.length>1||limit===0)return {unsupported:true};
    return {fields,city:cities[0],limit,exclusive,...(date?{date}:{})};
  }
  async function lodgingResults(filter,catalog,profiles,rows,now){
    const hits=[];
    let unknown=0,missing=0;
    for(const h of catalog){
      if(filter.city&&filter.city!==h.city)continue;
      const p=profiles.get(h.id);
      const flags=filter.fields.map(k=>{
        if(k!=='club')return p?.facilities?.[k];
        if(p?.lounge?.available===false)return false;
        return p?.lounge?.available===true&&['executive_club','executive_lounge'].includes(p.lounge.kind)?true:null;
      });
      if(flags.includes(false))continue;
      if(!flags.every(v=>v===true)){unknown++;continue}
      hits.push({h,p});
    }
    if(filter.limit==null&&!filter.date)return {hits,unknown,missing};
    // Bound concurrent reads of the existing static detail shards.
    for(let i=0;i<hits.length;i+=4){
      await Promise.all(hits.slice(i,i+4).map(async hit=>{
        const official=quotes(await rows(hit.h.id),hit.h.id,now,filter.date)[0];
        if(!official.row||official.age>36){missing++;return}
        const amount=Number(official.row.total_twd);
        if(filter.limit==null||(filter.exclusive?amount<filter.limit:amount<=filter.limit))hit.row=official.row;
      }));
    }
    return {hits:hits.filter(x=>x.row).sort((a,b)=>a.row.total_twd-b.row.total_twd),unknown,missing};
  }
  function venueSearch(query,catalog,profiles){
    const text=query.normalize('NFKC').replaceAll('臺','台').toLowerCase();
    if(!/宴會|宴客|婚宴|宴会|披露宴|ballroom|banquet/.test(text))return null;
    const counts=[...text.matchAll(/(\d+(?:,\d{3})*)\s*(?:人|位|名|桌|guests?|people|pax|tables?)/g)];
    if(!counts.length)return null;
    const guests=Number(counts[0][1].replaceAll(',',''));
    const requested=requestedCities(text);
    const layouts=[/劇院|劇場|シアター|theat(er|re)/,/教室|課桌|スクール|classroom/,/酒會|立食|reception|cocktail/,/桌|tables?/];
    const selected=layouts.map(re=>re.test(text));
    const remainder=text.replace(counts[0][0],'');
    if(!guests||/[-~～至到]\s*$/.test(text.slice(0,counts[0].index))||
       /房價|價格|預算|費用|價錢|多少錢|元|rates?|price|cost|料金|泳池|餐廳|住宿|挑高|面積|捷運|大安|信義|中山|松山|南港|板橋|hotel stars/.test(remainder)||requested.length>1||selected.filter(Boolean).length>1||
       /\d|以下|小於|超過|少於|以上限|最多|至多|未満|under|less than|more than|無柱|坪|星級|wedding|婚宴|披露宴|區|桃園|屏東|基隆|苗栗|彰化|雲林|金門|馬祖/.test(remainder))return {unsupported:true};
    const layout=selected.indexOf(true)+1;
    const key=['banquet_capacity','theater_capacity','schoolroom_capacity','reception_capacity','chinese_banquet_round_tables'][layout];
    const hits=[];
    let unknown=0;
    for(const h of catalog){
      if(requested.length&&h.city!==requested[0])continue;
      const e=profiles.get(h.id)?.banquet_evidence;
      if(e?.source_type!=='official')continue;
      for(const v of e.venues||[]){
        if(v.venue_group!=='banquet')continue;
        const capacity=v[key];
        if(!Number.isFinite(capacity)){unknown++;continue}
        const disputed=key==='chinese_banquet_round_tables'&&capacity>e.overview_max_tables;
        if(disputed&&guests>e.overview_max_tables&&guests<=capacity){unknown++;continue}
        if(capacity>=guests)hits.push({h,venue:v.venue,capacity,overview:disputed?e.overview_max_tables:null,overviewUrl:e.overview_source_url,
          url:v.source_url||e.source_url,date:v.observed_at||e.observed_at});
      }
    }
    hits.sort((a,b)=>a.capacity-b.capacity);
    return {hits,unknown,layout,guests};
  }
  function roomFacts(profile,query,lang){
    const labels={
      zh:['全館客房數','已收錄房型與面積','待確認','官網','政府登記','平均','約','至少','至多','展開其餘房型','房型資料'],
      en:['Hotel room count','Listed room types and areas','Unknown','Official','Registry','Average','Approx.','At least','Up to','Show more rooms','Room data'],
      ja:['総客室数','掲載客室タイプと広さ','未確認','公式','公的登録','平均','約','以上','以下','ほかの客室タイプ','客室情報']
    }[lang];
    const snapshot=profile?.room_snapshot;
    const text=normalize(query);
    const all=snapshot?.rooms||[];
    // Prefer a specific room name over a shorter category contained within it.
    const scores=all.map(r=>Math.max(0,...[r.name_zh,r.name_en,r.name_ja,...(r.aliases_zh||[])]
      .map(normalize).filter(n=>n.length>=3 && text.includes(n)).map(n=>n.length)));
    const best=Math.max(0,...scores);
    const selected=best?all.filter((r,i)=>scores[i]===best):all;
    const rows=selected.map(r=>{
      const evidence=r.average_area_evidence||r.size_evidence||r.room_evidence||snapshot;
      const low=r.size_sqm_min??r.size_sqm,high=r.size_sqm_max;
      let size=labels[2];
      if(r.average_area_evidence?.average_sqm!=null)size=labels[5]+' '+r.average_area_evidence.average_sqm+' m²';
      else if(low!=null&&high!=null&&low!==high)size=low+'–'+high+' m²';
      else if(low!=null||high!=null){
        const bound=low==null?labels[8]:high==null&&r.size_sqm==null?labels[7]:'';
        const number=(low??high)+' m²';
        size=bound?(lang==='ja'?number+bound:bound+' '+number):number;
      }
      if(r.size_evidence?.approximate&&size!==labels[2])size=labels[6]+' '+size;
      if(lang==='zh'&&/幾坪|坪數/.test(query)&&size!==labels[2]){
        const ping=size.replace(/[0-9]+(?:[.][0-9]+)?/g,n=>(Number(n)*0.3025).toFixed(1)).replace(' m²',' 坪');
        size+='（換算約 '+ping.replace(/^約 /,'')+'）';
      }
      const source={official:labels[3],ota:'OTA',government_registry:labels[4]}[evidence.source_type]||labels[10];
      const localized=evidence.name_sources?.[lang];
      return {name:r['name_'+lang]||r.name_en,size,source,url:localized||evidence.source_url,
        date:(localized&&evidence.name_sources_observed_at)||evidence.observed_at};
    });
    return {labels,rows,inventory:profile?.room_inventory??labels[2]};
  }
  function profileFacts(p,topics,lang){
    const copy={
      zh:['入住','退房','官網','第三方資料','待確認','已收錄餐飲場所','行政酒廊','貴賓廳','住客休憩空間','大廳酒廊','酒吧','限定房型休憩空間','會員俱樂部','使用規定','未設置','貴賓廳或酒廊'],
      en:['Check-in','Check-out','Official','Third-party listing','Unknown','Listed dining venues','Executive lounge','VIP lounge','Guest lounge','Lobby lounge','Bar','Room-category lounge','Members club','Access policy','Not available','Lounge'],
      ja:['チェックイン','チェックアウト','公式','第三者情報','未確認','掲載飲食施設','エグゼクティブラウンジ','VIPラウンジ','宿泊者用ラウンジ','ロビーラウンジ','バー','対象客室専用ラウンジ','会員制クラブ','利用条件','なし','ラウンジ']
    }[lang];
    const facts=[];
    if(topics.banquet){
      const t={
        zh:['已收錄宴會場地','場地平面圖','場地照片','場地介紹','挑高','無柱','宴會人數','劇院式人數','教室式人數','酒會人數','中式圓桌數','婚宴介紹人數','官網面積不一致','規格表','場地介紹'],
        en:['Listed banquet venues','Floor plans','Venue photos','Venue details','Height','Pillar-free','Banquet guests','Theater guests','Classroom guests','Reception guests','Chinese round tables','Wedding description guests','Official areas differ','Chart','Description'],
        ja:['掲載宴会場','平面図','会場写真','会場案内','天井高','柱なし','着席宴会人数','シアター形式人数','スクール形式人数','立食人数','中華円卓数','披露宴紹介の人数','公式面積に相違あり','規格表','会場紹介']
      }[lang];
      const e=p?.banquet_evidence;
      const halls=e?.source_type==='official'?e.venues?.filter(v=>v.venue_group==='banquet'):[];
      const media=e?.media_type==='plans_page'?t[1]:e?.media_type==='photos_page'?t[2]:t[3];
      facts.push({title:t[0]+' · '+(halls?.length||copy[4]),label:media,url:e?.source_url,date:e?.observed_at});
      for(const v of halls||[]){
        const parts=[];
        if(v.area_conflict){
          const alt=v.description_area_sqm??(e.area_sqm_greater_than!=null?'> '+e.area_sqm_greater_than:null);
          parts.push(t[12],t[13]+' '+v.area_sqm+' m²');
          if(alt!=null)parts.push(t[14]+' '+alt+' m²');
        }else if(v.area_sqm!=null)parts.push(v.area_sqm+' m²');
        if(Number.isFinite(v.area_ping)){
          const unit=lang==='en'?' ping':' 坪';
          if(Number.isFinite(v.description_area_ping_greater_than)){
            parts.push(t[13]+' '+v.area_ping+unit,t[14]+' > '+v.description_area_ping_greater_than+unit);
          }else parts.push(v.area_ping+unit);
        }
        if(v.chinese_banquet_round_tables>e.overview_max_tables){
          facts.push({title:t[14]+' · '+t[10],note:String(e.overview_max_tables),url:e.overview_source_url,date:e.observed_at});
        }
        if(v.ceiling_m!=null)parts.push(t[4]+' '+v.ceiling_m+' m');
        if(v.pillar_free===true)parts.push(t[5]);
        const fields=['banquet_capacity','theater_capacity','schoolroom_capacity','reception_capacity','chinese_banquet_round_tables','wedding_description_capacity'];
        fields.forEach((key,i)=>{
          if(v[key]!=null||(i===0&&v.chinese_banquet_round_tables==null))parts.push(t[6+i]+' '+(v[key]??copy[4]));
        });
        facts.push({title:v.venue,note:parts.join(' · '),url:v.source_url||e.source_url,date:v.observed_at||e.observed_at});
      }
    }
    if(topics.stay){
      const times=p?.stay_times;
      const source=times?.source_type==='gds_directory'?copy[3]:copy[2];
      facts.push({title:copy[0]+' '+(times?.check_in||copy[4])+' · '+copy[1]+' '+(times?.check_out||copy[4]),
        note:times?.notes?.[lang],url:times?.source_url,label:source,date:times?.observed_at});
    }
    if(topics.lounge){
      const info=p?.lounge;
      const kinds={executive_club:6,executive_lounge:6,vip_lounge:7,guest_living_room:8,guest_lounge:8,lobby_lounge:9,bar_lounge:10,room_category_lounge:11,members_club:12};
      if(info?.available===true){
        const kind=kinds[info.kind]??15;
        const bar=info.kind==='bar_lounge'?p.restaurants?.find(r=>r.name===info.name):null;
        facts.push({title:[copy[kind],info.name,info.hours].filter(Boolean).join(' · '),
          note:bar?.['type_'+lang],url:info.source_url||bar?.source_url,date:info.observed_at||bar?.observed_at});
        if(kind!==6)facts.push({title:copy[6]+' · '+copy[4]});
        const access=info['access_'+lang]||info.access;
        if(access)facts.push({title:copy[13],note:access,url:info.access_source_url||info.source_url,date:info.access_observed_at||info.observed_at});
      }else{
        facts.push({title:copy[15]+' · '+(info?.available===false?copy[14]:copy[4]),url:info?.source_url,date:info?.observed_at});
      }
    }
    if(topics.dining){
      const venues=p?.restaurants||[];
      facts.push({title:copy[5]+' · '+(venues.length||copy[4])});
      for(const venue of venues){
        facts.push({title:venue.name,note:venue['type_'+lang],url:venue.source_url,date:venue.observed_at});
      }
    }
    return facts;
  }
  // Calendar arithmetic on Taipei civil days, independent of browser timezone.
  function historyPeriod(query,now){
    const text=query.normalize('NFKC');
    const tokens=[...text.matchAll(/上個?月|本月|這個?月|先月|今月|\b(?:this|last) month\b|(?<!\d)(\d{4})[-年](0?[1-9]|1[0-2])(?![\d/-])月?(?!\d)/gi)];
    if(!tokens.length||!(/房價|房費|均價|中位數|歷史|查價|料金|価格|rates?|prices?|median/i.test(text)))return null;
    const [token,y,m]=tokens[0];
    const rest=text.replace(token,'');
    if(tokens.length!==1||/\d|入住|最低|最高|套房|早餐|週末|平日|假日|漲|跌|同比|去年|check.in|cheapest|highest|suite|breakfast|宿泊日|最安|OTA/i.test(rest))return null;
    const today=new Date(now+8*3600000);
    const start=y?Date.UTC(+y,+m-1,1):Date.UTC(today.getUTCFullYear(),today.getUTCMonth()-Number(/上|先|last/i.test(token)),1);
    const period=new Date(start).toISOString().slice(0,7);
    const current=today.toISOString().slice(0,7);
    if(period>current)return null;
    const days=period===current?today.getUTCDate():new Date(Date.UTC(+period.slice(0,4),+period.slice(5),0)).getUTCDate();
    return {period,days};
  }
  function historyStats(data,id,{period,days}){
    if(data.metric_scope!=='verified_official_only')throw new Error('Unverified history');
    const item=data.periods[period]?.hotels.find(r=>r.hotel_id===id);
    if(!item?.observations)return null;
    const seen=new Set(data.daily.filter(r=>r.hotel_id===id&&r.queried_date.startsWith(period+'-')&&r.observations>0).map(r=>r.queried_date));
    const missing=Array.from({length:days},(_,i)=>period+'-'+String(i+1).padStart(2,'0')).filter(d=>!seen.has(d));
    return {item,missing};
  }
  function stayDate(query,now){
    const text=query.normalize('NFKC');
    const dates=dateTokens(text);
    if(!dates.length)return {date:null,unsupported:intent(text).specific||/後天|明後日|昨天|yesterday|下週|下周|next week/i.test(text)};
    const rest=text.replace(dates[0][0],' ');
    if(dates.length!==1||intent(rest).specific||/昨天|下週|下周|含早|早餐|取消|雙床|大床|豪華|行政|單人|多晚|兩晚|雙人|breakfast|twin|deluxe|king room|朝食|スイート|連泊/i.test(rest))return {unsupported:true};
    const [token,year,month,day]=dates[0];
    const clock=now+8*3600000;
    const iso=ms=>new Date(ms).toISOString().slice(0,10);
    if(!month){
      const offset=/後天|明後日/.test(token)?2:/明天|明日|tomorrow/i.test(token)?1:0;
      return {date:iso(clock+offset*86400000)};
    }
    const today=iso(clock);
    const md=month.padStart(2,'0')+'-'+day.padStart(2,'0');
    const y=year||new Date(clock).getUTCFullYear()+Number(md<today.slice(5));
    const date=y+'-'+md;
    const ms=Date.parse(date+'T00:00:00Z');
    if(!Number.isFinite(ms)||iso(ms)!==date||date<today)return {unsupported:true};
    return {date};
  }
  function quotes(rows,id,now,date=null){
    const today=new Date(now+8*3600000).toISOString().slice(0,10);
    return ['official','booking_com','expedia_group'].map(source=>{
      const valid=rows.filter(r=>r.hotel_id===id && r.source_platform===source && (!date||r.check_in===date) &&
        r.adults===2 && r.children===0 && r.rooms===1 && r.nights===1 &&
        Number.isFinite(+r.total_twd) && +r.total_twd>0 && Date.parse(r.queried_at)<=now);
      const recent=valid.filter(r=>r.check_in>=today && Date.parse(r.check_out)-Date.parse(r.check_in)===86400000)
        .sort((a,b)=>Date.parse(b.queried_at)-Date.parse(a.queried_at)||a.check_in.localeCompare(b.check_in)||+a.total_twd-+b.total_twd);
      const row=recent[0]??null;
      const last=row?Date.parse(row.queried_at):Math.max(...valid.map(r=>Date.parse(r.queried_at)));
      const age=(now-last)/3600000;
      return {source,last:Number.isFinite(last)?last:null,age,row:age<=72?row:null};
    });
  }
  return {match,pair,intent,historyPeriod,historyStats,lodgingFilter,lodgingResults,venueSearch,stayDate,quotes,roomFacts,profileFacts};
})();
const questionCopy={
 zh:['飯店問答','例如「台北洲際有哪些設施？」或「W Taipei 明天的房價是多少？」','查詢','找不到這家飯店。請換個名稱，或選擇下方的飯店。','你想查哪一家飯店？','飯店設施','尚無資料','未提供','近期房價（2 位成人，1 間房住 1 晚，新台幣）','飯店官網','近期沒有符合條件的報價','上次查價','已超過 72 小時','已超過 36 小時','入住日','含早餐','不含早餐','早餐資訊不詳','含稅','未含稅','稅費資訊不詳','查看飯店詳情與資料來源','暫時無法載入房價，請稍後再試。','回答依據本站收錄的資料。房價僅供參考，實際價格與空房請向訂房網站確認。','請輸入今天或之後的入住日期（年-月-日）。每次可查 2 位成人入住 1 間房、住 1 晚的房價，暫時無法指定房型或方案。','查詢中…','資料核對日期','輸入飯店名稱或問題'],
 en:['Hotel Q&A','Try “Does W Taipei have a pool?” or “What are the room rates at W Taipei tomorrow?”','Search','We couldn’t find that hotel. Try another name or choose a hotel below.','Which hotel do you mean?','Amenities','No information available','Not offered','Recent rates in TWD for 2 adults, 1 room and 1 night','Hotel website','No recent rates match your request','Last checked','More than 72 hours ago','More than 36 hours ago','Check-in','Breakfast included','Breakfast not included','Breakfast details unavailable','Tax included','Tax excluded','Tax details unavailable','View hotel details and sources','We couldn’t load the rates. Please try again later.','Answers are based on information saved on this site. Check the booking site for current rates and availability.','Enter one check-in date (YYYY-MM-DD), starting today. Rates are for 2 adults sharing 1 room for 1 night. You can’t filter by room type or rate plan yet.','Searching…','Details verified on','Enter a hotel name or question'],
 ja:['ホテルQ&A','例：「W台北にプールはありますか？」「W台北の明日の宿泊料金はいくらですか？」','検索','ホテルが見つかりません。別の名前で検索するか、下の候補からお選びください。','どのホテルをお探しですか？','館内設備','情報なし','設備なし','最近の宿泊料金（大人2名・1室1泊、台湾ドル）','公式サイト','条件に合う直近の料金情報がありません','最終確認日時','確認から72時間超','確認から36時間超','チェックイン日','朝食付き','朝食なし','朝食の有無は不明','税込','税別','税金の扱いは不明','ホテルの詳細と出典を見る','宿泊料金を読み込めませんでした。しばらくしてからお試しください。','当サイトに掲載している情報をもとに回答します。最新の料金と空室状況は予約サイトでご確認ください。','本日以降のチェックイン日を1日指定してください（年-月-日）。大人2名・1室1泊の料金を表示します。客室タイプやプランは指定できません。','検索中…','情報の確認日','ホテル名や質問を入力']
};
const questionStates=new WeakMap();
function setupQuestions(){
  bindHotelQuestions(document.querySelector('#hotelAsk'),{
    lang,catalog,profiles,namesZh,hotelName,hotelDisplayName,esc,T,locale,openHotelProfile,
    async rows(id){
      if(!latestDetailsIndex?.hotels)throw new Error('Missing quote index');
      await loadHotelRateDetails(id);
      return loadedDetailHotels.has(id)?rates:[];
    }
  });
}
function bindHotelQuestions(form,{lang,catalog,profiles,namesZh,hotelName,hotelDisplayName,esc,T,locale,openHotelProfile,rows,conversation}){
  const input=form.querySelector('input'),out=form.querySelector('output');
  const state=questionStates.get(form)||{version:0};
  questionStates.set(form,state);
  const t=questionCopy[lang];
  if(state.language!==lang){state.language=lang;state.version++;out.innerHTML=''}
  form.querySelector('label').textContent=conversation?t[27]:t[0];
  input.placeholder=t[27];
  form.querySelector('button').textContent=t[2];
  const compareCopy={
    zh:['也可以問「台北哪些飯店有泳池？」','兩家飯店的入住日、房型或方案可能不同，請先核對再比較價格。','請再選一家飯店','請指定兩家飯店，例如「文華東方和 W Taipei 最近的房價各是多少？」。'],
    en:['You can also ask “Which hotels in Taipei have a pool?”','Check the dates, room types and rate plans before comparing these prices.','Select another hotel','Name two hotels, e.g. “What are the latest rates at Mandarin Oriental Taipei and W Taipei?”.'],
    ja:['「台北で500名が入れる宴会場はありますか？」','料金を比較する際は、宿泊日・客室タイプ・プランが同じかどうかをご確認ください。','別のホテルを選択','ホテルを2軒指定してください。例「W台北とインターコンチネンタル台北の宿泊料金はいくらですか？」']
  }[lang];
  form.querySelector('small').textContent=t[1]+' '+compareCopy[0]+' '+t[23];

  const suggestions=form.querySelector('[data-suggestions]');
  function suggest(){
    suggestions.replaceChildren();
    const part=input.value.trim();
    if(part.length<2||/^(台北|臺北|台中|臺中|高雄|新竹|飯店|酒店|hotel|taipei)$/i.test(part))return;
    const key=part.replaceAll('臺','台').toLowerCase();
    const hits=catalog.filter(h=>[namesZh[h.id],h.name,h.name_ja,h.short_name]
      .some(n=>n?.replaceAll('臺','台').toLowerCase().includes(key)));
    if(hits.length>6||hits.length===1&&hotelName(hits[0])===part)return;
    for(const h of hits){
      const button=document.createElement('button');
      button.type='button';
      button.textContent=hotelDisplayName(h);
      button.onclick=()=>{
        input.value=hotelName(h)+' ';
        input.dispatchEvent(new Event('input'));
        suggestions.replaceChildren();
        input.focus();
      };
      suggestions.append(button);
    }
  }
  const record=hotels=>conversation?.save(input.value,hotels.map(h=>h.id),out.innerText);
  const choices=hotels=>hotels.map(h=>`<button type="button" data-answer-id="${esc(h.id)}">${esc(hotelDisplayName(h))}</button>`).join(' ');
  const localTime=ms=>new Date(ms+28800000).toISOString().slice(0,16).replace('T',' ')+' (UTC+8)';
  const sourceLink=(url,label)=>url?.startsWith('https://')?`<a href="${esc(url)}" target="_blank" rel="noopener noreferrer">${esc(label)} ↗</a>`:esc(label);
  async function card(h,query,now,version){
    const p=profiles.get(h.id);
    const topics=HotelQuestions.intent(query);
    const {price,facilities}=topics;
    const nameOnly=[h.name,h.short_name,h.name_zh,namesZh[h.id]].includes(query.trim());
    const lines=['<strong>'+esc(hotelDisplayName(h))+'</strong>'];
    if(facilities){
      const groups=[[],[],[]];
      for(const [key,label] of [['pool',T[lang].pool],['fitness',T[lang].fitness],['spa',lang==='ja'?'スパ':'Spa'],['sauna',['三溫暖','Sauna','サウナ'][['zh','en','ja'].indexOf(lang)]],['steam_room',['蒸氣室','Steam room','スチームルーム'][['zh','en','ja'].indexOf(lang)]]]){
        const value=p?.facilities?.[key];
        groups[value===true?0:value===false?1:2].push(sourceLink(p?.facilities_evidence?.[key]?.source_url,label));
      }
      groups.forEach((items,i)=>{if(items.length)lines.push([t[5],t[7],t[6]][i]+' · '+items.join(' / '))});
      const halls=p?.banquet_evidence?.venues?.filter(v=>v.venue_group==='banquet');
      if(!topics.banquet&&halls?.length)lines.push(sourceLink(p.banquet_evidence.source_url,({zh:'收錄 '+halls.length+' 個宴會場地',en:halls.length+' banquet venue'+(halls.length===1?'':'s')+' listed',ja:'掲載中の宴会場は'+halls.length+'件です'})[lang]));
      if(p?.verified_at)lines.push(t[26]+' '+esc(p.verified_at));
    }
    if(topics.inventory||topics.rooms){
      const {labels,rows,inventory}=HotelQuestions.roomFacts(p,query,lang);
      lines.push(labels[0]+' · '+esc(inventory));
      if(topics.rooms){
        lines.push('<b>'+labels[1]+'</b>'+(rows.length?'':' · '+labels[2]));
        const entries=rows.map(r=>`<div>${esc(r.name)} · <b>${esc(r.size)}</b> · ${sourceLink(r.url,r.source)} ${esc(r.date||'')}</div>`);
        lines.push(...entries.slice(0,4));
        if(entries.length>4)lines.push(`<details><summary>${labels[9]} (${entries.length-4})</summary>${entries.slice(4).join('')}</details>`);
      }
      if(!facilities&&p?.verified_at)lines.push(t[26]+' '+esc(p.verified_at));
    }
    const facts=HotelQuestions.profileFacts(p,topics,lang);
    for(const fact of facts){
      const heading=fact.url&&fact.label?esc(fact.title)+' · '+sourceLink(fact.url,fact.label):sourceLink(fact.url,fact.title);
      lines.push(heading+(fact.date?' · '+esc(fact.date):'')+(fact.note?'<br>'+esc(fact.note):''));
    }
    if(facts.some(f=>!f.date)&&!facilities&&p?.verified_at)lines.push(t[26]+' '+esc(p.verified_at));
    if(price||nameOnly){
      const {date,unsupported}=HotelQuestions.stayDate(query,now);
      if(unsupported)lines.push(t[24]);
      else{
        try{
          const snapshot=await rows(h.id);
          if(version!==state.version)return;
          if(date)lines.push(t[14]+' · '+date);
          lines.push(t[8]);
          for(const {source,row,last,age} of HotelQuestions.quotes(snapshot,h.id,now,date)){
            if(source!=='official'&&last===null)continue;
            const label={official:t[9],booking_com:'OTA · Booking.com',expedia_group:'OTA · Expedia Group'}[source];
            const stamp=last===null?'':t[11]+' '+localTime(last)+(age>72?' · '+t[12]:age>36?' · '+t[13]:'');
            if(!row){lines.push([label,t[10],stamp].filter(Boolean).join(' · '));continue}
            const breakfast=row.breakfast_included===true?t[15]:row.breakfast_included===false?t[16]:t[17];
            const tax=row.tax_inclusion==='included'?t[18]:row.tax_inclusion==='excluded'?t[19]:t[20];
            lines.push([sourceLink(row.source_url,label),'<b>NT$'+Number(row.total_twd).toLocaleString(locale[lang],{maximumFractionDigits:2})+'</b>',t[14]+' '+esc(row.check_in),esc(row.room_type_name),esc(row.rate_plan_name),breakfast,tax,stamp].join(' · '));
          }
        }catch{lines.push(t[22])}
      }
    }
    if(version!==state.version)return;
    return '<div class="question-card">'+lines.map(line=>'<div>'+line+'</div>').join('')+`<button type="button" data-open-id="${esc(h.id)}">${t[21]} ↓</button></div>`;
  }
  async function answer(hotels){
    const version=++state.version,query=input.value,now=Date.now();
    out.textContent=t[25];
    const period=HotelQuestions.historyPeriod(query,now);
    if(period){
      const l={
        zh:['查詢官網房價的月份（台北時間）','每晚房價中位數','平均每晚房價','報價筆數','有報價天數','未收錄報價的日期','這個月沒有收錄官網報價','依查價日統計，含不同入住日、房型與方案。'],
        en:['Hotel website rates by month checked (Taipei time)','Median nightly rate','Average nightly rate','Quotes','Days covered','Dates without quotes','No official quotes recorded this month','Grouped by query date across stay dates, room types and plans.'],
        ja:['公式サイトの料金を確認した月（台北時間）','1泊あたりの料金の中央値','1泊あたりの平均料金','料金件数','取得日数','未取得日','この月の公式料金データはありません','取得日基準。宿泊日、客室、プランは異なります。']
      }[lang];
      try{
        const data=await window.HotelDataLoader.loadJson('./data/history_summary.json');
        if(version!==state.version)return;
        const money=n=>'NT$'+n.toLocaleString(locale[lang],{maximumFractionDigits:2});
        const results=hotels.map(h=>{
          const stats=HotelQuestions.historyStats(data,h.id,period);
          const lines=['<strong>'+esc(hotelDisplayName(h))+'</strong>',l[0]+' · '+period.period];
          if(!stats)lines.push(l[6]);
          else{
            const {item,missing}=stats;
            lines.push(l[1]+' '+money(item.median_twd),l[2]+' '+money(item.average_twd),
              l[3]+' '+item.observations+' · '+l[4]+' '+(period.days-missing.length)+'/'+period.days);
            if(missing.length)lines.push(`<details><summary>${l[5]} (${missing.length})</summary>${missing.join(', ')}</details>`);
          }
          return '<div class="question-card">'+lines.join('<br>')+'</div>';
        });
        out.innerHTML='<p>'+l[7]+'</p><div class="question-results">'+results.join('')+'</div>';
        record(hotels);
      }catch{if(version===state.version)out.textContent=t[22]}
      return;
    }
    const cards=await Promise.all(hotels.map(h=>card(h,query,now,version)));
    if(version!==state.version)return;
    const warning=hotels.length>1&&HotelQuestions.intent(query).price?'<p>'+compareCopy[1]+'</p>':'';
    out.innerHTML=warning+'<div class="question-results">'+cards.join('')+'</div>';
    record(hotels);
  }
  let pending;
  function resolve(groups){
    const index=groups.findIndex(group=>group.length>1);
    if(index!==-1){
      pending={groups,index};
      out.innerHTML=t[4]+' '+choices(groups[index]);
      return;
    }
    pending=null;
    const hotels=groups.map(group=>group[0]);
    if(hotels.length===2&&hotels[0].id===hotels[1].id){out.textContent=compareCopy[2];return}
    return answer(hotels);
  }
  form.querySelector('button').disabled=!catalog.length;
  input.oninput=event=>{
    state.version++;
    pending=null;
    out.replaceChildren();
    if(!event.isComposing)suggest();
  };
  input.oncompositionend=suggest;
  async function showLodging(filter){
    const words={
      zh:['泳池','健身房','水療','三溫暖','行政酒廊','符合條件','設施待確認','近期沒有官網報價','僅顯示最近 36 小時查到的官網房價，請核對入住日與方案。','設有酒廊不代表房價含使用權。','請試「台北明天有哪些飯店有泳池，房價低於一萬元？」'],
      en:['Pool','Gym','Spa','Sauna','Executive lounge','Matches','Unverified amenities','No recent rates from the hotel','These rates were checked on hotel websites in the past 36 hours. Dates and plans may differ.','Lounge access may cost extra.','Try “Which Taipei hotels have a pool and cost under TWD 10000?”.'],
      ja:['プール','ジム','スパ','サウナ','エグゼクティブラウンジ','該当','設備未確認','直近の公式料金なし','36時間以内の公式料金例。日付やプランは異なる場合があります。','ラウンジ利用が含まれるとは限りません。','例：「台北でプールがあり、1泊10000台湾ドル以下のホテルはありますか？」']
    }[lang];
    if(filter.unsupported){out.textContent=words[10];return}
    const version=state.version;
    out.textContent=t[25];
    try{
      const {hits,unknown,missing}=await HotelQuestions.lodgingResults(filter,catalog,profiles,rows,Date.now());
      if(version!==state.version)return;
      const hotelCount=(label,n)=>({
        zh:label+' '+n+' 家',en:label+': '+n,ja:label+' '+n+'軒'
      })[lang];
      const summary=[hotelCount(words[5],hits.length),hotelCount(words[6],unknown)];
      if(filter.date)summary.unshift(t[14]+' '+filter.date);
      if(filter.limit||filter.date)summary.push(hotelCount(words[7],missing),words[8],t[8]);
      if(filter.fields.includes('club'))summary.push(words[9]);
      out.innerHTML='<div>'+summary.join(' · ')+'</div>'+hits.map(({h,p,row})=>{
        const labels=filter.fields.map(k=>sourceLink(k==='club'?p.lounge.source_url:p.facilities_evidence?.[k]?.source_url,
          words[['pool','fitness','spa','sauna','club'].indexOf(k)]));
        const lines=[esc(hotelDisplayName(h)),labels.join(' / ')].filter(Boolean);
        if(row)lines.push([sourceLink(row.source_url,t[9]),'NT$'+Number(row.total_twd).toLocaleString(locale[lang]),t[14]+' '+esc(row.check_in),
          esc(row.room_type_name),esc(row.rate_plan_name),row.breakfast_included===true?t[15]:row.breakfast_included===false?t[16]:t[17],
          row.tax_inclusion==='included'?t[18]:row.tax_inclusion==='excluded'?t[19]:t[20],t[11]+' '+localTime(Date.parse(row.queried_at))].join(' · '));
        return '<div class="question-card">'+lines.join('<br>')+`<button type="button" data-open-id="${esc(h.id)}">${t[21]}</button></div>`;
      }).join('');
      record([]);
    }catch{if(version===state.version)out.textContent=t[22]}
  }
  form.onsubmit=event=>{
    event.preventDefault();
    state.version++;
    pending=null;
    suggestions.replaceChildren();
    const pair=HotelQuestions.pair(input.value,catalog,namesZh);
    if(pair)return resolve(pair);
    const matches=HotelQuestions.match(input.value,catalog,namesZh);
    if(!matches.length){
      const previous=conversation?.previous()||[];
      if(previous.length&&/^(?:那|它|這家|這間|該飯店|他們|does it\b|what about\b|how about\b|そのホテル|そこ|では)/i.test(input.value.trim())){
        const group=catalog.filter(h=>previous.includes(h.id));
        if(group.length)return resolve([group]);
      }
      const filter=HotelQuestions.lodgingFilter(input.value);
      if(filter)return showLodging(filter);
      const result=HotelQuestions.venueSearch(input.value,catalog,profiles);
      if(result){
        const l={
          zh:['宴會人數','劇院式人數','教室式人數','酒會人數','中式圓桌數','請指定一個城市或全台、一種配置及最低人數或桌數，例如「台北有哪些宴會廳可容納 500 人？」。'],
          en:['Banquet guests','Theater guests','Classroom guests','Reception guests','Chinese round tables','Use one layout and a minimum guest or table count, e.g. “Which banquet halls in Taipei can accommodate 500 guests?”.'],
          ja:['着席宴会人数','シアター形式人数','スクール形式人数','立食人数','中華円卓数','形式と最低人数を1つずつ指定してください。「台北で500名が入れる宴会場はありますか？」']
        }[lang];
        if(result.unsupported){out.textContent=l[5];return}
        const {hits,layout,unknown}=result;
        const summary=[{
          zh:`找到 ${hits.length} 個符合條件的場地。另有 ${unknown} 個場地的容量尚未確認，未列入結果。`,
          en:`${hits.length} ${hits.length===1?'venue matches':'venues match'} your request. We excluded ${unknown} ${unknown===1?'venue':'venues'} with unconfirmed capacity.`,
          ja:`条件に合う会場は${hits.length}件です。収容人数や卓数を確認できない${unknown}件は除いています。`
        }[lang]];
        out.innerHTML='<div>'+summary.join(' · ')+'</div>'+hits.map(({h,venue,capacity,url,date,overview,overviewUrl})=>
          `<div class="question-card"><strong>${esc(hotelDisplayName(h))}</strong><div>${sourceLink(url,venue)} · ${l[layout]} ${capacity}${overview?' / '+sourceLink(overviewUrl,{zh:'總覽上限',en:'Overview maximum',ja:'概要の上限'}[lang])+' '+overview:''} · ${esc(date||'')}</div><button type="button" data-open-id="${esc(h.id)}">${t[21]}</button></div>`
        ).join('');
        record([]);
        return;
      }
      out.innerHTML=t[3]+' '+choices(catalog.filter(h=>['w_taipei','intercontinental_taipei','mo_taipei'].includes(h.id)));
      return;
    }
    if(/比較|對比|\b(?:compare|versus|vs)\b/i.test(input.value)){
      out.textContent=compareCopy[3];
      return;
    }
    if(matches.length===1)return answer(matches);
    out.innerHTML=t[4]+' '+choices(matches);
  };
  out.onclick=event=>{
    const {answerId,openId}=event.target.dataset;
    if(answerId){
      const selected=catalog.find(h=>h.id===answerId);
      if(!selected)return;
      if(pending){
        pending.groups[pending.index]=[selected];
        return resolve(pending.groups);
      }
      return answer([selected]);
    }
    if(openId)openHotelProfile(openId);
  };
}
