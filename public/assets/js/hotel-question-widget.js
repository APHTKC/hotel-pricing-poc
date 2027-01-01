(() => {
  const host=document.createElement('div');
  host.id='hotel-question-widget';
  const root=host.attachShadow({mode:'open'});
  const words={
    zh:['收合問答','無法載入飯店資料，請收合後再開啟。','泳池','健身房','台北洲際有哪些設施？','文華東方和 W Taipei 最近的房價各是多少？','台北有哪些宴會廳可容納 500 人？'],
    en:['Minimize chat','We couldn’t load the hotel information. Close and reopen the chat to try again.','Pool','Gym','What amenities does InterContinental Taipei offer?','What are the latest room rates at Mandarin Oriental Taipei and W Taipei?','Which banquet halls in Taipei can accommodate 500 guests?'],
    ja:['チャットを閉じる','ホテル情報を読み込めませんでした。チャットを開き直してください。','プール','ジム','インターコンチネンタル台北にはどんな設備がありますか？','インターコンチネンタル台北とW台北の宿泊料金はいくらですか？','台北で500名が入れる宴会場はありますか？']
  };
  root.innerHTML=`
    <style>
      :host{all:initial;position:fixed;z-index:1100;--dock:16px;bottom:calc(var(--dock) + env(safe-area-inset-bottom));transform:translateY(var(--lift,0px));right:calc(16px + env(safe-area-inset-right));font:15px/1.5 system-ui,sans-serif;color:#182c37}
      :host([map]){--dock:54px}
      *{box-sizing:border-box}
      [hidden]{display:none!important}
      button,input{font:inherit;border-radius:9px}
      button{cursor:pointer;border:none;background:#005689;color:white;padding:9px 14px}
      button:focus-visible,input:focus-visible,a:focus-visible{outline:3px solid #d8861e;outline-offset:2px}
      #launch{display:flex;align-items:center;gap:8px;border-radius:26px;min-height:48px;box-shadow:0 3px 15px #142f4340;font-weight:650}
      section{width:min(425px,calc(100vw - 32px - env(safe-area-inset-left) - env(safe-area-inset-right)));height:min(600px,calc(var(--available,100dvh) - var(--dock) - 16px - env(safe-area-inset-bottom) - env(safe-area-inset-top)));display:flex;flex-direction:column;overflow:hidden;border-radius:16px;background:white;box-shadow:0 10px 45px #12273138;border:1px solid #d2dee3}
      header,form>div{display:flex;align-items:center;gap:8px}
      header{flex:none;background:#00466d;color:white;justify-content:space-between;padding:6px 10px 6px 18px}
      header button{background:transparent;font-size:22px;line-height:1;min-height:44px}
      [role=status]:not(:empty){padding:15px}
      form{display:flex;flex-direction:column;flex:1;min-height:0}
      main{flex:1;min-height:0;padding:15px;overflow:auto;overscroll-behavior:contain;overflow-anchor:none;scrollbar-gutter:stable}
      .composer{order:1;flex:none;padding:12px;border-top:1px solid #d2dee3}
      input{border:1px solid #9eafb8;flex:1;min-width:0;padding:10px;font-size:16px}
      label{position:absolute;clip-path:inset(50%);width:1px;height:1px;overflow:hidden}
      small{display:block;margin:10px 0;color:#546673}
      output{overflow-wrap:anywhere}
      output button,nav button{background:#e8f3fa;color:#00466d;margin:4px 0;text-align:left}
      nav button,aside button,#clear{font-size:14px}
      aside button,#clear{margin:4px 5px 0 0;background:#edf4f7;color:#00466d}
      #history{margin-top:12px;border-top:1px solid #d2dee3;padding-top:10px}
      summary{cursor:pointer;color:#005689}
      #history p{white-space:pre-line;overflow-wrap:anywhere;font-size:14px;margin:6px 0 15px}
      #history b{display:block;margin-top:10px;padding:8px 12px;background:#edf4f7;border-radius:10px;overflow-wrap:anywhere}
      .question-card{border-top:1px solid #d2dee3;padding:12px 0}
      .question-card div{margin:6px 0}
      a,strong{color:#005689}
      @media(max-width:600px){#launch span{display:none}#launch{width:48px;padding:12px}}
      @media print{:host{display:none!important}}
    </style>
    <button id="launch" aria-controls="chat" aria-expanded="false"><svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" aria-hidden="true"><path d="M5 3h14a3 3 0 0 1 3 3v10a3 3 0 0 1-3 3h-8l-6 3v-3a3 3 0 0 1-3-3V6a3 3 0 0 1 3-3Z"/><path d="M7 9h10M7 13h6"/></svg><span></span></button>
    <section id="chat" role="dialog" aria-labelledby="title" hidden>
      <header><strong id="title" style="color:white"></strong><button id="close">−</button></header>
      <div role="status"></div>
      <form hidden>
        <label for="prompt"></label>
        <div class="composer"><input id="prompt" required maxlength="160" autocomplete="off"><button type="submit"></button></div>
        <main>
          <aside data-suggestions></aside><small></small><output aria-live="polite"></output>
          <nav hidden></nav>
          <details id="history" hidden><summary></summary><button id="clear" type="button"></button><div></div></details>
        </main>
      </form>
    </section>`;
  if(location.pathname.endsWith('/map.html'))host.setAttribute('map','');
  document.body.append(host);
  const $=selector=>root.querySelector(selector);
  const launch=$('#launch'),chat=$('#chat'),form=$('form'),input=$('input'),status=$('[role=status]');
  const draftKey='hotel-question-draft';
  const historyKey='hotel-question-history-v1';
  const labels={
    zh:['本分頁的對話紀錄','清除紀錄','這家飯店有行政酒廊嗎？'],
    en:['Chat history in this tab','Clear history','Does it have a pool?'],
    ja:['このタブの質問履歴','履歴を消去','そのホテルにプールはありますか？']
  };
  let turns=[];
  try{
    const saved=JSON.parse(sessionStorage.getItem(historyKey));
    if(Array.isArray(saved))turns=saved.filter(t=>t&&Array.isArray(t.ids)&&typeof t.query==='string'&&typeof t.answer==='string').slice(-10);
  }catch{}
  function renderHistory(){
    const copy=labels[language()];
    $('#history').hidden=!turns.length;
    $('#history summary').textContent=copy[0]+' ('+turns.length+')';
    $('#clear').textContent=copy[1];
    const log=$('#history div');
    log.replaceChildren();
    for(const turn of [...turns].reverse()){
      const question=document.createElement('b'),answer=document.createElement('p');
      question.textContent=turn.query;
      answer.textContent=turn.answer;
      log.append(question,answer);
    }
    input.placeholder=turns.at(-1)?.ids.length===1?copy[2]:questionCopy[language()][27];
  }
  const conversation={
    previous:()=>turns.at(-1)?.ids,
    save(query,ids,answer){
      turns=[...turns,{query,ids,answer}].slice(-10);
      try{sessionStorage.setItem(historyKey,JSON.stringify(turns))}catch{}
      renderHistory();
      $('#history').open=false;
      if(root.activeElement===input)input.select();
    }
  };
  $('#clear').onclick=()=>{
    turns=[];
    try{sessionStorage.removeItem(historyKey)}catch{}
    input.value='';
    input.dispatchEvent(new Event('input'));
    renderHistory();
    input.focus();
  };
  const language=()=>document.documentElement.lang.split('-')[0] in words?document.documentElement.lang.split('-')[0]:'zh';
  let data,loading,current;
  const esc=value=>String(value??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  function fitScreen(){
    const viewport=window.visualViewport;
    if(!viewport||chat.hidden){
      host.style.removeProperty('--lift');
      host.style.removeProperty('--available');
      return;
    }
    const gap=Math.max(0,window.innerHeight-viewport.height-viewport.offsetTop);
    host.style.setProperty('--lift',-gap+'px');
    host.style.setProperty('--available',viewport.height+'px');
  }
  window.visualViewport?.addEventListener('resize',fitScreen);
  window.visualViewport?.addEventListener('scroll',fitScreen);
  function minimize(){
    chat.hidden=true;
    fitScreen();
    launch.hidden=false;
    launch.setAttribute('aria-expanded','false');
    launch.focus({preventScroll:true});
  }
  async function getData(){
    const load=path=>window.HotelDataLoader.loadJson('./data/'+path);
    const [active,upcoming,names,profiles]=await Promise.all([
      load('hotels.json'),load('upcoming_hotels.json'),load('hotel_names_zh.json'),load('hotel_profiles.json')
    ]);
    let index;
    const details=new Map();
    async function rows(id){
      if(!index)index=await load('latest_details/index.json');
      const entry=index.hotels.find(h=>h.hotel_id===id);
      if(!entry)return [];
      if(!details.has(id))details.set(id,load(entry.path).then(json=>json.rates).catch(error=>{details.delete(id);throw error}));
      return details.get(id);
    }
    return {catalog:active.hotels.concat(upcoming.hotels),namesZh:names.names,profiles:new Map(profiles.profiles.map(p=>[p.hotel_id,p])),rows};
  }
  function localize(){
    const lang=language(),t=words[lang];
    const title=questionCopy[lang][0];
    $('#launch span').textContent=title;
    launch.setAttribute('aria-label',title);
    $('#close').setAttribute('aria-label',t[0]);
    $('#title').textContent=title;
    if(!data||current===lang)return;
    current=lang;
    const hotelName=h=>lang==='zh'?(data.namesZh[h.id]||h.name_zh||h.name):h.name;
    bindHotelQuestions(form,{...data,conversation,lang,hotelName,hotelDisplayName:hotelName,esc,
      T:{[lang]:{pool:t[2],fitness:t[3]}},locale:{zh:'zh-TW',ja:'ja-JP',en:'en-US'},
      openHotelProfile:id=>{
        minimize();
        if(location.pathname.endsWith('/hotels.html'))openHotelProfile(id);
        else location.href='./hotels.html#'+encodeURIComponent(id);
      }});
    $('small').textContent=questionCopy[lang][23];
    $('nav').replaceChildren();
    for(const sample of t.slice(4)){
      const button=document.createElement('button');
      button.type='button';
      button.textContent=sample;
      button.onclick=()=>{input.value=sample;form.requestSubmit()};
      $('nav').append(button);
    }
    renderHistory();
    $('nav').hidden=!!input.value.trim();
    form.hidden=false;
  }
  launch.onclick=async()=>{
    launch.hidden=true;
    launch.setAttribute('aria-expanded','true');
    chat.hidden=false;
    fitScreen();
    $('#close').focus({preventScroll:true});
    if(!data){
      status.textContent=questionCopy[language()][25];
      try{
        data=await (loading??=getData());
        status.textContent='';
      }catch{
        loading=null;
        status.textContent=words[language()][1];
        return;
      }
    }
    localize();
    try{
      const draft=sessionStorage.getItem(draftKey);
      if(draft!==null&&input.value!==draft){
        input.value=draft;
        input.dispatchEvent(new Event('input'));
      }
    }catch{}
    if(!chat.hidden)input.focus({preventScroll:true});
  };
  $('#close').onclick=minimize;
  document.addEventListener('keydown',event=>{
    if(event.key==='Escape'&&!chat.hidden){event.preventDefault();minimize()}
  });
  const saveDraft=()=>{try{sessionStorage.setItem(draftKey,input.value)}catch{}};
  document.querySelector('#hotelAsk')?.addEventListener('submit',event=>{
    try{sessionStorage.setItem(draftKey,event.currentTarget.querySelector('input').value)}catch{}
  });
  input.addEventListener('input',()=>{
    $('nav').hidden=!!input.value.trim();
    $('main').scrollTop=0;
    saveDraft();
  });
  form.addEventListener('submit',()=>{
    $('nav').hidden=true;
    $('#history').open=false;
    $('main').scrollTop=0;
    saveDraft();
  });
  input.addEventListener('focus',()=>{if(input.value===turns.at(-1)?.query)input.select()});
  new MutationObserver(localize).observe(document.documentElement,{attributes:true,attributeFilter:['lang']});
  localize();
})();
