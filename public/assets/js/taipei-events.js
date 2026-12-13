import { convertCurrency, median } from './metrics.js';
import { renderLineChart } from './charts.js';

const labels = {
  zh: {
    title: '台北活動房價分析', search: '搜尋活動或場館', type: '類型', venue: '場館／地區',
    event: '活動', district: '飯店行政區', all: '全部', source: '活動日期來源',
    loading: '載入活動中…', error: '暫時無法載入活動資料。', empty: '找不到符合條件的活動。',
    noData: '這個範圍的同條件樣本不足。', date: '入住日', hotel: '飯店',
    eventRate: '活動房價', baseRate: '對照房價', change: '中位價差', pairs: '配對數',
    future: '含未來入住日的預查報價。', daily: '活動日房價', ranking: '飯店價差排行', related: '其他年度', overlaps: '同日活動',
    basis: '台北官網雙人一房一晚。以同飯店、房型、方案、提前天數及已知條件配對，對照前後四週的同星期幾，排除已收錄活動日。海外假期的價差代表同期變動。',
    market: '每日數字以有配對的飯店中位數呈現。各飯店的活動價、對照價與逐組百分比各自取中位數。',
    officialCalendar: '台北市大型活動行事曆',
    types: {concert:'演唱會', sports:'球賽', exhibition:'展會', festival:'大型活動', holiday:'台灣假期', international:'海外假期', school:'學校假期／親子'},
    venues: {dome:'臺北大巨蛋', computex:'南港展覽館等展區', taiwan:'台灣', japan:'日本', west:'英美', 'taipei-schools':'台北市學校', nerima:'東京都練馬區'},
  },
  en: {
    title: 'Taipei event room rates', search: 'Search events or venues', type: 'Type', venue: 'Venue or region',
    event: 'Event', district: 'Hotel district', all: 'All', source: 'Event dates source',
    loading: 'Loading events…', error: 'Event data could not be loaded.', empty: 'No matching events.',
    noData: 'Too few comparable rates for this selection.', date: 'Check-in date', hotel: 'Hotel',
    eventRate: 'Event rate', baseRate: 'Baseline rate', change: 'Median change', pairs: 'Matches',
    future: 'Includes advance quotes for future stays.', daily: 'Rates by event day', ranking: 'Hotel ranking by price change', related: 'Other years', overlaps: 'Overlapping events',
    basis: 'Official Taipei rates for two adults, one room, and one night. Matching uses the same hotel, room type, plan, booking lead time, and known terms. Baselines are the same weekdays within four weeks, excluding listed event days. For overseas holidays, changes show what happened at the same time.',
    market: 'Daily figures are medians across matched hotels. Each hotel’s event rate, baseline rate, and percentage change are calculated as separate medians.',
    officialCalendar: 'Taipei City major events calendar',
    types: {concert:'Concert', sports:'Sports', exhibition:'Exhibition', festival:'Major event', holiday:'Taiwan holiday', international:'Overseas holiday', school:'School break'},
    venues: {dome:'Taipei Dome', computex:'TaiNEX and other venues', taiwan:'Taiwan', japan:'Japan', west:'UK and US', 'taipei-schools':'Taipei City schools', nerima:'Nerima, Tokyo'},
  },
  ja: {
    title: '台北のイベント別客室料金', search: 'イベント名・会場を検索', type: '種類', venue: '会場・地域',
    event: 'イベント', district: 'ホテルの行政区', all: 'すべて', source: '開催日の出典',
    loading: 'イベントを読み込み中…', error: 'イベントデータを読み込めませんでした。', empty: '該当するイベントがありません。',
    noData: '同条件で比較できる料金が不足しています。', date: 'チェックイン日', hotel: 'ホテル',
    eventRate: '開催日の料金', baseRate: '比較日の料金', change: '変動率の中央値', pairs: '比較件数',
    future: '将来の宿泊日の事前検索料金を含みます。', daily: '開催日別料金', ranking: 'ホテル別の料金変動', related: '他の年', overlaps: '同日開催のイベント',
    basis: '台北のホテル公式料金（大人2名、1室1泊）。同じホテル・客室タイプ・プラン・予約リードタイム・確認済み条件で、前後4週間の同じ曜日と比較します。登録済みのイベント日は比較日から除外します。海外の祝日は同時期の変動を示します。',
    market: '日別の数値は比較できたホテルの中央値です。各ホテルの開催日料金、比較日料金、変動率はそれぞれ中央値を集計しています。',
    officialCalendar: '台北市の大型イベントカレンダー',
    types: {concert:'コンサート', sports:'スポーツ', exhibition:'展示会', festival:'大型イベント', holiday:'台湾の祝日', international:'海外の祝日', school:'学校の休暇'},
    venues: {dome:'台北ドーム', computex:'南港展覧館ほか', taiwan:'台湾', japan:'日本', west:'英米', 'taipei-schools':'台北市の学校', nerima:'東京都練馬区'},
  },
};

export function mountTaipeiEvents(root, options) {
  if (!root) return () => {};
  const find = (name) => root.querySelector(`[data-event-${name}]`);
  const search = find('search');
  const date = find('date');
  const type = find('type');
  const venue = find('venue');
  const selection = find('selection');
  const district = find('district');
  let data;
  let failure = false;
  let started = false;
  let selected = '';

  function fill(select, choices, previous) {
    select.replaceChildren(...choices.map(([id, label]) => new Option(label, id)));
    if (choices.some(([id]) => id === previous)) select.value = previous;
  }

  function table(heading, columns, rows) {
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
    section.append(title, wrapper);
    return section;
  }

  function render() {
    const { lang, locale, currency, fx, money, hotelName, districtName } = options();
    const t = labels[lang] || labels.en;
    root.querySelectorAll('[data-event-text]').forEach((el) => {
      el.textContent = t[el.dataset.eventText];
    });
    search.placeholder = t.search;
    const status = find('status');
    const output = find('output');
    output.replaceChildren();
    if (!data) {
      status.textContent = failure ? t.error : started ? t.loading : '';
      return;
    }
    const controls = find('controls');
    controls.hidden = false;
    fill(type, [['', t.all], ...Object.entries(t.types)], type.value);
    fill(venue, [['', t.all], ...Object.entries(t.venues)], venue.value);
    const districts = [...new Set(Object.values(data.hotels).map((hotel) => hotel.district).filter(Boolean))];
    districts.sort((a, b) => districtName(a).localeCompare(districtName(b), locale));
    fill(district, [['', t.all], ...districts.map((id) => [id, districtName(id)])], district.value);
    const byId = new Map(data.events.map((event) => [event.id, event]));
    const name = (event) => event.name[lang] || event.name.en;
    const searchable = (text) => text.normalize('NFKC').replaceAll('臺', '台').toLocaleLowerCase(locale);
    const query = searchable(search.value.trim());
    const events = data.events.filter((event) =>
      (!date.value || event.days.some((day) => day.date === date.value)) &&
      (!type.value || type.value === event.category) && (!venue.value || venue.value === event.venue) &&
      [event.id, ...Object.values(event.name), ...Object.values(labels).map((item) => item.types[event.category]), ...Object.values(labels).map((item) => item.venues[event.venue])]
        .some((text) => searchable(text).includes(query)));
    const choices = events.map((event) => [event.id, `${event.days[0].date} · ${name(event)}`]);
    fill(selection, choices, selected);
    const event = byId.get(selection.value);
    status.textContent = event ? '' : t.empty;
    if (!event) return;
    selected = event.id;
    const meta = document.createElement('p');
    const source = document.createElement('a');
    source.href = event.source_url;
    source.textContent = t.source;
    source.target = '_blank';
    source.rel = 'noopener noreferrer';
    meta.append(`${t.venues[event.venue]} · `, source);
    if (event.additional_source_url) {
      const extra = source.cloneNode(true);
      extra.href = event.additional_source_url;
      extra.textContent = 'US OPM';
      meta.append(' · ', extra);
    }
    const today = new Intl.DateTimeFormat('sv-SE', { timeZone: 'Asia/Taipei', dateStyle: 'short' }).format(new Date());
    if (event.days.at(-1).date > today) meta.append(` · ${t.future}`);
    output.append(meta);
    const related = data.events.filter((item) => item.series === event.series && item.id !== event.id);
    for (const [caption, items] of [[t.overlaps, event.overlaps.map((id) => byId.get(id))], [t.related, related]]) {
      if (!items.length) continue;
      const line = document.createElement('p');
      line.append(`${caption} · `);
      items.forEach((item) => {
        const button = document.createElement('button');
        button.type = 'button';
        button.textContent = `${item.days[0].date} · ${name(item)}`;
        button.addEventListener('click', () => {
          type.value = venue.value = search.value = date.value = '';
          selected = item.id;
          render();
        });
        line.append(button, ' ');
      });
      output.append(line);
    }

    const include = ([id]) => !district.value || data.hotels[id].district === district.value;
    const number = new Intl.NumberFormat(locale);
    const percent = new Intl.NumberFormat(locale, { style:'percent', signDisplay:'exceptZero', maximumFractionDigits:1 });
    const format = (row) => [
      money(row.event_twd), money(row.baseline_twd),
      row.change_pct === null ? '—' : percent.format(row.change_pct / 100), number.format(row.pairs),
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
    output.append(table(t.daily, [t.date, ...columns], daily.map((day) => [day.date, ...format(day)])));
    const ranked = Object.entries(event.hotels).filter(include).sort((a,b) => b[1].change_pct - a[1].change_pct);
    if (ranked.length) {
      output.append(table(t.ranking, [t.hotel, ...columns],
        ranked.map(([id, item]) => [hotelName(id, data.hotels[id].name), ...format(item)])));
      const note = document.createElement('p');
      note.textContent = t.market;
      output.append(note);
    } else status.textContent = t.noData;
  }

  function load() {
    if (started || !root.open) return;
    started = true;
    render();
    window.HotelDataLoader.loadJson('./data/taipei_event_rates.json').then((payload) => {
      data = payload;
      const recent = [...data.events].sort((a, b) => b.days[0].date.localeCompare(a.days[0].date));
      data.events = recent;
      selected = recent.find((event) => Object.keys(event.hotels).length)?.id || '';
      render();
    }).catch(() => { failure = true; render(); });
  }

  root.addEventListener('toggle', load);
  if (location.hash === '#taipeiEvents') root.open = true;
  search.addEventListener('input', render);
  [date, type, venue, district].forEach((input) => input.addEventListener('change', render));
  selection.addEventListener('change', () => { selected = selection.value; render(); });
  render();
  load();
  return render;
}
