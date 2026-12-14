import { DISTRICT_NAMES, LOCALES } from './i18n.js';
import { formatMoney } from './metrics.js';
import { mountTaipeiEvents } from './taipei-events.js';

const text = {
  zh: { back: '← 歷史房價分析', title: '台北活動與假期分析', language: '語言', currency: '幣別', printPage: 'PDF／列印' },
  en: { back: '← Historical rate analysis', title: 'Taipei event and holiday analysis', language: 'Language', currency: 'Currency', printPage: 'PDF / Print' },
  ja: { back: '← 料金履歴分析', title: '台北のイベント・休暇分析', language: '言語', currency: '通貨', printPage: 'PDF／印刷' },
};

const language = document.querySelector('#language');
const currency = document.querySelector('#currency');
const storedLanguage = localStorage.getItem('hotel-lang');
language.value = Object.hasOwn(text, storedLanguage) ? storedLanguage : 'zh';
const storedCurrency = localStorage.getItem('hotel-currency');
currency.value = ['TWD', 'USD', 'JPY'].includes(storedCurrency) ? storedCurrency : 'TWD';
let fx = { TWD: 1, USD: .03178, JPY: 4.9928 };
let names = {};

const renderEvents = mountTaipeiEvents(document.querySelector('#taipeiEvents'), () => {
  const lang = language.value;
  const locale = LOCALES[lang];
  const moneyOptions = { locale, currency: currency.value, rates: fx };
  return {
    lang, locale, currency: currency.value, fx,
    money: (value) => formatMoney(value, moneyOptions),
    hotelName: (id, name) => (lang === 'zh' ? names[id] : null) || name || id,
    districtName: (district) => DISTRICT_NAMES[lang]?.[district] || district,
  };
});

function renderPage() {
  const lang = language.value;
  document.documentElement.lang = lang === 'zh' ? 'zh-Hant' : lang;
  document.title = text[lang].title;
  document.querySelectorAll('[data-page-text]').forEach((node) => {
    node.textContent = text[lang][node.dataset.pageText];
  });
  renderEvents();
}

language.addEventListener('change', () => {
  localStorage.setItem('hotel-lang', language.value);
  renderPage();
});
currency.addEventListener('change', () => {
  localStorage.setItem('hotel-currency', currency.value);
  renderEvents();
});

const back = document.querySelector('#backToHistory');
back.addEventListener('click', (event) => {
  if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || !document.referrer || history.length < 2) return;
  const referrer = new URL(document.referrer);
  const destination = new URL(back.href);
  if (referrer.origin === destination.origin && referrer.pathname === destination.pathname) {
    event.preventDefault();
    history.back();
  }
});

const load = window.HotelDataLoader.loadJson;
load('./data/fx.json').then((payload) => { fx = payload.rates || fx; renderEvents(); }).catch(() => {});
load('./data/hotel_names_zh.json').then((payload) => { names = payload.names || {}; renderEvents(); }).catch(() => {});
renderPage();
