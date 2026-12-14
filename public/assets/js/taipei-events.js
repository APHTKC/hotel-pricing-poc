import { convertCurrency, median } from './metrics.js';
import { renderLineChart } from './charts.js';

const labels = {
  zh: {
    title: '台北活動房價分析', search: '搜尋活動或場館', type: '類型', venue: '場館／地區',
    event: '活動', district: '飯店行政區', all: '全部', source: '活動日期來源',
    choose: '選擇活動或假期', more: '更多篩選條件', reset: '清除搜尋條件', eventDate: '活動日期',
    searchExample: '例如：春節、COMPUTEX、大巨蛋', selectEvent: '選擇要分析的活動',
    keepSelection: '下方仍顯示原選活動。', matches: '符合條件的活動', noMatches: '找不到活動，可清除搜尋條件再試一次。',
    method: '比較方式與資料來源', summaryBasis: '「飯店價差中位數」是各飯店價差百分比的中位數。未配對成功的飯店不計入。',
    hotelChange: '飯店價差中位數', matchedHotels: '可比較飯店', matchedDates: '有配對的活動日',
    futureEmpty: '此活動尚無同條件的預查報價可比較。', districtEmpty: '此行政區沒有可比較的房價，可改選全部行政區。',
    noSamples: '無可比樣本', rateDetails: '逐日房價明細',
    loading: '載入活動中…', error: '暫時無法載入活動資料。', empty: '找不到符合條件的活動。',
    noData: '這個範圍的同條件樣本不足。', date: '入住日', hotel: '飯店',
    eventRate: '活動房價', baseRate: '對照房價', change: '中位價差', pairs: '配對數',
    future: '含未來入住日的預查報價。', daily: '活動日房價', ranking: '飯店價差排行', related: '其他年度', overlaps: '同日活動',
    basis: '台北官網雙人一房一晚。以同飯店、房型、方案、提前天數及已知條件配對，對照前後四週的同星期幾，排除已收錄活動日。海外假期的價差代表同期變動。',
    market: '每日數字以有配對的飯店中位數呈現。各飯店的活動價、對照價與逐組百分比各自取中位數。',
    officialCalendar: '台北市大型活動行事曆',
    types: {concert:'演唱會', sports:'球賽', exhibition:'展會', festival:'大型活動', holiday:'台灣假期', japanHoliday:'日本假期', international:'其他海外假期', school:'親子／學校假期'},
    arenaVenue: '臺北小巨蛋', domeVenue: '臺北大巨蛋', taipeiVenue: '台北市',
    nearbyObserved: '周邊飯店已觀測的官網報價', observations: '報價筆數',
    observationNote: '以下飯店有活動日報價，尚未找到同條件對照日，因此不列價差。',
    allVenues: '所有展館', twtcVenue: '台北世貿一館', tainexVenue: '南港展覽館',
    geo: '房價比較範圍', nearby: '展館周邊 2 公里', citywide: '全台北市', distance: '距展館',
    nearbyEmpty: '展館周邊 2 公里內尚無同條件房價可比較，可切到全台北市查看。',
    distanceBasis: '場館型活動預設比較場館參考點直線 2 公里內的飯店，多展區以最近的展區計算。只計入有配對的官網報價，價差是同期變化。同日活動可能重疊，無法單獨歸因。',
    schoolSource: '日本學校假期採東京都練馬區立中小學的公開日程作地區樣本，各地校曆可能不同。',
    venues: {dome:'臺北大巨蛋', computex:'南港展覽館、台北世貿等展區', taiwan:'台灣', japan:'日本', west:'英美', 'taipei-schools':'台北市學校'},
  },
  en: {
    title: 'Taipei event room rates', search: 'Search events or venues', type: 'Type', venue: 'Venue or region',
    event: 'Event', district: 'Hotel district', all: 'All', source: 'Event dates source',
    choose: 'Choose an event or holiday', more: 'More filters', reset: 'Clear search filters', eventDate: 'Event date',
    searchExample: 'e.g. Lunar New Year, COMPUTEX, Taipei Dome', selectEvent: 'Choose an event to analyze',
    keepSelection: 'The current event remains below.', matches: 'matching events', noMatches: 'No events found. Try clearing the search filters.',
    method: 'Method and sources', summaryBasis: 'Median hotel change is the median of each matched hotel’s percentage change.',
    hotelChange: 'Median hotel change', matchedHotels: 'Matched hotels', matchedDates: 'Event days with matches',
    futureEmpty: 'No comparable advance quotes are available for this event.', districtEmpty: 'No comparable rates in this district. Try all districts.',
    noSamples: 'No comparable rates', rateDetails: 'Daily rate details',
    loading: 'Loading events…', error: 'Event data could not be loaded.', empty: 'No matching events.',
    noData: 'Too few comparable rates for this selection.', date: 'Check-in date', hotel: 'Hotel',
    eventRate: 'Event rate', baseRate: 'Baseline rate', change: 'Median change', pairs: 'Matches',
    future: 'Includes advance quotes for future stays.', daily: 'Rates by event day', ranking: 'Hotel ranking by price change', related: 'Other years', overlaps: 'Overlapping events',
    basis: 'Official Taipei rates for two adults, one room, and one night. Matching uses the same hotel, room type, plan, booking lead time, and known terms. Baselines are the same weekdays within four weeks, excluding listed event days. For overseas holidays, changes show what happened at the same time.',
    market: 'Daily figures are medians across matched hotels. Each hotel’s event rate, baseline rate, and percentage change are calculated as separate medians.',
    officialCalendar: 'Taipei City major events calendar',
    types: {concert:'Concert', sports:'Sports', exhibition:'Exhibition', festival:'Major event', holiday:'Taiwan holiday', japanHoliday:'Japan holidays', international:'Other overseas holidays', school:'Family / school breaks'},
    arenaVenue: 'Taipei Arena', domeVenue: 'Taipei Dome', taipeiVenue: 'Taipei',
    nearbyObserved: 'Official quotes observed near the venue', observations: 'Quotes',
    observationNote: 'These hotels have event-day quotes but no like-for-like baseline, so no price change is shown.',
    allVenues: 'All venues', twtcVenue: 'TWTC Exhibition Hall 1', tainexVenue: 'TaiNEX',
    geo: 'Rate comparison area', nearby: 'Within 2 km of the venue', citywide: 'All Taipei', distance: 'Venue distance',
    nearbyEmpty: 'No comparable rates within 2 km. Switch to All Taipei to see the wider market.',
    distanceBasis: 'Venue-based comparisons default to hotels within 2 km straight-line distance of the venue reference point. Multi-venue events use the nearest exhibition area. Changes compare matched official quotes on event and baseline days. Overlapping events can contribute to the same change.',
    schoolSource: 'Japan school breaks use the published calendar for Nerima municipal schools in Tokyo as a local sample. School schedules vary by area.',
    venues: {dome:'Taipei Dome', computex:'TaiNEX, TWTC and other venues', taiwan:'Taiwan', japan:'Japan', west:'UK and US', 'taipei-schools':'Taipei City schools'},
  },
  ja: {
    title: '台北のイベント別客室料金', search: 'イベント名・会場を検索', type: '種類', venue: '会場・地域',
    event: 'イベント', district: 'ホテルの行政区', all: 'すべて', source: '開催日の出典',
    choose: 'イベント・休暇を選ぶ', more: '詳細フィルター', reset: '検索条件をクリア', eventDate: '開催日',
    searchExample: '例：旧正月、COMPUTEX、台北ドーム', selectEvent: '分析するイベントを選択',
    keepSelection: '下には選択済みのイベントを表示しています。', matches: '件の該当イベント', noMatches: '該当するイベントがありません。検索条件のクリアをお試しください。',
    method: '比較方法と出典', summaryBasis: '「ホテル別変動率の中央値」は、比較できたホテルごとの変動率の中央値です。',
    hotelChange: 'ホテル別変動率の中央値', matchedHotels: '比較対象ホテル', matchedDates: '比較できた開催日',
    futureEmpty: '比較できる事前検索料金はまだありません。', districtEmpty: 'この行政区には比較可能な料金がありません。「すべて」をお試しください。',
    noSamples: '比較可能な料金なし', rateDetails: '日別料金の詳細',
    loading: 'イベントを読み込み中…', error: 'イベントデータを読み込めませんでした。', empty: '該当するイベントがありません。',
    noData: '同条件で比較できる料金が不足しています。', date: 'チェックイン日', hotel: 'ホテル',
    eventRate: '開催日の料金', baseRate: '比較日の料金', change: '変動率の中央値', pairs: '比較件数',
    future: '将来の宿泊日の事前検索料金を含みます。', daily: '開催日別料金', ranking: 'ホテル別の料金変動', related: '他の年', overlaps: '同日開催のイベント',
    basis: '台北のホテル公式料金（大人2名、1室1泊）。同じホテル・客室タイプ・プラン・予約リードタイム・確認済み条件で、前後4週間の同じ曜日と比較します。登録済みのイベント日は比較日から除外します。海外の祝日は同時期の変動を示します。',
    market: '日別の数値は比較できたホテルの中央値です。各ホテルの開催日料金、比較日料金、変動率はそれぞれ中央値を集計しています。',
    officialCalendar: '台北市の大型イベントカレンダー',
    types: {concert:'コンサート', sports:'スポーツ', exhibition:'展示会', festival:'大型イベント', holiday:'台湾の祝日', japanHoliday:'日本の祝日・連休', international:'その他の海外の祝日', school:'家族向け・学校休暇'},
    arenaVenue: '台北アリーナ', domeVenue: '台北ドーム', taipeiVenue: '台北市',
    nearbyObserved: '会場周辺で観測した公式料金', observations: '観測件数',
    observationNote: '開催日の料金を観測しましたが、同条件の比較日料金がないため変動率は表示しません。',
    allVenues: 'すべての会場', twtcVenue: '台北世界貿易センター第1ホール', tainexVenue: '南港展覧館',
    geo: '料金の比較範囲', nearby: '会場から直線2 km以内', citywide: '台北市全域', distance: '会場からの距離',
    nearbyEmpty: '会場から2 km以内に比較可能な料金がありません。台北市全域に切り替えて確認できます。',
    distanceBasis: '会場があるイベントは会場の基準点から直線2 km以内を既定とし、複数会場の場合は最寄りの会場エリアを使います。開催日と比較日に条件をそろえた公式料金を集計します。同日の複数イベントの影響を個別に特定することはできません。',
    schoolSource: '日本の学校休暇は東京都練馬区立小中学校の公開日程を地域サンプルとして使用しています。学校暦は地域によって異なります。',
    venues: {dome:'台北ドーム', computex:'南港展覧館・台北世界貿易センターほか', taiwan:'台湾', japan:'日本', west:'英米', 'taipei-schools':'台北市の学校'},
  },
};

const schoolSampleNames = {
  'nerima-school-summer': { zh:'日本學校暑假（東京樣本）', en:'Japan school summer break (Tokyo sample)', ja:'日本の学校の夏休み（東京サンプル）' },
  'nerima-school-winter': { zh:'日本學校寒假（東京樣本）', en:'Japan school winter break (Tokyo sample)', ja:'日本の学校の冬休み（東京サンプル）' },
  'nerima-school-spring': { zh:'日本學校春假（東京樣本）', en:'Japan school spring break (Tokyo sample)', ja:'日本の学校の春休み（東京サンプル）' },
};

const categoryOf = (event) => event.category === 'international' && event.venue === 'japan' ? 'japanHoliday' : event.category;
const venueOf = (event) => event.venue === 'nerima' ? 'japan' : event.venue;

export function mountTaipeiEvents(root, options) {
  if (!root) return () => {};
  const find = (name) => root.querySelector(`[data-event-${name}]`);
  const search = find('search');
  const date = find('date');
  const categories = find('categories');
  const tag = find('tag');
  const schoolSource = find('school-source');
  const venue = find('venue');
  const venueShortcuts = root.querySelectorAll('[data-event-venue-shortcuts]');
  const geo = find('geo-selection');
  const selection = find('selection');
  const district = find('district');
  const controls = find('controls');
  const reset = find('reset');
  const status = find('status');
  const results = find('results');
  const output = find('output');
  const resultStatus = find('result-status');
  let data;
  let failure = false;
  let started = false;
  let selected = '';
  let category = '';
  let lastEvent = '';
  const todayInTaipei = () => new Intl.DateTimeFormat('sv-SE', {
    timeZone: 'Asia/Taipei', dateStyle: 'short',
  }).format(new Date());

  function fill(select, choices, previous) {
    select.replaceChildren(...choices.map(([id, label]) => new Option(label, id)));
    if (choices.some(([id]) => id === previous)) select.value = previous;
  }

  function table(heading, columns, rows, { showHeading = true } = {}) {
    const section = document.createElement('section');
    const title = document.createElement('h3');
    title.textContent = heading;
    const wrapper = document.createElement('div');
    wrapper.className = 'table-wrap';
    const grid = document.createElement('table');
    const head = grid.createTHead().insertRow();
    columns.forEach((text, index) => {
      const cell = document.createElement('th');
      cell.scope = 'col';
      cell.textContent = text;
      if (index) cell.className = 'num';
      head.append(cell);
    });
    const body = grid.createTBody();
    rows.forEach((values) => {
      const row = body.insertRow();
      values.forEach((value, index) => {
        const cell = index ? row.insertCell() : document.createElement('th');
        if (index) cell.className = 'num';
        else { cell.scope = 'row'; row.append(cell); }
        cell.textContent = value;
      });
    });
    wrapper.append(grid);
    if (showHeading) section.append(title);
    section.append(wrapper);
    return section;
  }

  function render() {
    const { lang, locale, currency, fx, money, hotelName, districtName } = options();
    const t = labels[lang] || labels.en;
    root.querySelectorAll('[data-event-text]').forEach((el) => {
      el.textContent = t[el.dataset.eventText];
    });
    search.placeholder = t.searchExample;
    output.replaceChildren();
    if (!data) {
      status.textContent = failure ? t.error : started ? t.loading : '';
      return;
    }
    controls.hidden = false;
    find('method').hidden = false;
    status.textContent = '';
    const categoryChoices = [['', t.all], ...Object.entries(t.types)];
    if (!categories.childElementCount) {
      for (const [id] of categoryChoices) {
        const button = document.createElement('button');
        button.type = 'button';
        button.dataset.category = id;
        button.addEventListener('click', () => {
          if (id !== category) venue.value = '';
          category = id;
          render();
        });
        categories.append(button);
      }
    }
    for (const [index, [id, label]] of categoryChoices.entries()) {
      const button = categories.children[index];
      button.textContent = label;
      button.setAttribute('aria-pressed', String(id === category));
    }
    const venueNames = { ...t.venues, twtc: t.twtcVenue, tainex: t.tainexVenue, arena: t.arenaVenue, taipei: t.taipeiVenue };
    const venueOptions = category === 'exhibition'
      ? [['twtc', t.twtcVenue], ['tainex', t.tainexVenue]]
      : category === 'concert' ? [['arena', t.arenaVenue], ['dome', t.domeVenue]] : Object.entries(venueNames);
    fill(venue, [['', t.all], ...venueOptions], venue.value);
    for (const panel of venueShortcuts) {
      panel.hidden = category !== panel.dataset.venueCategory;
      for (const button of panel.children) {
        button.setAttribute('aria-pressed', String(button.dataset.venueShortcut === venue.value));
      }
    }
    const districts = [...new Set(Object.values(data.hotels).map((hotel) => hotel.district).filter(Boolean))];
    districts.sort((a, b) => districtName(a).localeCompare(districtName(b), locale));
    fill(district, [['', t.all], ...districts.map((id) => [id, districtName(id)])], district.value);
    const number = new Intl.NumberFormat(locale);
    const byId = new Map(data.events.map((event) => [event.id, event]));
    const name = (event) => schoolSampleNames[event.series]?.[lang] || event.name[lang] || event.name.en;
    const searchable = (text) => text.normalize('NFKC').replaceAll('臺', '台').toLocaleLowerCase(locale);
    const query = searchable(search.value.trim());
    const events = data.events.filter((event) =>
      (!date.value || event.days.some((day) => day.date === date.value)) &&
      (!category || category === categoryOf(event)) && (!venue.value || venue.value === venueOf(event) || event.venue_areas?.includes(venue.value)) &&
      [event.id, ...Object.values(event.name), ...Object.values(schoolSampleNames[event.series] || {}),
        ...Object.values(labels).flatMap((item) => [
          item.types[categoryOf(event)], item.venues[venueOf(event)],
          ...(event.venue_areas || []).map((area) => item[`${area}Venue`]), item[`${event.venue}Venue`],
        ])].filter(Boolean)
        .some((text) => searchable(text).includes(query)));
    const filtered = Boolean(query || date.value || category || venue.value);
    reset.disabled = !filtered;
    const choices = events.map((event) => {
      const suffix = Object.keys(event.hotels).length ? '' : ` · ${t.noSamples}`;
      return [event.id, `${event.days[0].date} · ${name(event)}${suffix}`];
    });
    fill(selection, [['', t.selectEvent], ...choices], selected);
    selection.disabled = !events.length;
    const outside = selected && !events.some((event) => event.id === selected);
    const matchCount = events.length ? `${number.format(events.length)} ${t.matches}` : t.noMatches;
    find('count').textContent = outside ? `${matchCount} ${t.keepSelection}` : matchCount;

    const event = byId.get(selected);
    results.hidden = !event;
    if (!event) return;
    const distances = event.venue_distances_km;
    const hasGeography = Boolean(distances);
    find('geo').hidden = !hasGeography;
    find('district-control').hidden = hasGeography;
    fill(geo, [['nearby', t.nearby], ['city', t.citywide]], lastEvent === event.id ? geo.value : 'nearby');
    lastEvent = event.id;
    const nearbyOnly = hasGeography && geo.value === 'nearby';
    const firstDate = event.days[0].date;
    const lastDate = event.days.at(-1).date;
    const dateRange = firstDate === lastDate ? firstDate : `${firstDate} – ${lastDate}`;
    const isFuture = lastDate > todayInTaipei();
    find('heading').textContent = name(event);
    tag.dataset.category = categoryOf(event);
    tag.textContent = t.types[categoryOf(event)];
    schoolSource.hidden = !schoolSampleNames[event.series];
    schoolSource.textContent = t.schoolSource;
    const scope = find('scope');
    const source = document.createElement('a');
    source.href = event.source_url;
    source.textContent = t.source;
    source.target = '_blank';
    source.rel = 'noopener noreferrer';
    const areaLabel = hasGeography ? ` · ${nearbyOnly ? t.nearby : t.citywide}` : '';
    scope.replaceChildren(`${dateRange} · ${venueNames[venueOf(event)]}${areaLabel} · `, source);
    if (event.additional_source_url) {
      const extra = source.cloneNode(true);
      extra.href = event.additional_source_url;
      extra.textContent = 'US OPM';
      scope.append(' · ', extra);
    }

    const include = ([id]) => {
      if (hasGeography) return !nearbyOnly || (Number.isFinite(distances[id]) && distances[id] <= data.nearby_distance_km);
      return !district.value || data.hotels[id].district === district.value;
    };
    const percent = new Intl.NumberFormat(locale, { style:'percent', signDisplay:'exceptZero', maximumFractionDigits:1 });
    const formatChange = (value) => value === null ? '—' : percent.format(value / 100);
    const format = (row) => [
      money(row.event_twd), money(row.baseline_twd),
      formatChange(row.change_pct), number.format(row.pairs),
    ];
    const columns = [t.eventRate, t.baseRate, t.change, t.pairs];
    const daily = event.days.map((day) => {
      const hotels = Object.entries(day.hotels).filter(include).map(([, item]) => item);
      return {
        date: day.date,
        event_twd: median(hotels.map((item) => item.event_twd)),
        baseline_twd: median(hotels.map((item) => item.baseline_twd)),
        change_pct: median(hotels.map((item) => item.change_pct)),
        pairs: hotels.reduce((sum, item) => sum + item.pairs, 0),
      };
    });
    const ranked = Object.entries(event.hotels).filter(include).sort((a,b) => b[1].change_pct - a[1].change_pct);
    const matchedDates = daily.filter((day) => day.pairs > 0).length;
    resultStatus.textContent = ranked.length
      ? (isFuture ? t.future : '')
      : (nearbyOnly ? t.nearbyEmpty : !hasGeography && district.value && Object.keys(event.hotels).length
        ? t.districtEmpty : isFuture ? t.futureEmpty : t.noData);
    if (ranked.length) {
      const summary = document.createElement('dl');
      summary.className = 'event-kpis';
      for (const [label, value] of [
        [t.hotelChange, formatChange(median(ranked.map(([, item]) => item.change_pct)))],
        [t.matchedHotels, number.format(ranked.length)],
        [t.matchedDates, `${number.format(matchedDates)} / ${number.format(daily.length)}`],
      ]) {
        const metric = document.createElement('div');
        const term = document.createElement('dt');
        const result = document.createElement('dd');
        term.textContent = label;
        result.textContent = value;
        metric.append(term, result);
        summary.append(metric);
      }
      output.append(summary);
    }
    if (daily.length > 1 && daily.some((day) => day.pairs)) {
      const chart = document.createElement('div');
      chart.className = 'chart-wrap';
      const legend = document.createElement('div');
      legend.className = 'legend';
      const hidden = new Set();
      const draw = () => renderLineChart({
        root: chart, legend, xValues: daily.map((day) => day.date), xLabel: (day) => day.slice(5),
        title: t.daily, locale, currency, hidden, emptyLabel: t.noData,
        series: [
          { name: t.eventRate, color: '#005689', points: daily.map((day) => convertCurrency(day.event_twd, currency, fx)) },
          { name: t.baseRate, color: '#a6192e', points: daily.map((day) => convertCurrency(day.baseline_twd, currency, fx)) },
        ],
        onToggle: (name) => {
          if (hidden.has(name)) hidden.delete(name);
          else hidden.add(name);
          draw();
        },
      });
      output.append(chart, legend);
      draw();
    }
    if (ranked.length) {
      const dailyTable = table(t.daily, [t.date, ...columns], daily.map((day) => [day.date, ...format(day)]), { showHeading: daily.length === 1 });
      if (daily.length === 1) output.append(dailyTable);
      const km = new Intl.NumberFormat(locale, { style:'unit', unit:'kilometer', maximumFractionDigits:1 });
      output.append(table(t.ranking, [t.hotel, ...columns, ...(hasGeography ? [t.distance] : [])],
        ranked.map(([id, item]) => [
          hotelName(id, data.hotels[id].name), ...format(item),
          ...(hasGeography ? [Number.isFinite(distances[id]) ? km.format(distances[id]) : '—'] : []),
        ])));
      if (daily.length > 1) {
        const detail = document.createElement('details');
        detail.className = 'event-more';
        const title = document.createElement('summary');
        title.textContent = t.rateDetails;
        detail.append(title, dailyTable);
        output.append(detail);
      }
    }

    if (nearbyOnly && !ranked.length && Object.keys(event.nearby_observations || {}).length) {
      const note = document.createElement('p');
      note.textContent = t.observationNote;
      output.append(note, table(t.nearbyObserved, [t.hotel, t.observations], Object.entries(event.nearby_observations)
        .sort(([a], [b]) => distances[a] - distances[b])
        .map(([id, count]) => [hotelName(id, data.hotels[id].name), number.format(count)])));
    }

    const related = data.events.filter((item) => item.series === event.series && item.id !== event.id);
    for (const [caption, items] of [[t.overlaps, event.overlaps.map((id) => byId.get(id)).filter(Boolean)], [t.related, related]]) {
      if (!items.length) continue;
      const links = document.createElement('div');
      links.className = 'event-linked';
      const heading = document.createElement('h3');
      heading.textContent = caption;
      links.append(heading);
      items.forEach((item) => {
        const button = document.createElement('button');
        button.type = 'button';
        button.textContent = `${item.days[0].date} · ${name(item)}`;
        button.addEventListener('click', () => {
          clearFilters();
          selected = item.id;
          render();
          find('heading').focus();
        });
        links.append(button);
      });
      output.append(links);
    }
  }

  function clearFilters() {
    category = venue.value = search.value = date.value = '';
  }

  reset.addEventListener('click', () => {
    clearFilters();
    render();
    search.focus();
  });

  function load() {
    if (started) return;
    started = true;
    render();
    window.HotelDataLoader.loadJson('./data/taipei_event_rates.json').then((payload) => {
      data = payload;
      const recent = [...data.events].sort((a, b) => b.days[0].date.localeCompare(a.days[0].date));
      data.events = recent;
      const today = todayInTaipei();
      const withMatches = recent.filter((event) => Object.keys(event.hotels).length);
      selected = (withMatches.find((event) => event.days.at(-1).date < today) || withMatches.at(-1) || recent[0])?.id || '';
      render();
    }).catch(() => { failure = true; render(); });
  }

  search.addEventListener('input', render);
  for (const panel of venueShortcuts) {
    panel.addEventListener('click', (event) => {
      const button = event.target.closest('[data-venue-shortcut]');
      if (button) {
        venue.value = button.dataset.venueShortcut;
        render();
      }
    });
  }
  [date, venue, district, geo].forEach((input) => input.addEventListener('change', render));
  selection.addEventListener('change', () => {
    if (selection.value) selected = selection.value;
    render();
  });
  render();
  load();
  return render;
}
