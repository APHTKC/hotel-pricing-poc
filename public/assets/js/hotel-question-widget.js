(() => {
  const host=document.createElement('div');
  host.id='hotel-question-widget';
  const root=host.attachShadow({mode:'open'});
  const words={
    zh:['問飯店','收合問答','載入失敗，請重新開啟','泳池','健身房','台北洲際有什麼設施？','文華東方跟 W Taipei 最近房價'],
    en:['Ask hotels','Minimize','Could not load data. Reopen to retry.','Pool','Gym','InterContinental Taipei facilities','Mandarin Oriental Taipei vs W Taipei rates'],
    ja:['ホテルに質問','閉じる','読み込めませんでした。もう一度開いてください。','プール','ジム','台北洲際の設備','台北洲際とW Taipeiの料金']
  };
  root.innerHTML=`
    <style>
      :host{all:initial;position:fixed;z-index:1100;bottom:calc(16px + env(safe-area-inset-bottom));transform:translateY(var(--lift,0px));right:calc(16px + env(safe-area-inset-right));font:15px/1.5 system-ui,sans-serif;color:#182c37}
      :host([map]){bottom:calc(54px + env(safe-area-inset-bottom))}
      *{box-sizing:border-box}
      [hidden]{display:none!important}
      button,input{font:inherit;border-radius:9px}
      button{cursor:pointer;border:none;background:#005689;color:white;padding:9px 14px}
      button:focus-visible,input:focus-visible,a:focus-visible{outline:3px solid #d8861e;outline-offset:2px}
      #launch{display:flex;align-items:center;gap:8px;border-radius:26px;min-height:48px;box-shadow:0 3px 15px #142f4340;font-weight:650}
      section{width:min(425px,calc(100vw - 32px));max-height:min(660px,calc(var(--available,100dvh) - 100px));display:flex;flex-direction:column;overflow:hidden;border-radius:16px;background:white;box-shadow:0 10px 45px #12273138;border:1px solid #d2dee3}
      header,form>div{display:flex;align-items:center;gap:8px}
      header{background:#00466d;color:white;justify-content:space-between;padding:6px 10px 6px 18px}
      header button{background:transparent;font-size:22px;line-height:1;min-height:44px}
      main{padding:15px;overflow:auto;overscroll-behavior:contain}
      input{border:1px solid #9eafb8;flex:1;min-width:0;padding:10px;font-size:16px}
      label{position:absolute;clip-path:inset(50%);width:1px;height:1px;overflow:hidden}
      small{display:block;margin:10px 0;color:#546673}
      output{overflow-wrap:anywhere}
      output button,nav button{background:#e8f3fa;color:#00466d;margin:4px 0;text-align:left}
      nav button{font-size:14px}
      .question-card{border-top:1px solid #d2dee3;padding:12px 0}
      .question-card div{margin:6px 0}
      a,strong{color:#005689}
      @media(max-width:600px){#launch span{display:none}#launch{width:48px;padding:12px}}
      @media print{:host{display:none!important}}
    </style>
    <button id="launch" aria-controls="chat" aria-expanded="false"><svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" aria-hidden="true"><path d="M5 3h14a3 3 0 0 1 3 3v10a3 3 0 0 1-3 3h-8l-6 3v-3a3 3 0 0 1-3-3V6a3 3 0 0 1 3-3Z"/><path d="M7 9h10M7 13h6"/></svg><span></span></button>
    <section id="chat" role="dialog" aria-labelledby="title" hidden>
      <header><strong id="title" style="color:white"></strong><button id="close">−</button></header>
      <main>
        <div role="status"></div>
        <form hidden><label for="prompt"></label><div><input id="prompt" list="choices" required maxlength="160" autocomplete="off"><button type="submit"></button></div>
          <datalist id="choices"></datalist><small></small><output aria-live="polite"></output>
        </form>
        <nav hidden></nav>
      </main>
    </section>`;
  if(location.pathname.endsWith('/map.html'))host.setAttribute('map','');
  document.body.append(host);
  const $=selector=>root.querySelector(selector);
  const launch=$('#launch'),chat=$('#chat'),form=$('form'),input=$('input'),status=$('[role=status]');
  const draftKey='hotel-question-draft';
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
    $('#launch span').textContent=t[0];
    launch.setAttribute('aria-label',t[0]);
    $('#close').setAttribute('aria-label',t[1]);
    $('#title').textContent=questionCopy[lang][0];
    if(!data||current===lang)return;
    current=lang;
    const hotelName=h=>lang==='zh'?(data.namesZh[h.id]||h.name_zh||h.name):h.name;
    bindHotelQuestions(form,{...data,lang,hotelName,hotelDisplayName:hotelName,esc,
      T:{[lang]:{pool:t[3],fitness:t[4]}},locale:{zh:'zh-TW',ja:'ja-JP',en:'en-US'},
      openHotelProfile:id=>{
        minimize();
        if(location.pathname.endsWith('/hotels.html'))openHotelProfile(id);
        else location.href='./hotels.html#'+encodeURIComponent(id);
      }});
    $('small').textContent=questionCopy[lang][23];
    $('nav').replaceChildren();
    for(const sample of t.slice(5)){
      const button=document.createElement('button');
      button.textContent=sample;
      button.onclick=()=>{input.value=sample;form.requestSubmit()};
      $('nav').append(button);
    }
    $('nav').hidden=false;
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
        status.textContent=words[language()][2];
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
  input.addEventListener('input',saveDraft);
  form.addEventListener('submit',saveDraft);
  new MutationObserver(localize).observe(document.documentElement,{attributes:true,attributeFilter:['lang']});
  localize();
})();
