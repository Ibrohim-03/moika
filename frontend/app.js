// ===================== Состояние приложения =====================
const API = "/api";
let token = localStorage.getItem("token");
let me = null;              // кто вошёл: { full_name, role, wash: {name} }
let page = "shift";         // открытая страница
let reportPeriod = "day";   // отчёт: day / week / month
let selWasher = Number(localStorage.getItem("selWasher")) || null; // кто сейчас моет
let washers = [];           // мойщики
let services = [];          // услуги и цены
let confirmAction = null;   // что сделать после «Да» в окне подтверждения
let payMethod = "cash";     // как платит клиент: cash / transfer / debt

const PAY_NAMES = { cash: "Наличные", transfer: "Перевод", qr: "QR", debt: "В долг" };

const app = document.getElementById("app");
const nav = document.getElementById("nav");
const topbar = document.getElementById("topbar");
const modal = document.getElementById("modal");

// ===================== Иконки (SVG) =====================
const ICONS = {
  mic: '<rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/>',
  link: '<path d="M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1"/><path d="M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1"/>',
  print: '<path d="M7 9V3h10v6"/><rect x="3" y="9" width="18" height="8" rx="2"/><path d="M7 14h10v7H7z"/>',
  sun: '<circle cx="12" cy="12" r="4.2"/><path d="M12 2.5v2.2M12 19.3v2.2M4.6 4.6l1.6 1.6M17.8 17.8l1.6 1.6M2.5 12h2.2M19.3 12h2.2M4.6 19.4l1.6-1.6M17.8 6.2l1.6-1.6"/>',
  moon: '<path d="M20 14.5A8.5 8.5 0 0 1 9.5 4a8.5 8.5 0 1 0 10.5 10.5z"/>',
  spark: '<path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z"/><path d="M19 15.5l.8 2 2 .8-2 .8-.8 2-.8-2-2-.8 2-.8z"/>',
  drop: '<path d="M12 2.7s6.5 7.1 6.5 11.8a6.5 6.5 0 0 1-13 0C5.5 9.8 12 2.7 12 2.7z"/>',
  chart: '<path d="M3 21h18"/><rect x="5" y="11" width="3.2" height="7" rx="1"/><rect x="10.4" y="5" width="3.2" height="13" rx="1"/><rect x="15.8" y="13" width="3.2" height="5" rx="1"/>',
  users: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c.6-3.6 3.3-5.5 6.5-5.5s5.9 1.9 6.5 5.5"/><path d="M16 4.8a3.3 3.3 0 0 1 0 6.4M18 14.8c2 .7 3.2 2.5 3.5 5.2"/>',
  wallet: '<path d="M3 7.5A2.5 2.5 0 0 1 5.5 5H18v2.5"/><rect x="3" y="7.5" width="18" height="12" rx="2.5"/><path d="M16 13.5h2"/>',
  tag: '<path d="M3 12V4a1 1 0 0 1 1-1h8l9 9-9 9z"/><circle cx="7.5" cy="7.5" r="1.5"/>',
  car: '<path d="M3 16v-3.5L5.2 7a2 2 0 0 1 1.8-1.2h10A2 2 0 0 1 18.8 7L21 12.5V16a1 1 0 0 1-1 1h-1M5 17H4a1 1 0 0 1-1-1M9 17h6M3.5 12h17"/><circle cx="7" cy="17" r="2"/><circle cx="17" cy="17" r="2"/>',
  coins: '<ellipse cx="9" cy="7" rx="6" ry="3"/><path d="M3 7v4c0 1.7 2.7 3 6 3s6-1.3 6-3V7"/><path d="M9 14v3c0 1.7 2.7 3 6 3s6-1.3 6-3v-4c0-1.6-2.4-2.9-5.5-3"/>',
  logout: '<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  close: '<path d="M18 6 6 18M6 6l12 12"/>',
  trash: '<path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6"/>',
  check: '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  play: '<path d="M7 4.5v15l13-7.5z"/>',
  stop: '<rect x="5.5" y="5.5" width="13" height="13" rx="2.5"/>',
  edit: '<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="m13.5 6.5 4 4"/>',
  receipt: '<path d="M6 3h12v18l-3-2-3 2-3-2-3 2z"/><path d="M9 8h6M9 12h6"/>',
  history: '<path d="M3 12a9 9 0 1 0 3-6.7L3 8"/><path d="M3 3v5h5"/><path d="M12 7v5l3 2"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21c.8-4 4-6 8-6s7.2 2 8 6"/>',
  lock: '<rect x="4" y="10.5" width="16" height="10.5" rx="2.5"/><path d="M8 10.5V7a4 4 0 0 1 8 0v3.5"/>',
  home: '<path d="M4 10 12 3.5 20 10v9.5a1 1 0 0 1-1 1h-4.5V15h-5v5.5H5a1 1 0 0 1-1-1z"/>',
  phone: '<path d="M5 4h3.5l1.5 4.5-2.2 1.4a11 11 0 0 0 6.3 6.3l1.4-2.2L20 15.5V19a1.5 1.5 0 0 1-1.6 1.5C10.5 20 4 13.5 3.5 5.6A1.5 1.5 0 0 1 5 4z"/>',
  alert: '<path d="M12 3 2 20h20z"/><path d="M12 10v4M12 17.2v.1"/>',
};

function icon(name, size = 24) {
  return `<svg class="icon" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none"
    stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${ICONS[name]}</svg>`;
}

// Логотип: капля воды. У каждого логотипа свой id градиента,
// иначе спрятанный логотип (в меню на телефоне) «съедает» цвет у видимого.
let logoCount = 0;
function logo(size = 34) {
  const id = "lgLogo" + logoCount++;
  return `<svg width="${size}" height="${size}" viewBox="0 0 40 40" class="icon">
    <defs><linearGradient id="${id}" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="#5BC4EA"/><stop offset="1" stop-color="#1679B8"/></linearGradient></defs>
    <rect width="40" height="40" rx="11" fill="url(#${id})"/>
    <path d="M20 8.5s8 8.6 8 14.2a8 8 0 0 1-16 0c0-5.6 8-14.2 8-14.2z" fill="#fff"/>
    <path d="M16.3 23.2a4 4 0 0 0 3.4 4" stroke="#1E9BD7" stroke-width="2.2" stroke-linecap="round" fill="none"/>
  </svg>`;
}

// ===================== Машинки (SVG) =====================
// Каждая машина — корпус, окна и колёса в рамке 120 × 52
const CARS = {
  sedan: {
    body: "M8 34C8 28 12 26 18 25L34 22 46 12C48 10 51 9 54 9H80C84 9 87 10 89 13L97 22 108 25C112 26 114 29 114 33V37C114 39 113 40 111 40H9C8 40 8 39 8 37Z",
    wins: ["M49 14 42 22H63V13H54C52 13 50.5 13 49 14Z", "M67 13V22H91L86 15C85 13.6 83.5 13 81.5 13Z"],
    wheels: [[30, 40, 8], [92, 40, 8]],
  },
  suv: {
    body: "M6 36C6 30 9 27 14 26L26 24 34 10C35 8 37 7 40 7H94C98 7 100 9 101 12L106 25C111 26 114 29 114 34V38C114 40 113 41 111 41H9C7 41 6 40 6 38Z",
    wins: ["M38 11 32 24H60V11Z", "M64 11V24H102L98 13C97.5 11.7 96.5 11 95 11Z"],
    wheels: [[30, 41, 9], [92, 41, 9]],
  },
  van: {
    body: "M6 36C6 30 9 27 14 26L22 25 36 9C38 7 40 6 44 6H104C108 6 110 8 111 12L114 30V38C114 40 113 41 111 41H9C7 41 6 40 6 38Z",
    wins: ["M42 10 28 25H58V10Z", "M62 10V25H84V10Z", "M88 10V25H109.5L107 12C106.7 10.8 106 10 104.5 10Z"],
    wheels: [[28, 41, 9], [94, 41, 9]],
  },
  truck: {
    body: "M6 38V27C6 25 7 23 9 22L18 11C19 9.6 20.5 9 22 9H40C41.5 9 42 10 42 11V38ZM45 5H112C113.5 5 114 6 114 7.5V38H45Z",
    wins: ["M22 13 14 23H38V13Z"],
    wheels: [[24, 40, 8.5], [94, 40, 8.5]],
  },
};

function carSvg(kind) {
  if (kind === "interior") {
    // Руль — химчистка салона
    return `<svg class="car" viewBox="0 0 120 52"><g transform="translate(60 26)" fill="none" stroke="currentColor" stroke-linecap="round">
      <circle r="20" stroke-width="6"/><path d="M-19-3H-6M19-3H6M0 6V19" stroke-width="6"/></g>
      <circle cx="60" cy="26" r="7" fill="currentColor"/>
      <path d="M22 10l2 5 5 2-5 2-2 5-2-5-5-2 5-2zM98 30l1.5 3.5 3.5 1.5-3.5 1.5-1.5 3.5-1.5-3.5-3.5-1.5 3.5-1.5z" fill="currentColor" opacity=".55"/></svg>`;
  }
  const c = CARS[kind] || CARS.sedan;
  const foam = kind === "foam"
    ? [[38, 13, 4], [46, 9, 5.5], [56, 7, 4.5], [65, 5.5, 5.5], [75, 7, 4.5], [84, 9.5, 5], [92, 14, 3.5], [18, 23, 3], [104, 23, 3]]
        .map(([x, y, r]) => `<circle class="foam" cx="${x}" cy="${y}" r="${r}"/>`).join("")
    : "";
  return `<svg class="car" viewBox="0 0 120 52">
    <path class="body" d="${c.body}"/>
    ${c.wins.map((w) => `<path class="win" d="${w}"/>`).join("")}
    ${c.wheels.map(([x, y, r]) => `<circle class="tire" cx="${x}" cy="${y}" r="${r}"/><circle class="rim" cx="${x}" cy="${y}" r="${r * 0.45}"/>`).join("")}
    ${foam}
  </svg>`;
}

const KINDS = [
  ["sedan", "Легковая"], ["suv", "Джип"], ["van", "Минивэн"],
  ["truck", "Грузовая"], ["foam", "Комплекс"], ["interior", "Салон"],
];

// Большая картинка: бокс мойки, машина в пене и керхер с пистолетом
function heroScene() {
  const drops = [[334, 300, 0], [346, 322, .5], [322, 336, 1], [360, 345, .3], [470, 300, .8], [520, 316, 1.2], [420, 330, .6]]
    .map(([x, y, d]) => `<circle class="drop" cx="${x}" cy="${y}" r="2.6" fill="#BFEAFF" style="animation-delay:${d}s"/>`).join("");
  const suds = [[362, 238, 9], [378, 231, 11], [396, 233, 9], [414, 228, 12], [434, 231, 10], [452, 227, 12], [472, 231, 10],
    [490, 229, 11], [508, 232, 9], [526, 236, 10], [543, 240, 8], [288, 289, 8], [304, 286, 10], [320, 290, 8], [276, 294, 6],
    [560, 262, 7], [566, 280, 6], [545, 300, 5]]
    .map(([x, y, r], i) => `<circle cx="${x}" cy="${y}" r="${r}" style="animation-delay:${(i % 5) * .4}s"/>`).join("");
  return `<svg class="scene" viewBox="0 0 640 440" xmlns="http://www.w3.org/2000/svg">
    <defs>
      <linearGradient id="hgBay" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1F4E70"/><stop offset="1" stop-color="#143852"/></linearGradient>
      <linearGradient id="hgCar" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFFFFF"/><stop offset="1" stop-color="#9ED4EE"/></linearGradient>
      <linearGradient id="hgSpray" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#E2F6FF" stop-opacity=".95"/><stop offset="1" stop-color="#BFEAFF" stop-opacity="0"/></linearGradient>
      <linearGradient id="hgYellow" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFD84D"/><stop offset="1" stop-color="#F0B400"/></linearGradient>
    </defs>
    <!-- бокс мойки -->
    <path d="M50 380V150Q50 96 104 96H536Q590 96 590 150V380Z" fill="url(#hgBay)"/>
    <path d="M50 380V150Q50 96 104 96H536Q590 96 590 150V380" fill="none" stroke="#2A6189" stroke-width="10"/>
    <g fill="#5BC4EA" opacity=".4"><rect x="120" y="124" width="90" height="6" rx="3"/><rect x="275" y="124" width="90" height="6" rx="3"/><rect x="430" y="124" width="90" height="6" rx="3"/></g>
    <rect x="220" y="72" width="200" height="46" rx="13" fill="#1E9BD7"/>
    <text x="320" y="102" text-anchor="middle" font-family="Rubik, sans-serif" font-weight="800" font-size="20" fill="#0F2A3F">АВТОМОЙКА</text>
    <!-- пол -->
    <rect x="16" y="372" width="608" height="60" rx="12" fill="#0A1E2F"/>
    <line x1="40" y1="402" x2="600" y2="402" stroke="#FFC72C" stroke-width="4" stroke-dasharray="26 18" opacity=".45"/>
    <ellipse cx="430" cy="376" rx="200" ry="10" fill="#5BC4EA" opacity=".22"/>

    <!-- машина (джип) -->
    <g transform="translate(250 222) scale(3)">
      <path d="${CARS.suv.body}" fill="url(#hgCar)"/>
      <path d="M38 11 32 24H60V11Z" fill="#17425F"/><path d="M64 11V24H102L98 13C97.5 11.7 96.5 11 95 11Z" fill="#17425F"/>
      <path d="M44 11h6l-6 13h-6zM70 11h5l-5 13h-5z" fill="#fff" opacity=".13"/>
      <path d="M62 24v15M33.5 24.5l-1 14" stroke="#7FB8D6" stroke-width=".7"/>
      <rect x="50" y="28" width="6" height="1.6" rx=".8" fill="#7FB8D6"/><rect x="86" y="28" width="6" height="1.6" rx=".8" fill="#7FB8D6"/>
      <path d="M6.5 27.5h5.5v3.5H6.2z" fill="#FFE08A"/><rect x="109.5" y="26" width="4.5" height="6" rx="1.5" fill="#FF6B6B"/>
      <path d="M6 36h108v2a3 3 0 0 1-3 3H9a3 3 0 0 1-3-3z" fill="#7DBEDD"/>
      <circle cx="30" cy="41" r="9" fill="#0B1824"/><circle cx="30" cy="41" r="5" fill="#9FB3C4"/><circle cx="30" cy="41" r="1.8" fill="#0B1824"/>
      <circle cx="92" cy="41" r="9" fill="#0B1824"/><circle cx="92" cy="41" r="5" fill="#9FB3C4"/><circle cx="92" cy="41" r="1.8" fill="#0B1824"/>
    </g>
    <!-- пена на машине -->
    <g class="suds" fill="#fff" stroke="#D2EEFB" stroke-width="1.5">${suds}</g>

    <!-- керхер (аппарат высокого давления) -->
    <path d="M128 296V248Q128 236 116 236H102" stroke="#2B3440" stroke-width="9" stroke-linecap="round" fill="none"/>
    <rect x="40" y="288" width="98" height="72" rx="16" fill="url(#hgYellow)"/>
    <rect x="48" y="293" width="82" height="10" rx="5" fill="#FFE68A" opacity=".7"/>
    <rect x="54" y="314" width="44" height="24" rx="6" fill="#2B3440"/>
    <rect x="59" y="319" width="20" height="5" rx="2" fill="#5BC4EA"/><rect x="59" y="328" width="30" height="3" rx="1.5" fill="#55636F"/>
    <circle cx="116" cy="326" r="10" fill="#2B3440"/><circle cx="116" cy="326" r="4" fill="#FFC72C"/>
    <rect x="34" y="352" width="110" height="15" rx="7.5" fill="#2B3440"/>
    <circle cx="60" cy="370" r="13" fill="#161D25"/><circle cx="60" cy="370" r="5" fill="#6B7C8C"/>
    <circle cx="120" cy="370" r="13" fill="#161D25"/><circle cx="120" cy="370" r="5" fill="#6B7C8C"/>
    <!-- шланг, пистолет и копьё -->
    <path d="M138 336C168 386 214 370 186 314" stroke="#161D25" stroke-width="7" fill="none" stroke-linecap="round"/>
    <path d="M178 302l13-7 7 18-10 5z" fill="#2B3440"/>
    <path d="M186 298 228 270" stroke="#3A4550" stroke-width="6" stroke-linecap="round"/>
    <path d="M226 271l8-5" stroke="#FFC72C" stroke-width="8" stroke-linecap="round"/>
    <!-- струя воды -->
    <path class="spray" d="M234 266 330 236 340 322Z" fill="url(#hgSpray)"/>
    <g stroke="#E8F8FF" stroke-width="3" stroke-linecap="round" fill="none">
      <path class="jet" d="M236 266 326 244"/><path class="jet" d="M236 267 334 282" style="animation-delay:.15s"/><path class="jet" d="M236 268 336 314" style="animation-delay:.3s"/>
    </g>
    ${drops}
  </svg>`;
}

// Пузыри пены на фоне
function bubbles(count = 14) {
  return `<div class="bubbles">${Array.from({ length: count }, (_, i) => {
    const x = (i * 37 + 7) % 100;
    const s = 10 + ((i * 13) % 34);
    const d = 9 + ((i * 7) % 10);
    const t = -((i * 3.1) % d);
    return `<span style="--x:${x}%;--s:${s}px;--d:${d}s;--t:${t}s"></span>`;
  }).join("")}</div>`;
}

// ===================== Помощники =====================

// Запрос к API. Сам добавляет токен и JSON.
async function api(path, options = {}) {
  options.headers = options.headers || {};
  if (token) options.headers["Authorization"] = "Bearer " + token;
  if (options.json) {
    options.body = JSON.stringify(options.json);
    options.headers["Content-Type"] = "application/json";
  }
  if (options.form) options.body = new URLSearchParams(options.form);

  const res = await fetch(API + path, options);
  if (res.status === 401 && token) {
    logout();
    throw new Error("Войдите заново");
  }
  if (res.status === 204) return null;

  const data = await res.json().catch(() => ({ detail: "Сервер ответил ошибкой — попробуйте ещё раз" }));
  if (!res.ok) {
    // detail — строка (наши ошибки) или список (ошибка валидации 422)
    throw new Error(errorText(data));
    throw new Error(msg);
  }
  return data;
}

function esc(text) {
  return String(text ?? "").replace(/[&<>"']/g, (ch) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[ch]);
}

// 1310 -> "1 310 сом."
function money(n, unit = true) {
  const s = Number(n || 0).toLocaleString("ru-RU", { maximumFractionDigits: 2 });
  return unit ? s + " сом." : s;
}

const pad = (n) => String(n).padStart(2, "0");
const ymd = (d) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const fmtTime = (s) => new Date(s).toLocaleTimeString("ru-RU", { hour: "2-digit", minute: "2-digit" });
const fmtDate = (s) => new Date(s).toLocaleDateString("ru-RU", { day: "numeric", month: "long" });
const fmtDay = (d) => d.toLocaleDateString("ru-RU", { weekday: "long", day: "numeric", month: "long" });
const cap = (s) => s.charAt(0).toUpperCase() + s.slice(1);
const firstName = (name) => name.split(" ")[0];

function cars(n) {
  const a = n % 10, b = n % 100;
  if (a === 1 && b !== 11) return n + " машина";
  if (a >= 2 && a <= 4 && (b < 12 || b > 14)) return n + " машины";
  return n + " машин";
}

// Кружок с буквами имени
const AVA_COLORS = ["#1E9BD7", "#6E4FF0", "#EE8A00", "#10ABA6", "#E5484D", "#12A266", "#0F5E8C", "#D6409F"];
function avatar(name, id, size = 40) {
  const letters = name.split(" ").slice(0, 2).map((p) => p[0] || "").join("").toUpperCase();
  return `<span class="ava" style="--c:${AVA_COLORS[id % AVA_COLORS.length]};width:${size}px;height:${size}px;font-size:${size * 0.38}px">${esc(letters)}</span>`;
}

// Номер машины как настоящий номерной знак
function plate(num) {
  if (!num) return `<span class="plate none">без номера</span>`;
  return `<span class="plate"><i class="plate-flag"><b></b><b></b><b></b></i>${esc(num)}</span>`;
}

function stat(label, value, ic, tone, note = "") {
  return `<div class="stat t-${tone}"><div class="stat-ic">${icon(ic, 20)}</div>
    <small>${label}</small><b>${String(value).replace(" сом.", " <i>сом.</i>")}</b>${note ? `<em>${note}</em>` : ""}</div>`;
}

function empty(title, text) {
  return `<div class="empty"><div class="empty-art">${carSvg("foam")}</div><b>${title}</b>${text}</div>`;
}

const loader = () => `<div class="loader"><span></span></div>`;

function toast(text, type = "ok") {
  const el = document.getElementById("toast");
  el.className = type;
  el.innerHTML = icon(type === "ok" ? "check" : "alert", 18) + esc(text);
  requestAnimationFrame(() => el.classList.add("show"));
  clearTimeout(el._t);
  el._t = setTimeout(() => el.classList.remove("show"), 2600);
}

function openModal(html, wide = false) {
  modal.innerHTML = `<div class="modal-back" onclick="closeModal()"></div>
    <div class="modal-card ${wide ? "wide" : ""}">${html}</div>`;
  modal.classList.add("open");
}

function closeModal() {
  modal.classList.remove("open");
  modal.innerHTML = "";
}

function modalHead(title, sub = "") {
  return `<div class="modal-head"><div><h2>${title}</h2>${sub ? `<p>${sub}</p>` : ""}</div>
    <button class="icon-btn" onclick="closeModal()">${icon("close", 20)}</button></div>`;
}

// Окно «Вы уверены?»
function confirmBox(title, text, okText, action, danger = true) {
  confirmAction = action;
  openModal(`
    <div class="confirm-ic ${danger ? "t-red" : "t-blue"}" style="background:var(--tint);color:var(--tone)">${icon(danger ? "alert" : "check", 26)}</div>
    <h2 style="font-size:22px;margin-bottom:6px">${title}</h2>
    <p class="muted">${text}</p>
    <div class="modal-foot">
      <button class="btn btn-ghost" onclick="closeModal()">Отмена</button>
      <button class="btn ${danger ? "btn-danger" : "btn-primary"}" id="confirmOk" onclick="runConfirm()">${okText}</button>
    </div>`);
}

async function runConfirm() {
  const btn = document.getElementById("confirmOk");
  btn.disabled = true;
  try {
    await confirmAction();
  } catch (e) {
    toast(e.message, "err");
    btn.disabled = false;
  }
}

// ===================== Вход и регистрация =====================

function showAuth() {
  document.body.classList.add("is-auth");
  nav.innerHTML = "";
  topbar.innerHTML = "";
  app.innerHTML = `
    <div class="auth">
      <section class="auth-hero">
        ${bubbles(16)}
        <div class="brand">${logo(40)}<span>Мойка<b>Учёт</b></span></div>
        <div class="hero-text">
          <div class="eyebrow">Учёт для автомоек</div>
          <h1>Тетрадка → <span>сайт</span><br>в телефоне</h1>
          <p>Каждая машина записывается за 2 клика, а в конце дня сайт сам считает, кто сколько заработал.</p>
        </div>
        ${heroScene()}
        <div class="hero-pills">
          <span>${icon("check", 16)} Авторасчёт 40 / 60</span>
          <span>${icon("check", 16)} Авансы и расходы</span>
          <span>${icon("check", 16)} Отчёты за день, неделю, месяц</span>
          <span>${icon("check", 16)} Удобно с телефона</span>
        </div>
      </section>
      <section class="auth-side"><div class="auth-theme">${themeBtn()}</div><div class="auth-card" id="authCard"></div></section>
    </div>`;
  renderAuthForm();
}

// Только вход: мойки и админов создаёт суперадмин, мойщиков — админ мойки
function renderAuthForm() {
  document.getElementById("authCard").innerHTML = `
    <h2>Вход</h2>
    <p>Введите логин и пароль, которые вам выдали.</p>
    <form id="authForm" onsubmit="submitAuth(event)">
      <label class="field"><span>Логин</span>
        <div class="input-ic">${icon("user", 20)}<input class="input" id="loginUser" name="username" required minlength="3" autocomplete="username"
          autocapitalize="none" spellcheck="false"></div></label>
      <label class="field"><span>Пароль</span>
        <div class="input-ic">${icon("lock", 20)}<input class="input" id="loginPass" name="password" type="password" required minlength="4"
          autocomplete="current-password"></div></label>
      <button class="btn btn-primary btn-lg btn-block" id="authBtn">Войти</button>
    </form>
    <p class="auth-note">Нет логина? Обратитесь к администратору вашей мойки.</p>
    <div class="client-entry">
      <p>Вы клиент и хотите помыть машину?</p>
      <button class="btn btn-ghost btn-lg btn-block" onclick="showClientAuth('register')">${icon("car", 20)} Я клиент — записаться на мойку</button>
    </div>`;
}

async function submitAuth(e) {
  e.preventDefault();
  const data = Object.fromEntries(new FormData(e.target));
  const btn = document.getElementById("authBtn");
  btn.disabled = true;
  try {
    const res = await api("/auth/login", { method: "POST", form: { username: data.username.trim(), password: data.password } });
    token = res.access_token;
    localStorage.setItem("token", token);
    await start();
    toast("Добро пожаловать, " + firstName(me.full_name));
  } catch (err) {
    toast(err.message, "err");
    btn.disabled = false;
  }
}

// ===================== Светлая / тёмная тема =====================
// Выбор запоминается в браузере. Тема ставится ещё в index.html, до загрузки страницы, — без мигания.

function isDark() {
  return document.documentElement.dataset.theme === "dark";
}

function themeBtn() {
  return `<button class="icon-btn theme-btn" title="${isDark() ? "Светлый фон" : "Тёмный фон"}" onclick="toggleTheme()">${icon(isDark() ? "sun" : "moon", 20)}</button>`;
}

function toggleTheme() {
  const theme = isDark() ? "light" : "dark";
  document.documentElement.dataset.theme = theme;
  document.querySelector('meta[name="theme-color"]').content = theme === "dark" ? "#0A141D" : "#0F2A3F";
  try { localStorage.setItem("theme", theme); } catch (e) { /* приватный режим — просто не запоминаем */ }
  document.querySelectorAll(".theme-btn").forEach((b) => { b.outerHTML = themeBtn(); });
}

function logout() {
  token = null;
  me = null;
  localStorage.removeItem("token");
  localStorage.removeItem("kind");  // клиент или сотрудник
  closeModal();
  showAuth();
}

// ===================== Меню и переходы =====================
const ADMIN_PAGES = [
  ["shift", "Смена", "drop", "Смена"],
  ["queue", "Очередь и заказы", "clock", "Очередь"],
  ["cash", "Касса и долги", "coins", "Касса"],
  ["reports", "Отчёты", "chart", "Отчёты"],
  ["washers", "Мойщики", "users", "Мойщики"],
  ["finance", "Авансы и расходы", "wallet", "Деньги"],
  ["prices", "Услуги и цены", "tag", "Цены"],
  ["customers", "Клиенты", "user", "Клиенты"],
  ["ai", "ИИ-помощник", "spark", "ИИ"],
];
const WASHER_PAGES = [["me", "Мой заработок", "wallet", "Заработок"]];
const SUPER_PAGES = [["washes", "Мойки", "drop", "Мойки"]];
const CLIENT_PAGES = [["cwashes", "Записаться", "drop", "Мойки"], ["cbookings", "Мои записи", "clock", "Записи"]];
const ROLE_PAGES = { superadmin: SUPER_PAGES, admin: ADMIN_PAGES, washer: WASHER_PAGES, client: CLIENT_PAGES };
const ROLE_NAMES = { superadmin: "Суперадмин", admin: "Админ", washer: "Мойщик", client: "Клиент" };

function renderShell() {
  document.body.classList.remove("is-auth");
  const items = ROLE_PAGES[me.role];
  const place = me.wash ? me.wash.name : me.role === "client" ? "Личный кабинет" : "Все мойки";
  nav.innerHTML = `
    <div class="brand">${logo()}<span>Мойка<b>Учёт</b></span></div>
    <div class="wash-name">${esc(place)}</div>
    <nav class="nav-list">${items.map(([id, label, ic, short]) => `
      <button class="nav-item" data-page="${id}" onclick="go('${id}')">${icon(ic, 22)}
        <span class="label">${label}</span><span class="short">${short}</span></button>`).join("")}
      ${me.role !== "admin" ? `<button class="nav-item nav-out" onclick="askLogout()">${icon("logout", 22)}<span class="label">Выйти</span><span class="short">Выйти</span></button>` : ""}
    </nav>
    <div class="nav-user">${avatar(me.full_name, me.id, 38)}
      <div><b>${esc(me.full_name)}</b><small>${ROLE_NAMES[me.role]} · ${esc(me.username)}</small></div>
      ${themeBtn()}
      <button class="icon-btn" title="Выйти" onclick="askLogout()">${icon("logout", 20)}</button>
    </div>`;
  topbar.innerHTML = `<div class="brand">${logo(30)}<span>Мойка<b>Учёт</b></span></div>
    <div class="top-right"><span class="top-wash">${esc(place)}</span>
    ${themeBtn()}
    <button class="icon-btn" title="Выйти" onclick="askLogout()">${icon("logout", 20)}</button></div>`;
}

const PAGES = {
  shift: renderShift,
  cash: renderCash,
  reports: renderReports,
  washers: renderWashers,
  finance: renderFinance,
  prices: renderPrices,
  me: renderMe,
  washes: renderWashes,
  ai: renderAi,
  queue: () => renderQueue(),        // orders.js
  customers: () => renderCustomers(), // orders.js
  cwashes: () => renderClientWashes(),  // client.js
  cbookings: () => renderMyBookings(),  // client.js
};

async function go(p) {
  page = p;
  if (me.role === "admin") localStorage.setItem("page", p);
  nav.querySelectorAll(".nav-item").forEach((b) => b.classList.toggle("active", b.dataset.page === p));
  window.scrollTo(0, 0);
  app.innerHTML = loader();
  try {
    await PAGES[p]();
  } catch (e) {
    app.innerHTML = `<div class="card">${empty("Что-то пошло не так", esc(e.message))}</div>`;
  }
}

// ===================== Смена (главная админа) =====================

async function renderShift() {
  const [shift, ws, ss] = await Promise.all([api("/shifts/current"), api("/washers"), api("/prices")]);
  washers = ws;
  services = ss;
  const active = ws.filter((w) => w.is_active);
  if (!shift) return renderNoShift(active);

  const [records, rep, cash] = await Promise.all([api("/records"), api("/reports?period=shift"), api("/cash")]);
  if (!active.some((w) => w.id === selWasher)) selWasher = active[0]?.id || null;
  const t = rep.totals;
  const plateValue = document.getElementById("carNumber")?.value || "";

  app.innerHTML = `
    <div class="page-head">
      <div><div class="eyebrow"><span class="live-dot"></span>Смена открыта с ${fmtTime(shift.opened_at)}</div>
        <h1>${cap(fmtDay(new Date()))}</h1></div>
      <div class="head-btns">
        <button class="btn btn-ghost" onclick="voiceOrder()">${icon("mic", 18)} Голосом</button>
        <button class="btn btn-primary" onclick="orderForm()">${icon("plus", 18)} Заказ</button>
        <button class="btn btn-dark" onclick="askCloseShift()">${icon("stop", 18)} Закрыть день</button>
      </div>
    </div>
    <div class="stats">
      ${stat("Машин за смену", t.cars, "car", "blue")}
      ${stat("Выручка", money(t.total), "coins", "navy")}
      ${stat("Мойщикам", money(t.washer_share), "users", "green")}
      ${stat("Админу", money(t.admin_share), "wallet", "yellow")}
    </div>
    <div class="shift-grid">
      <section class="card">
        <div class="card-head"><h2>Записать машину</h2><span class="hint">2 клика</span></div>
        <p class="form-note" style="margin:-8px 0 12px">Несколько услуг, скидка, клиент, очередь — кнопка «Заказ» вверху.</p>
        <div class="step"><b>1</b> Кто моет</div>
        <div class="washer-pick" id="washerPick">${active.map(washerChip).join("") ||
          `<button class="btn btn-ghost" onclick="go('washers')">${icon("plus", 18)} Добавить мойщиков</button>`}</div>
        <div class="step"><b>2</b> Номер машины <small>— для долга обязательно</small></div>
        <input id="carNumber" class="input plate-input" placeholder="1234 AB 01" maxlength="20" autocomplete="off" value="${esc(plateValue)}">
        <div class="step"><b>3</b> Оплата</div>
        <div class="seg pay-seg" id="paySeg">${Object.entries(PAY_NAMES).map(([p, l]) =>
          `<button type="button" class="${p === payMethod ? "on" : ""} pay-${p}" data-pay="${p}" onclick="pickPay('${p}')">${l}</button>`).join("")}</div>
        <div class="step"><b>4</b> Услуга <small>— нажмите, и машина записана</small></div>
        <div class="service-pick">${ss.map(serviceBtn).join("") ||
          `<button class="btn btn-ghost" onclick="go('prices')">${icon("plus", 18)} Добавить услуги</button>`}</div>
      </section>
      <section class="card">
        <div class="card-head"><h2>Мойщики сегодня</h2></div>
        ${washersToday(rep.washers)}
      </section>
    </div>
    ${cash ? `<section class="card">
      <div class="card-head"><h2>${icon("coins", 20)} Касса сейчас</h2>
        <button class="btn btn-ghost" onclick="go('cash')">Подробнее</button></div>
      ${cashLines(cash)}
    </section>` : ""}
    <section class="card">
      <div class="card-head"><h2>Машины за смену <span class="count">${records.length}</span></h2></div>
      ${records.length ? `<div class="rec-list">${records.map((r) => recordRow(r, true)).join("")}</div>`
        : empty("Пока ни одной машины", "Выберите мойщика и услугу — запись появится здесь.")}
    </section>`;
}

function washerChip(w) {
  return `<button class="washer-chip ${w.id === selWasher ? "on" : ""}" data-id="${w.id}" onclick="pickWasher(${w.id})">
    ${avatar(w.full_name, w.id, 36)}<span><b>${esc(firstName(w.full_name))}</b><small>${w.percent}%</small></span></button>`;
}

function pickWasher(id) {
  selWasher = id;
  localStorage.setItem("selWasher", id);
  document.querySelectorAll(".washer-chip").forEach((b) => b.classList.toggle("on", Number(b.dataset.id) === id));
}

function pickPay(p) {
  payMethod = p;
  document.querySelectorAll("#paySeg button").forEach((b) => b.classList.toggle("on", b.dataset.pay === p));
  if (p === "debt") document.getElementById("carNumber")?.focus();
}

// Метка способа оплаты у машины (наличные — без метки)
function payPill(r) {
  if (r.unpaid > 0) return `<span class="pill red">долг ${money(r.unpaid, false)}</span>`;
  if (r.payment === "debt") return `<span class="pill green">долг оплачен</span>`;
  if (r.payment === "transfer") return `<span class="pill blue">перевод</span>`;
  if (r.payment === "qr") return `<span class="pill blue">QR</span>`;
  if (r.payment === "mixed") return `<span class="pill blue">смешанная</span>`;
  return "";
}

function serviceBtn(s) {
  return `<button class="svc kind-${s.kind}" onclick="addRecord(${s.id}, this)">
    <span class="svc-pic">${carSvg(s.kind)}</span>
    <span class="svc-name">${esc(s.name)}</span>
    <span class="svc-price">${money(s.price)}</span></button>`;
}

function washersToday(rows) {
  if (!rows.length) return empty("Нет мойщиков", "Добавьте их на странице «Мойщики».");
  const max = Math.max(...rows.map((r) => r.total), 1);
  return `<div class="wt">${rows.map((r) => `
    <div class="wt-row">${avatar(r.full_name, r.washer_id, 40)}
      <div class="wt-main">
        <div class="wt-top"><b>${esc(r.full_name)}</b><span>${money(r.total)}</span></div>
        <div class="wt-bar"><i style="width:${(r.total / max) * 100}%"></i></div>
        <div class="wt-sub"><span>${cars(r.cars)}</span><span class="g">ему ${money(r.washer_share)}</span></div>
      </div>
    </div>`).join("")}</div>`;
}

function recordRow(r, canDelete) {
  return `<div class="rec">
    <span class="rec-pic kind-${r.service_kind}">${carSvg(r.service_kind)}</span>
    <div class="rec-main"><b>${esc(r.service_name)} ${payPill(r)}</b>
      <small>${icon("clock", 13)} ${fmtTime(r.created_at)} · ${esc(r.washer_name)}${r.order_number ? ` · <a href="#" onclick="openOrder(${r.order_id});return false">№${r.order_number}</a>` : ""}</small></div>
    ${plate(r.car_number)}
    <div class="rec-sum"><b>${money(r.price)}</b><small>${r.percent}% → ${money(r.washer_share)}</small></div>
    ${canDelete ? `<button class="icon-btn danger" title="Удалить" onclick="askDeleteRecord(${r.id})">${icon("trash", 18)}</button>` : ""}
  </div>`;
}

async function addRecord(serviceId, btn) {
  if (!selWasher) return toast("Сначала выберите мойщика", "err");
  const input = document.getElementById("carNumber");
  if (payMethod === "debt" && !input.value.trim()) {
    input.focus();
    return toast("Для долга впишите номер машины", "err");
  }
  btn.classList.add("busy");
  try {
    const r = await api("/records", {
      method: "POST",
      headers: { "Idempotency-Key": newKey() },  // повторная отправка не создаст вторую машину
      json: { washer_id: selWasher, service_id: serviceId, car_number: input.value, payment: payMethod },
    });
    input.value = "";
    payMethod = "cash"; // следующая машина — снова наличными
    const how = r.payment === "cash" ? "" : " · " + PAY_NAMES[r.payment].toLowerCase();
    toast(`Записано: ${r.service_name} · ${firstName(r.washer_name)} · ${money(r.price)}${how}`);
    await renderShift();
  } catch (e) {
    toast(e.message, "err");
    btn.classList.remove("busy");
  }
}

function askDeleteRecord(id) {
  confirmBox("Удалить запись?", "Машина пропадёт из расчёта этой смены.", "Удалить", async () => {
    await api("/records/" + id, { method: "DELETE" });
    closeModal();
    toast("Запись удалена");
    await renderShift();
  });
}

function greeting() {
  const h = new Date().getHours();
  if (h < 12) return "Доброе утро!";
  if (h < 18) return "Добрый день!";
  return "Добрый вечер!";
}

async function renderNoShift(active) {
  const history = await api("/shifts");
  app.innerHTML = `
    <div class="page-head"><div><div class="eyebrow">Смена закрыта</div><h1>${greeting()}</h1></div></div>
    <section class="start-card">
      ${bubbles(10)}
      <div style="position:relative">
        <h2>Начнём рабочий день?</h2>
        <p>Нажмите «Начать день» — и можно записывать машины. Вечером закройте смену, и сайт сам посчитает, кому сколько.</p>
        <button class="btn btn-primary btn-lg" onclick="openShift(this)">${icon("play", 20)} Начать день</button>
        <div class="start-meta">${active.length} мойщиков · ${services.length} услуг в прайсе</div>
      </div>
      <div class="start-art" style="position:relative">${heroScene()}</div>
    </section>
    <section class="card">
      <div class="card-head"><h2>${icon("history", 20)} Последние смены</h2>
        <button class="btn btn-ghost" onclick="go('reports')">Все отчёты</button></div>
      ${shiftList(history.slice(0, 6))}
    </section>`;
}

async function openShift(btn) {
  btn.disabled = true;
  try {
    await api("/shifts/open", { method: "POST" });
    toast("Смена открыта. Хорошего дня!");
    await renderShift();
  } catch (e) {
    toast(e.message, "err");
    btn.disabled = false;
  }
}

// Закрытие дня: админ пересчитывает наличные, сайт сравнивает с расчётом
async function askCloseShift() {
  let cash;
  try {
    cash = await api("/cash");
  } catch (e) {
    return toast(e.message, "err");
  }
  if (!cash) return renderShift();
  openModal(`${modalHead("Закрыть день", "Пересчитайте наличные в кассе и впишите сумму")}
    ${cashLines(cash)}
    <form onsubmit="closeShift(event, ${cash.expected})">
      <label class="field"><span>Сколько наличных в кассе на самом деле?</span>
        <input class="input input-big" id="cashActual" name="cash_actual" type="number" min="0" required
          placeholder="${Math.max(cash.expected, 0)}" oninput="cashDiffHint(${cash.expected})" autofocus></label>
      <div id="cashDiff" class="cash-diff"></div>
      <p class="muted" style="font-size:13px">После закрытия записи нельзя менять — так не будет споров.</p>
      <div class="modal-foot">
        <button type="button" class="btn btn-ghost" onclick="closeModal()">Отмена</button>
        <button class="btn btn-dark" id="closeBtn">${icon("stop", 18)} Закрыть день</button>
      </div>
    </form>`);
}

function diffText(diff) {
  if (diff === 0) return `<span class="cash-ok">${icon("check", 16)} Касса сходится</span>`;
  if (diff < 0) return `<span class="cash-bad">${icon("alert", 16)} Недостача ${money(-diff)}</span>`;
  return `<span class="cash-plus">Излишек ${money(diff)}</span>`;
}

function cashDiffHint(expected) {
  const v = document.getElementById("cashActual").value;
  document.getElementById("cashDiff").innerHTML = v === "" ? "" : diffText(Number(v) - expected);
}

async function closeShift(e) {
  e.preventDefault();
  const btn = document.getElementById("closeBtn");
  btn.disabled = true;
  try {
    const rep = await api("/shifts/close", { method: "POST", json: { cash_actual: Number(e.target.cash_actual.value) } });
    showReport(rep, "Смена закрыта", "Готовый расчёт за " + fmtDate(rep.date_from));
    if (page === "shift") renderShift();
  } catch (err) {
    toast(err.message, "err");
    btn.disabled = false;
  }
}

// Расшифровка кассы: откуда взялась сумма «должно быть»
function cashLines(c) {
  // sign — как сумма влияет на кассу; исправление с минусом переворачивает знак: «− −40» → «+40»
  const line = (label, value, sign = "") => {
    if (!value) return "";
    const shown = value < 0 ? (sign === "−" ? "+" : "−") : sign;
    return `<div class="cash-line"><span>${label}</span><b>${shown}${money(Math.abs(value))}</b></div>`;
  };
  return `<div class="cash-box">
    ${line("Было утром", c.opening_cash)}
    ${line("Наличные за машины", c.cash_sales, "+")}
    ${line("Вернули долги наличными", c.debts_repaid, "+")}
    ${line("Авансы мойщикам", c.advances, "−")}
    ${line("Расходы из кассы", c.expenses, "−")}
    ${line("Инкассация (забрали)", c.collections, "−")}
    <div class="cash-line total"><span>Должно быть в кассе</span><b>${money(c.expected)}</b></div>
    ${c.actual !== null ? `<div class="cash-line"><span>Насчитали</span><b>${money(c.actual)}</b></div>
      <div class="cash-line">${diffText(c.diff)}</div>` : ""}
    ${c.transfer_sales || c.debt_sales ? `<div class="cash-note">Не в кассе: переводом ${money(c.transfer_sales)}, в долг ${money(c.debt_sales)}</div>` : ""}
  </div>`;
}

// ===================== Расчёт: таблица «кому сколько» =====================

function calcTable(rows, t) {
  if (!rows.length) return empty("Нет данных", "За этот период машин не было.");
  return `<div class="tbl-wrap"><table class="tbl">
    <thead><tr><th>Мойщик</th><th class="num">Машины</th><th class="num">Сумма</th>
      <th class="num">Админу</th><th class="num">Мойщику</th><th class="num">Аванс</th><th class="num">К выплате</th></tr></thead>
    <tbody>${rows.map((r) => `<tr>
      <td><span class="who">${avatar(r.full_name, r.washer_id, 30)}${esc(r.full_name)} <span class="pill gray">${r.percent}%</span></span></td>
      <td class="num">${r.cars}</td><td class="num">${money(r.total, false)}</td>
      <td class="num">${money(r.admin_share, false)}</td><td class="num">${money(r.washer_share, false)}</td>
      <td class="num">${r.advances ? "−" + money(r.advances, false) : "—"}</td>
      <td class="num pay ${r.to_pay < 0 ? "neg" : ""}">${money(r.to_pay)}</td></tr>`).join("")}
    </tbody>
    <tfoot><tr><td>Итого</td><td class="num">${t.cars}</td><td class="num">${money(t.total, false)}</td>
      <td class="num">${money(t.admin_share, false)}</td><td class="num">${money(t.washer_share, false)}</td>
      <td class="num">${t.advances ? "−" + money(t.advances, false) : "—"}</td>
      <td class="num">${money(t.washer_share - t.advances)}</td></tr></tfoot>
  </table></div>`;
}

function showReport(rep, title, sub) {
  const t = rep.totals;
  openModal(`${modalHead(title, sub)}
    <div class="stats" style="margin-bottom:18px">
      ${stat("Машин", t.cars, "car", "blue")}
      ${stat("Выручка", money(t.total), "coins", "navy")}
      ${stat("Мойщикам", money(t.washer_share), "users", "green")}
      ${stat("Админу", money(t.admin_share), "wallet", "yellow")}
    </div>
    ${calcTable(rep.washers, t)}
    ${rep.cash ? `<h3 class="sub-head">${icon("coins", 18)} Касса</h3>${cashLines(rep.cash)}` : ""}
    <div class="modal-foot"><button class="btn btn-primary" onclick="closeModal()">Готово</button></div>`, true);
}

// Итог сверки кассы у закрытой смены
function cashPill(s) {
  if (s.cash_actual === null || s.cash_expected === null) return "";
  const diff = s.cash_actual - s.cash_expected;
  if (diff === 0) return `<span class="pill green">касса ✓</span>`;
  if (diff < 0) return `<span class="pill red">недостача ${money(-diff, false)}</span>`;
  return `<span class="pill blue">излишек ${money(diff, false)}</span>`;
}

function shiftList(items) {
  if (!items.length) return empty("Смен ещё не было", "Нажмите «Начать день», чтобы открыть первую смену.");
  return `<div class="shift-list">${items.map((s) => {
    const d = new Date(s.opened_at);
    return `<button class="shift-row" onclick="openShiftReport(${s.id})">
      <span class="shift-date"><span><b>${d.getDate()}</b><small>${d.toLocaleDateString("ru-RU", { month: "short" }).replace(".", "")}</small></span></span>
      <span class="grow"><b>${cap(d.toLocaleDateString("ru-RU", { weekday: "long" }))}</b>
        <small>${fmtTime(s.opened_at)} – ${s.closed_at ? fmtTime(s.closed_at) : "сейчас"} · ${cars(s.cars)}${s.closed_by_name ? " · " + esc(firstName(s.closed_by_name)) : ""}</small></span>
      ${s.closed_at ? cashPill(s) : `<span class="pill green">открыта</span>`}
      <span class="sum">${money(s.total)}</span>
    </button>`;
  }).join("")}</div>`;
}

async function openShiftReport(id) {
  try {
    const rep = await api(`/reports?period=shift&shift_id=${id}`);
    showReport(rep, "Расчёт за смену", cap(fmtDay(new Date(rep.date_from))));
  } catch (e) {
    toast(e.message, "err");
  }
}

// ===================== Отчёты =====================

async function renderReports() {
  const [rep, history] = await Promise.all([api("/reports?period=" + reportPeriod), api("/shifts")]);
  const t = rep.totals;
  const end = new Date(new Date(rep.date_to).getTime() - 1);
  const range = reportPeriod === "day" ? cap(fmtDay(end)) : `${fmtDate(rep.date_from)} — ${fmtDate(end)}`;
  const seg = [["day", "День"], ["week", "Неделя"], ["month", "Месяц"]]
    .map(([p, l]) => `<button class="${p === reportPeriod ? "on" : ""}" onclick="setPeriod('${p}')">${l}</button>`).join("");

  app.innerHTML = `
    <div class="page-head">
      <div><div class="eyebrow">Отчёты</div><h1>Сайт считает сам</h1><p>${range}</p></div>
      <div class="seg">${seg}</div>
    </div>
    <div class="stats six">
      ${stat("Машин", t.cars, "car", "blue")}
      ${stat("Выручка", money(t.total), "coins", "navy")}
      ${stat("Мойщикам", money(t.washer_share), "users", "green")}
      ${stat("Админу", money(t.admin_share), "wallet", "yellow")}
      ${stat("Расходы", money(t.expenses), "receipt", "red")}
      ${stat("Чистая прибыль", money(t.profit), "chart", t.profit >= 0 ? "green" : "red", "доля админа − расходы")}
    </div>
    <div class="stats">
      ${stat("Наличными", money(t.paid_cash), "coins", "green")}
      ${stat("Переводом", money(t.paid_transfer), "phone", "blue")}
      ${stat("По QR", money(t.paid_qr || 0), "tag", "purple")}
      ${stat("Ещё должны", money(t.paid_debt), "alert", "red", "долги — на странице «Касса»")}
    </div>
    ${reportPeriod === "day" ? "" : `<section class="card"><div class="card-head"><h2>Выручка по дням</h2></div>${dayBars(rep)}</section>`}
    <section class="card"><div class="card-head"><h2>Кому сколько</h2>
      <span class="hint">Авансы уже вычтены</span></div>${calcTable(rep.washers, t)}</section>
    <div class="grid-2">
      <section class="card"><div class="card-head"><h2>По услугам</h2></div>${serviceRows(rep.services)}</section>
      <section class="card"><div class="card-head"><h2>${icon("history", 20)} История смен</h2></div>${shiftList(history.slice(0, 8))}</section>
    </div>`;
}

function setPeriod(p) {
  reportPeriod = p;
  renderReports().catch((e) => toast(e.message, "err"));
}

function dayBars(rep) {
  const totals = Object.fromEntries(rep.days.map((d) => [d.day, d]));
  const days = [];
  const today = ymd(new Date());
  for (let d = new Date(rep.date_from); d < new Date(rep.date_to); d.setDate(d.getDate() + 1)) {
    const key = ymd(d);
    days.push({ key, date: new Date(d), total: totals[key]?.total || 0, cars: totals[key]?.cars || 0 });
  }
  const max = Math.max(...days.map((d) => d.total), 1);
  const many = days.length > 10;
  return `<div class="bars ${many ? "many" : ""}">${days.map((d) => `
    <div class="bar-col" title="${fmtDate(d.date)}: ${cars(d.cars)}, ${money(d.total)}">
      <span class="bar-val">${d.total ? money(d.total, false) : ""}</span>
      <div class="bar ${d.key === today ? "today" : ""} ${d.total ? "" : "zero"}" style="height:${(d.total / max) * 100}%"></div>
      <span class="bar-label">${many ? d.date.getDate() : d.date.toLocaleDateString("ru-RU", { weekday: "short" })}</span>
    </div>`).join("")}</div>`;
}

function serviceRows(rows) {
  if (!rows.length) return empty("Нет данных", "За этот период машин не было.");
  const max = Math.max(...rows.map((r) => r.total), 1);
  return `<div class="svc-rows">${rows.map((r) => `
    <div class="svc-row"><span class="rec-pic kind-${r.kind}">${carSvg(r.kind)}</span>
      <div class="wt-main">
        <div class="wt-top"><b>${esc(r.name)}</b><span>${money(r.total)}</span></div>
        <div class="wt-bar"><i style="width:${(r.total / max) * 100}%"></i></div>
        <div class="wt-sub"><span>${cars(r.cars)}</span></div>
      </div></div>`).join("")}</div>`;
}

// ===================== Мойщики =====================

async function renderWashers() {
  const [ws, rep] = await Promise.all([api("/washers"), api("/reports?period=month")]);
  washers = ws;
  const month = Object.fromEntries(rep.washers.map((r) => [r.washer_id, r]));
  app.innerHTML = `
    <div class="page-head">
      <div><div class="eyebrow">Команда</div><h1>Мойщики</h1><p>У каждого свой логин и свой процент. Цифры — за этот месяц.</p></div>
      <button class="btn btn-primary" onclick="washerModal()">${icon("plus", 18)} Добавить мойщика</button>
    </div>
    <div class="w-grid">
      ${ws.map((w) => washerCard(w, month[w.id])).join("")}
      <button class="add-tile" onclick="washerModal()"><span class="plus">${icon("plus", 26)}</span>Новый мойщик</button>
    </div>`;
}

function washerCard(w, m) {
  m = m || { cars: 0, washer_share: 0, advances: 0, to_pay: 0 };
  return `<div class="w-card ${w.is_active ? "" : "off"}">
    <div class="w-top">${avatar(w.full_name, w.id, 54)}
      <div><b>${esc(w.full_name)}</b><small>логин: ${esc(w.username)}</small></div>
      <span class="pill ${w.is_active ? "green" : "gray"}">${w.is_active ? "работает" : "отключён"}</span>
    </div>
    <div class="split"><span style="width:${Math.max(w.percent, 22)}%">Мойщик ${w.percent}%</span><span>Админ ${100 - w.percent}%</span></div>
    <div class="w-nums">
      <div><small>Машин</small><b>${m.cars}</b></div>
      <div><small>Заработал</small><b>${money(m.washer_share)}</b></div>
      <div><small>Авансы</small><b>${money(m.advances)}</b></div>
      <div class="pay"><small>К выплате</small><b>${money(m.to_pay)}</b></div>
    </div>
    <div class="w-foot">
      ${w.phone ? `<a href="tel:${esc(w.phone.replace(/\s/g, ""))}">${icon("phone", 15)} ${esc(w.phone)}</a>` : `<span></span>`}
      <button class="btn btn-ghost" onclick="washerModal(${w.id})">${icon("edit", 16)} Изменить</button>
    </div>
  </div>`;
}

function washerModal(id) {
  const w = washers.find((x) => x.id === id);
  const p = w ? w.percent : 60;
  openModal(`${modalHead(w ? "Изменить мойщика" : "Новый мойщик", w ? "Логин: " + esc(w.username) : "Мойщик будет входить по этому логину с телефона")}
    <form onsubmit="saveWasher(event, ${id || 0})">
      <label class="field"><span>Имя и фамилия</span><input class="input" name="full_name" required minlength="2" value="${esc(w?.full_name || "")}" placeholder="Фаридун Саидов"></label>
      ${w ? "" : `<div class="row">
        <label class="field"><span>Логин</span><input class="input" name="username" required minlength="3" pattern="[a-zA-Z0-9_.]+" placeholder="faridun"></label>
        <label class="field"><span>Пароль</span><input class="input" name="password" required minlength="4" placeholder="минимум 4"></label></div>`}
      <label class="field"><span>Телефон</span><input class="input" name="phone" value="${esc(w?.phone || "")}" placeholder="+992 90 000 00 00"></label>
      <label class="field"><span>Доля мойщика</span>
        <input type="range" name="percent" min="0" max="100" step="5" value="${p}" oninput="percentLabels(this)">
        <div class="range-labels"><span class="a" id="pW">Мойщику ${p}%</span><span id="pA">Админу ${100 - p}%</span></div></label>
      ${w ? `<label class="field"><span>Новый пароль</span><input class="input" name="password" minlength="4" placeholder="оставьте пустым, если не меняете"></label>
        <label class="switch">Работает на мойке <input type="checkbox" name="is_active" ${w.is_active ? "checked" : ""}></label>` : ""}
      <div class="modal-foot"><button type="button" class="btn btn-ghost" onclick="closeModal()">Отмена</button>
        <button class="btn btn-primary">${w ? "Сохранить" : "Добавить"}</button></div>
    </form>`);
}

function percentLabels(input) {
  document.getElementById("pW").textContent = `Мойщику ${input.value}%`;
  document.getElementById("pA").textContent = `Админу ${100 - input.value}%`;
}

async function saveWasher(e, id) {
  e.preventDefault();
  const f = e.target;
  const data = {
    full_name: f.full_name.value.trim(),
    phone: f.phone.value.trim(),
    percent: Number(f.percent.value),
  };
  if (f.password.value) data.password = f.password.value;
  try {
    if (id) {
      data.is_active = f.is_active.checked;
      await api("/washers/" + id, { method: "PATCH", json: data });
      toast("Сохранено");
    } else {
      data.username = f.username.value.trim();
      await api("/washers", { method: "POST", json: data });
      toast("Мойщик добавлен. Логин: " + data.username);
    }
    closeModal();
    await renderWashers();
  } catch (err) {
    toast(err.message, "err");
  }
}

// Текст ошибки от сервера: наши ошибки — строка, ошибки проверки (422) — список
function errorText(data) {
  if (typeof data.detail === "string") return data.detail;
  const first = Array.isArray(data.detail) ? data.detail[0] : null;
  if (!first) return "Ошибка — попробуйте ещё раз";
  if (first.msg && first.msg.startsWith("Value error, ")) return first.msg.slice("Value error, ".length);
  return "Проверьте поле: " + first.loc.at(-1);
}

// Случайный ключ запроса (Idempotency-Key)
function newKey() {
  if (window.crypto && crypto.randomUUID) return crypto.randomUUID();
  return Date.now().toString(36) + Math.random().toString(36).slice(2);
}

function askLogout() {
  openModal(`${modalHead("Выйти?")}
    <p class="muted">«Выйти везде» — если потеряли телефон или кто-то знает ваш пароль: сайт закроется на всех устройствах.</p>
    <div class="modal-foot">
      <button class="btn btn-ghost" onclick="logoutEverywhere()">Выйти везде</button>
      <button class="btn btn-primary" onclick="logout()">Выйти</button>
    </div>`);
}

async function logoutEverywhere() {
  try {
    await api("/auth/logout-all", { method: "POST" });
  } catch (e) { /* токен уже недействителен — всё равно выходим */ }
  logout();
  toast("Вы вышли на всех устройствах");
}

function journalRow(e) {
  const bad = ["record_deleted", "advance_deleted", "expense_deleted", "collection_deleted", "service_deleted"].includes(e.kind);
  return `<div class="fin-row">
    <div class="grow"><b>${esc(e.label)}${bad ? ` <span class="pill red">удаление</span>` : ""}</b>
      <small>${fmtDate(e.created_at)}, ${fmtTime(e.created_at)} · ${esc(e.user_name)}${e.details ? " · " + esc(e.details) : ""}</small></div>
    ${e.amount ? `<span class="amt">${money(e.amount)}</span>` : ""}
  </div>`;
}

// ===================== Касса и долги =====================

async function renderCash() {
  const [cash, debts, cols, history] = await Promise.all([
    api("/cash"), api("/cash/debts"), api("/cash/collections"), api("/shifts"),
  ]);
  const journal = await api("/audit?days=14");
  const debtSum = debts.reduce((s, d) => s + d.balance, 0);
  const closed = history.filter((s) => s.closed_at && s.cash_actual !== null);
  const shortage = closed.reduce((s, x) => s + Math.min(x.cash_actual - x.cash_expected, 0), 0);

  app.innerHTML = `
    <div class="page-head"><div><div class="eyebrow">Деньги</div><h1>Касса и долги</h1>
      <p>Сайт считает, сколько наличных должно быть в кассе. Вечером сверьте с тем, что есть на самом деле.</p></div></div>
    <div class="stats">
      ${stat("Должно быть в кассе", cash ? money(cash.expected) : "—", "coins", "green", cash ? "прямо сейчас" : "смена закрыта")}
      ${stat("Долги клиентов", money(debtSum), "alert", debtSum ? "red" : "gray", cars(debts.length) + " в долг")}
      ${stat("Инкассация за смену", cash ? money(cash.collections) : "—", "wallet", "purple")}
      ${stat("Недостачи", money(-shortage), "receipt", shortage ? "red" : "green", "за последние " + history.length + " смен")}
    </div>
    <div class="grid-2">
      <section class="card">
        <div class="card-head"><h2>Касса смены</h2></div>
        ${cash ? cashLines(cash) : empty("Смена закрыта", "Начните день на странице «Смена», чтобы работать с кассой.")}
        ${cash ? `<h3 class="sub-head">Инкассация</h3>
        <form onsubmit="addCollection(event)">
          <div class="row">
            <label class="field"><span>Сколько забрали</span><input class="input" name="amount" type="number" min="1" required placeholder="1000"></label>
            <label class="field"><span>Кто / зачем</span><input class="input" name="note" maxlength="200" placeholder="Забрал хозяин"></label>
          </div>
          <button class="btn btn-primary btn-block">${icon("plus", 18)} Записать инкассацию</button>
        </form>` : ""}
        <div class="fin-list">${cols.map((c) => `
          <div class="fin-row"><span class="fin-ic">${icon("wallet", 20)}</span>
            <div class="grow"><b>${c.note ? esc(c.note) : "Инкассация"}</b>
              <small>${fmtDate(c.created_at)}, ${fmtTime(c.created_at)} · ${esc(c.created_by_name)}</small></div>
            <span class="amt minus">−${money(c.amount)}</span>
            ${cash && c.shift_id === cash.shift_id ? `<button class="icon-btn danger" onclick="askDeleteCollection(${c.id})">${icon("trash", 17)}</button>` : ""}
          </div>`).join("") || (cash ? empty("Инкассаций не было", "") : "")}</div>
      </section>
      <section class="card">
        <div class="card-head"><h2>Кто должен</h2>${debtSum ? `<span class="hint">${money(debtSum)}</span>` : ""}</div>
        ${debts.length ? `<div class="fin-list">${debts.map(debtRow).join("")}</div>`
          : empty("Долгов нет", "Если клиент не заплатил, выберите «В долг» при записи машины.")}
      </section>
    </div>
    <section class="card">
      <div class="card-head"><h2>${icon("history", 20)} Сверки кассы по сменам</h2></div>
      ${shiftList(history.slice(0, 10))}
    </section>
    <section class="card">
      <div class="card-head"><h2>${icon("receipt", 20)} Журнал действий</h2><span class="hint">14 дней · изменить нельзя</span></div>
      ${journal.length ? `<div class="fin-list">${journal.slice(0, 60).map(journalRow).join("")}</div>`
        : empty("Пока пусто", "Здесь видно, кто удалял машины, выдавал авансы, менял цены и закрывал смены.")}
    </section>`;
}

// Долг = заказ, оплаченный не полностью
function debtRow(d) {
  const days = Math.floor((Date.now() - new Date(d.created_at)) / 86400000);
  const what = d.items.filter((i) => !i.is_cancelled).map((i) => i.service_name).join(", ");
  return `<div class="fin-row debt-row">
    <div class="grow">${plate(d.car_number)}
      <small><a href="#" onclick="openOrder(${d.id});return false">№${d.number}</a> · ${esc(what)} · ${fmtDate(d.created_at)}${days > 0 ? ` · <span class="late">${days} дн. назад</span>` : ""}${d.customer_name ? " · " + esc(d.customer_name) : ""}${d.paid ? ` · оплачено ${money(d.paid)}` : ""}</small></div>
    <span class="amt minus">${money(d.balance)}</span>
    <div class="debt-btns">
      <button class="btn btn-ghost btn-sm" onclick="askPayDebt(${d.id}, 'cash', ${d.balance})">Наличными</button>
      <button class="btn btn-ghost btn-sm" onclick="askPayDebt(${d.id}, 'transfer', ${d.balance})">Переводом</button>
      <button class="btn btn-ghost btn-sm" onclick="askPayDebt(${d.id}, 'qr', ${d.balance})">QR</button>
    </div>
  </div>`;
}

function askPayDebt(id, method, price) {
  const how = { cash: "наличными (деньги попадут в кассу)", transfer: "переводом", qr: "по QR" }[method];
  confirmBox("Долг оплачен?", `Клиент вернул ${money(price)} ${how}.`, "Да, оплатил", async () => {
    await api(`/cash/debts/${id}/pay`, { method: "POST", json: { method } });
    closeModal();
    toast("Долг закрыт");
    await renderCash();
  }, false);
}

async function addCollection(e) {
  e.preventDefault();
  const f = e.target;
  try {
    await api("/cash/collections", { method: "POST", json: { amount: Number(f.amount.value), note: f.note.value.trim() } });
    toast("Инкассация записана");
    await renderCash();
  } catch (err) {
    toast(err.message, "err");
  }
}

function askDeleteCollection(id) {
  confirmBox("Удалить инкассацию?", "Сумма вернётся в расчёт кассы.", "Удалить", async () => {
    await api("/cash/collections/" + id, { method: "DELETE" });
    closeModal();
    toast("Удалено");
    await renderCash();
  });
}

// ===================== ИИ-помощник =====================

let aiChat = [];  // переписка с ИИ: [{ role: "user" | "assistant", text }]
const AI_HINTS = [
  "Сколько заработал каждый мойщик в этом месяце?",
  "Какой день недели самый прибыльный?",
  "Кто больше всех должен?",
  "Были ли недостачи на этой неделе?",
];
const RISK = {
  high: ["red", "Высокий риск"],
  medium: ["yellow", "Обратите внимание"],
  low: ["green", "Всё спокойно"],
  error: ["gray", "Ошибка проверки"],
};

async function renderAi() {
  const [st, reviews, history] = await Promise.all([api("/ai/status"), api("/ai/reviews"), api("/shifts")]);
  const last = history.find((s) => s.closed_at);
  const shifts = Object.fromEntries(history.map((s) => [s.id, s]));
  const off = st.enabled ? "" : "disabled";

  app.innerHTML = `
    <div class="page-head"><div><div class="eyebrow">ИИ-помощник</div><h1>Умный контроль</h1>
      <p>ИИ проверяет каждую закрытую смену и отвечает на вопросы о мойке. Цифры считает сайт — ИИ только объясняет их.</p></div></div>
    ${st.enabled ? "" : `<section class="card ai-off">${icon("alert", 22)}<div><b>ИИ не подключён</b>
      <p>Впишите ключ Groq в файл <code>.env</code>: <code>GROQ_API_KEY=...</code> и перезапустите сервер. Остальной сайт работает как обычно.</p></div></section>`}
    <div class="grid-2">
      <section class="card">
        <div class="card-head"><h2>${icon("spark", 20)} Спросите о мойке</h2>
          ${aiChat.length ? `<button class="btn btn-ghost btn-sm" onclick="aiChat=[];renderAi()">Очистить</button>` : ""}</div>
        <div class="chat" id="chat">${chatHtml()}</div>
        <div class="quick">${AI_HINTS.map((h, i) => `<button type="button" onclick="aiHint(${i})" ${off}>${h}</button>`).join("")}</div>
        <form class="chat-form" onsubmit="askAi(event)">
          <input class="input" id="aiQ" maxlength="500" autocomplete="off" placeholder="Спросите что угодно о мойке…" ${off}>
          <button class="btn btn-primary" id="aiBtn" ${off}>${icon("spark", 18)}</button>
        </form>
      </section>
      <section class="card">
        <div class="card-head"><h2>Проверка смен</h2>
          ${last ? `<button class="btn btn-ghost btn-sm" onclick="reviewShift(${last.id}, this)" ${off}>Проверить последнюю</button>` : ""}</div>
        ${reviews.length ? reviews.map((r) => reviewCard(r, shifts[r.shift_id])).join("")
          : empty("Проверок пока нет", "После «Закрыть день» ИИ сам проверит смену — вывод появится здесь.")}
      </section>
    </div>`;
  scrollChat();
}

function reviewCard(r, shift) {
  const [tone, label] = RISK[r.risk] || RISK.medium;
  const when = shift ? cap(fmtDay(new Date(shift.opened_at))) : fmtDate(r.created_at);
  return `<div class="review t-${tone === "gray" ? "gray" : tone}">
    <div class="review-head"><b>${when}</b><span class="pill ${tone}">${label}</span></div>
    <div class="review-text">${esc(r.text).replace(/\n/g, "<br>")}</div>
    <small>проверено ${fmtDate(r.created_at)}, ${fmtTime(r.created_at)}</small>
  </div>`;
}

function chatHtml(thinking = false) {
  const intro = `<div class="msg assistant">Здравствуйте! Я знаю всё о работе вашей мойки: машины, мойщиков, кассу, долги и смены. Спросите обычными словами.</div>`;
  return intro + aiChat.map((m) => `<div class="msg ${m.role}">${esc(m.text).replace(/\n/g, "<br>")}</div>`).join("")
    + (thinking ? `<div class="msg assistant thinking"><span></span><span></span><span></span></div>` : "");
}

function scrollChat() {
  const el = document.getElementById("chat");
  if (el) el.scrollTop = el.scrollHeight;
}

function aiHint(i) {
  document.getElementById("aiQ").value = AI_HINTS[i];
  document.querySelector(".chat-form").requestSubmit();
}

async function askAi(e) {
  e.preventDefault();
  const input = document.getElementById("aiQ");
  const btn = document.getElementById("aiBtn");
  const question = input.value.trim();
  if (question.length < 2) return;
  const history = aiChat.slice(-20);
  aiChat.push({ role: "user", text: question });
  input.value = "";
  btn.disabled = true;
  document.getElementById("chat").innerHTML = chatHtml(true);
  scrollChat();
  try {
    const res = await api("/ai/ask", { method: "POST", json: { question, history } });
    aiChat.push({ role: "assistant", text: res.answer });
  } catch (err) {
    aiChat.pop();  // вопрос без ответа убираем, текст возвращаем в поле
    input.value = question;
    toast(err.message, "err");
  }
  btn.disabled = false;
  const chat = document.getElementById("chat");
  if (chat) { chat.innerHTML = chatHtml(); scrollChat(); }
}

async function reviewShift(id, btn) {
  btn.disabled = true;
  btn.textContent = "ИИ проверяет…";
  try {
    await api(`/ai/reviews/${id}`, { method: "POST" });
    toast("Проверка готова");
  } catch (err) {
    toast(err.message, "err");
  }
  await renderAi();
}

// ===================== Авансы и расходы =====================

async function renderFinance() {
  const [adv, exp, ws, rep] = await Promise.all([
    api("/advances"), api("/expenses"), api("/washers"), api("/reports?period=month"),
  ]);
  washers = ws;
  const active = ws.filter((w) => w.is_active);
  app.innerHTML = `
    <div class="page-head"><div><div class="eyebrow">Деньги</div><h1>Авансы и расходы</h1>
      <p>Аванс сам вычитается из зарплаты мойщика, расходы — из прибыли мойки.</p></div></div>
    <div class="stats">
      ${stat("Авансы за месяц", money(rep.totals.advances), "users", "purple")}
      ${stat("Расходы за месяц", money(rep.totals.expenses), "receipt", "red")}
      ${stat("Доля админа", money(rep.totals.admin_share), "wallet", "yellow")}
      ${stat("Чистая прибыль", money(rep.totals.profit), "chart", rep.totals.profit >= 0 ? "green" : "red")}
    </div>
    <div class="grid-2">
      <section class="card">
        <div class="card-head"><h2>Авансы</h2><span class="hint">«Взял 100 вперёд»</span></div>
        <form onsubmit="addAdvance(event)">
          <label class="field"><span>Кто взял</span><select class="input" name="washer_id" required>
            ${active.map((w) => `<option value="${w.id}">${esc(w.full_name)}</option>`).join("")}</select></label>
          <div class="row">
            <label class="field"><span>Сумма</span><input class="input" name="amount" type="number" required placeholder="100"></label>
            <label class="field"><span>Комментарий</span><input class="input" name="note" maxlength="200" placeholder="На обед"></label>
          </div>
          <button class="btn btn-primary btn-block">${icon("plus", 18)} Записать аванс</button>
          <p class="form-note">Ошибка в закрытой смене? Запишите сумму с минусом и причину — удалить уже нельзя.</p>
        </form>
        <div class="fin-list">${adv.map((a) => `
          <div class="fin-row">${avatar(a.washer_name, a.washer_id, 40)}
            <div class="grow"><b>${esc(a.washer_name)}</b><small>${fmtDate(a.created_at)}, ${fmtTime(a.created_at)}${a.note ? " · " + esc(a.note) : ""}</small></div>
            <span class="amt ${a.amount > 0 ? "minus" : ""}">${a.amount > 0 ? "−" + money(a.amount) : "+" + money(-a.amount)}</span>
            <button class="icon-btn danger" onclick="askDelete('advances', ${a.id}, 'аванс')">${icon("trash", 17)}</button>
          </div>`).join("") || empty("Авансов нет", "")}</div>
      </section>
      <section class="card">
        <div class="card-head"><h2>Расходы мойки</h2></div>
        <form onsubmit="addExpense(event)" id="expForm">
          <div class="quick">${["Химия (шампунь, воск)", "Вода", "Свет", "Аренда", "Ремонт керхера", "Тряпки и губки"]
            .map((q) => `<button type="button" onclick="document.getElementById('expTitle').value='${q}'">${q}</button>`).join("")}</div>
          <div class="row">
            <label class="field"><span>На что</span><input class="input" id="expTitle" name="title" required minlength="2" placeholder="Химия"></label>
            <label class="field" style="max-width:150px"><span>Сумма</span><input class="input" name="amount" type="number" required placeholder="300"></label>
          </div>
          <label class="check"><input type="checkbox" name="from_cash" checked> Оплачено наличными из кассы</label>
          <button class="btn btn-dark btn-block">${icon("plus", 18)} Записать расход</button>
        </form>
        <div class="fin-list">${exp.map((x) => `
          <div class="fin-row"><span class="fin-ic">${icon("receipt", 20)}</span>
            <div class="grow"><b>${esc(x.title)}</b><small>${fmtDate(x.created_at)}, ${fmtTime(x.created_at)}${x.from_cash ? "" : " · не из кассы"}</small></div>
            <span class="amt">${money(x.amount)}</span>
            <button class="icon-btn danger" onclick="askDelete('expenses', ${x.id}, 'расход')">${icon("trash", 17)}</button>
          </div>`).join("") || empty("Расходов нет", "")}</div>
      </section>
    </div>`;
}

async function addAdvance(e) {
  e.preventDefault();
  const f = e.target;
  try {
    await api("/advances", { method: "POST", json: { washer_id: Number(f.washer_id.value), amount: Number(f.amount.value), note: f.note.value } });
    toast("Аванс записан");
    await renderFinance();
  } catch (err) {
    toast(err.message, "err");
  }
}

async function addExpense(e) {
  e.preventDefault();
  const f = e.target;
  try {
    await api("/expenses", { method: "POST", json: { title: f.title.value.trim(), amount: Number(f.amount.value), from_cash: f.from_cash.checked } });
    toast("Расход записан");
    await renderFinance();
  } catch (err) {
    toast(err.message, "err");
  }
}

function askDelete(kind, id, what) {
  confirmBox(`Удалить ${what}?`, "Сумма пропадёт из отчётов.", "Удалить", async () => {
    await api(`/${kind}/${id}`, { method: "DELETE" });
    closeModal();
    toast("Удалено");
    await renderFinance();
  });
}

// ===================== Услуги и цены =====================

async function renderPrices() {
  services = await api("/prices");
  app.innerHTML = `
    <div class="page-head">
      <div><div class="eyebrow">Прайс</div><h1>Услуги и цены</h1><p>Когда записываете машину, цена подставляется сама.</p></div>
      <button class="btn btn-primary" onclick="serviceModal()">${icon("plus", 18)} Новая услуга</button>
    </div>
    <div class="p-grid">
      ${services.map((s) => `
        <button class="p-card kind-${s.kind}" onclick="serviceModal(${s.id})">
          <div class="p-pic">${carSvg(s.kind)}</div>
          <div class="p-body"><div><b>${esc(s.name)}</b><span class="edit">${icon("edit", 13)} изменить</span></div>
            <span class="price">${money(s.price, false)} <small>сом.</small></span></div>
        </button>`).join("")}
      <button class="add-tile" style="min-height:200px" onclick="serviceModal()"><span class="plus">${icon("plus", 26)}</span>Добавить услугу</button>
    </div>`;
}

function serviceModal(id) {
  const s = services.find((x) => x.id === id);
  const kind = s?.kind || "sedan";
  openModal(`${modalHead(s ? "Изменить услугу" : "Новая услуга", "Старые записи не изменятся — у них сохранена старая цена")}
    <form onsubmit="saveService(event, ${id || 0})">
      <label class="field"><span>Название</span><input class="input" name="name" required minlength="2" value="${esc(s?.name || "")}" placeholder="Легковая"></label>
      <label class="field"><span>Цена, сомони</span><input class="input" name="price" type="number" min="1" required value="${s?.price || ""}" placeholder="50"></label>
      <div class="field"><span>Картинка</span><div class="kind-pick">${KINDS.map(([k, l]) => `
        <button type="button" class="kind-opt kind-${k} ${k === kind ? "on" : ""}" data-kind="${k}" onclick="pickKind(this)">
          <span class="svc-pic" style="color:var(--kc)">${carSvg(k)}</span>${l}</button>`).join("")}</div></div>
      <div class="modal-foot">
        ${s ? `<button type="button" class="btn btn-soft-danger" onclick="deleteService(${s.id})">${icon("trash", 17)} Удалить</button>` : `<button type="button" class="btn btn-ghost" onclick="closeModal()">Отмена</button>`}
        <button class="btn btn-primary">${s ? "Сохранить" : "Добавить"}</button>
      </div>
    </form>`);
}

function pickKind(btn) {
  document.querySelectorAll(".kind-opt").forEach((b) => b.classList.toggle("on", b === btn));
}

async function saveService(e, id) {
  e.preventDefault();
  const f = e.target;
  const data = {
    name: f.name.value.trim(),
    price: Number(f.price.value),
    kind: document.querySelector(".kind-opt.on").dataset.kind,
  };
  try {
    if (id) await api("/prices/" + id, { method: "PATCH", json: data });
    else await api("/prices", { method: "POST", json: data });
    closeModal();
    toast("Сохранено");
    await renderPrices();
  } catch (err) {
    toast(err.message, "err");
  }
}

function deleteService(id) {
  confirmBox("Удалить услугу?", "Она пропадёт из прайса. Старые записи и отчёты останутся.", "Удалить", async () => {
    await api("/prices/" + id, { method: "DELETE" });
    closeModal();
    toast("Услуга удалена");
    await renderPrices();
  });
}

// ===================== Мойщик: мой заработок =====================

async function renderMe() {
  const st = await api("/reports/me");
  app.innerHTML = `
    <section class="me-hero">
      ${bubbles(10)}
      <div class="me-car">${carSvg("suv")}</div>
      <span class="pill ${st.shift_open ? "green" : "gray"}">${st.shift_open ? `<span class="live-dot"></span> Смена открыта` : "Смена закрыта"}</span>
      <h1>Привет, ${esc(firstName(st.full_name))}!</h1>
      <small>Сегодня вы заработали</small>
      <div class="big">${money(st.today.earned, false)} <span>сом.</span></div>
      <small>${cars(st.today.cars)} на ${money(st.today.total)} · ваша доля ${st.percent}%</small>
    </section>
    <div class="stats">
      ${stat("За месяц заработали", money(st.month.earned), "coins", "blue")}
      ${stat("Машин за месяц", st.month.cars, "car", "navy")}
      ${stat("Авансы за месяц", money(st.month_advances), "wallet", "purple")}
      ${stat("К выплате", money(st.month_to_pay), "check", "green", "заработок − авансы")}
    </div>
    <section class="card">
      <div class="card-head"><h2>Мои машины сегодня <span class="count">${st.records.length}</span></h2>
        <button class="btn btn-ghost" onclick="go('me')">Обновить</button></div>
      ${st.records.length ? `<div class="rec-list">${st.records.map((r) => recordRow(r, false)).join("")}</div>`
        : empty("Сегодня машин пока нет", "Как только админ запишет машину, она появится здесь.")}
    </section>`;
}

// ===================== Суперадмин: мойки и их админы =====================
let washList = [];

async function renderWashes() {
  washList = await api("/washes");
  const active = washList.filter((w) => w.is_active);
  const sum = (key) => washList.reduce((s, w) => s + w[key], 0);
  app.innerHTML = `
    <div class="page-head">
      <div><div class="eyebrow">Суперадмин</div><h1>Мойки</h1>
        <p>Вы создаёте мойки и их админов. Админ мойки сам добавляет своих мойщиков.</p></div>
      <button class="btn btn-primary" onclick="washCreateModal()">${icon("plus", 18)} Новая мойка</button>
    </div>
    <div class="stats">
      ${stat("Моек работает", `${active.length} из ${washList.length}`, "drop", "blue")}
      ${stat("Мойщиков", sum("washers"), "users", "purple")}
      ${stat("Машин за месяц", sum("month_cars"), "car", "navy")}
      ${stat("Выручка моек за месяц", money(sum("month_total")), "coins", "green")}
    </div>
    <div class="wash-grid">
      ${washList.map(washCard).join("")}
      <button class="add-tile" onclick="washCreateModal()"><span class="plus">${icon("plus", 26)}</span>Новая мойка</button>
    </div>`;
}

function washCard(w) {
  return `<div class="w-card wash-card ${w.is_active ? "" : "off"}">
    <div class="w-top"><span class="wash-ic">${icon("drop", 26)}</span>
      <div><b>${esc(w.name)}</b><small>с ${fmtDate(w.created_at)} ${new Date(w.created_at).getFullYear()}</small></div>
      <span class="pill ${w.is_active ? "green" : "red"}">${w.is_active ? "работает" : "отключена"}</span>
    </div>
    <div class="w-nums three">
      <div><small>Мойщиков</small><b>${w.washers}</b></div>
      <div><small>Машин/мес</small><b>${w.month_cars}</b></div>
      <div><small>Выручка/мес</small><b>${money(w.month_total, false)}</b></div>
    </div>
    <div class="admins">
      <small class="admins-title">Админы</small>
      ${w.admins.map((a) => `
        <button class="admin-row" onclick="adminEditModal(${a.id})">
          ${avatar(a.full_name, a.id, 36)}
          <span class="grow"><b>${esc(a.full_name)}</b><small>логин: ${esc(a.username)}</small></span>
          ${a.is_active ? "" : `<span class="pill gray">отключён</span>`}
          ${icon("edit", 16)}
        </button>`).join("") || `<p class="muted" style="font-size:13px">Админов нет — добавьте, чтобы мойка могла работать.</p>`}
    </div>
    <div class="w-foot">
      <button class="btn btn-ghost" onclick="adminAddModal(${w.id})">${icon("plus", 16)} Админ</button>
      <button class="btn btn-ghost" onclick="washEditModal(${w.id})">${icon("edit", 16)} Изменить</button>
    </div>
  </div>`;
}

// Пароль из букв и цифр без похожих символов (0/O, 1/l)
function makePassword() {
  const abc = "abcdefghjkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789";
  const nums = crypto.getRandomValues(new Uint32Array(10));
  return Array.from(nums, (n) => abc[n % abc.length]).join("");
}

function passwordField(label, required) {
  return `<label class="field"><span>${label}</span>
    <div class="row pass-row"><input class="input" id="fPass" name="password" ${required ? "required" : ""} minlength="6"
      autocomplete="new-password" placeholder="${required ? "минимум 6 символов" : "оставьте пустым, если не меняете"}">
    <button type="button" class="btn btn-ghost" onclick="document.getElementById('fPass').value = makePassword()">Придумать</button></div></label>`;
}

// После создания — показываем логин и пароль, чтобы передать админу
function showCredentials(title, washName, username, password) {
  const text = `МойкаУчёт — ${washName}\nСайт: ${location.origin}\nЛогин: ${username}\nПароль: ${password}`;
  openModal(`${modalHead(title, "Передайте эти данные админу. Пароль больше нигде не будет показан.")}
    <pre class="cred" id="credText">${esc(text)}</pre>
    <div class="modal-foot">
      <button class="btn btn-ghost" onclick="copyCredentials()">${icon("check", 17)} Скопировать</button>
      <button class="btn btn-primary" onclick="closeModal()">Готово</button>
    </div>`);
}

async function copyCredentials() {
  const el = document.getElementById("credText");
  try {
    await navigator.clipboard.writeText(el.textContent);
    toast("Скопировано");
  } catch {
    getSelection().selectAllChildren(el);  // не дали доступ к буферу — выделяем текст
    toast("Выделено — нажмите Ctrl+C", "err");
  }
}

function washCreateModal() {
  openModal(`${modalHead("Новая мойка", "Сразу создаётся её админ — он будет входить по этому логину")}
    <form onsubmit="createWash(event)">
      <label class="field"><span>Название мойки</span><input class="input" id="fWash" name="wash_name" required minlength="2" placeholder="Мойка «Аква»"></label>
      <label class="field"><span>Имя админа</span><input class="input" id="fName" name="admin_full_name" required minlength="2" placeholder="Рустам Алиев"></label>
      <label class="field"><span>Логин админа</span><input class="input" id="fUser" name="username" required minlength="3"
        pattern="[a-zA-Z0-9_.]+" title="Латинские буквы, цифры, точка и _" autocapitalize="none" placeholder="akva_admin"></label>
      ${passwordField("Пароль админа", true)}
      <div class="modal-foot"><button type="button" class="btn btn-ghost" onclick="closeModal()">Отмена</button>
        <button class="btn btn-primary">Создать мойку</button></div>
    </form>`);
  document.getElementById("fPass").value = makePassword();
}

async function createWash(e) {
  e.preventDefault();
  const data = Object.fromEntries(new FormData(e.target));
  data.username = data.username.trim();
  try {
    await api("/washes", { method: "POST", json: data });
    await renderWashes();
    showCredentials("Мойка создана", data.wash_name, data.username, data.password);
  } catch (err) {
    toast(err.message, "err");
  }
}

function washEditModal(id) {
  const w = washList.find((x) => x.id === id);
  openModal(`${modalHead("Изменить мойку")}
    <form onsubmit="saveWash(event, ${id})">
      <label class="field"><span>Название</span><input class="input" id="fWash" name="name" required minlength="2" value="${esc(w.name)}"></label>
      <label class="switch">Мойка работает <input type="checkbox" id="fActive" name="is_active" ${w.is_active ? "checked" : ""}></label>
      <p class="muted" style="font-size:13px;margin-top:8px">Если выключить, админ и мойщики этой мойки не смогут войти. Данные сохранятся — можно включить обратно.</p>
      <div class="modal-foot"><button type="button" class="btn btn-ghost" onclick="closeModal()">Отмена</button>
        <button class="btn btn-primary">Сохранить</button></div>
    </form>`);
}

async function saveWash(e, id) {
  e.preventDefault();
  const f = e.target;
  try {
    await api("/washes/" + id, { method: "PATCH", json: { name: f.name.value.trim(), is_active: f.is_active.checked } });
    closeModal();
    toast(f.is_active.checked ? "Сохранено" : "Мойка отключена");
    await renderWashes();
  } catch (err) {
    toast(err.message, "err");
  }
}

function adminAddModal(washId) {
  const w = washList.find((x) => x.id === washId);
  openModal(`${modalHead("Новый админ", esc(w.name))}
    <form onsubmit="addAdmin(event, ${washId})">
      <label class="field"><span>Имя</span><input class="input" id="fName" name="full_name" required minlength="2" placeholder="Рустам Алиев"></label>
      <label class="field"><span>Логин</span><input class="input" id="fUser" name="username" required minlength="3"
        pattern="[a-zA-Z0-9_.]+" title="Латинские буквы, цифры, точка и _" autocapitalize="none"></label>
      ${passwordField("Пароль", true)}
      <div class="modal-foot"><button type="button" class="btn btn-ghost" onclick="closeModal()">Отмена</button>
        <button class="btn btn-primary">Добавить</button></div>
    </form>`);
  document.getElementById("fPass").value = makePassword();
}

async function addAdmin(e, washId) {
  e.preventDefault();
  const data = Object.fromEntries(new FormData(e.target));
  data.username = data.username.trim();
  try {
    await api(`/washes/${washId}/admins`, { method: "POST", json: data });
    await renderWashes();
    showCredentials("Админ добавлен", washList.find((x) => x.id === washId).name, data.username, data.password);
  } catch (err) {
    toast(err.message, "err");
  }
}

function findAdmin(id) {
  for (const w of washList) {
    const a = w.admins.find((x) => x.id === id);
    if (a) return [a, w];
  }
}

function adminEditModal(id) {
  const [a, w] = findAdmin(id);
  openModal(`${modalHead("Изменить админа", `${esc(w.name)} · логин: ${esc(a.username)}`)}
    <form onsubmit="saveAdmin(event, ${id})">
      <label class="field"><span>Имя</span><input class="input" id="fName" name="full_name" required minlength="2" value="${esc(a.full_name)}"></label>
      ${passwordField("Новый пароль", false)}
      <label class="switch">Может входить <input type="checkbox" id="fActive" name="is_active" ${a.is_active ? "checked" : ""}></label>
      <div class="modal-foot"><button type="button" class="btn btn-ghost" onclick="closeModal()">Отмена</button>
        <button class="btn btn-primary">Сохранить</button></div>
    </form>`);
}

async function saveAdmin(e, id) {
  e.preventDefault();
  const f = e.target;
  const [a, w] = findAdmin(id);
  const data = { full_name: f.full_name.value.trim(), is_active: f.is_active.checked };
  if (f.password.value) data.password = f.password.value;
  try {
    await api("/washes/admins/" + id, { method: "PATCH", json: data });
    await renderWashes();
    if (data.password) showCredentials("Пароль изменён", w.name, a.username, data.password);
    else { closeModal(); toast("Сохранено"); }
  } catch (err) {
    toast(err.message, "err");
  }
}

// ===================== Запуск =====================

async function start() {
  if (!token) return showAuth();
  if (localStorage.getItem("kind") === "client") return startClient();  // client.js
  try {
    me = await api("/auth/me");
  } catch (e) {
    showAuth();
    if (token) toast(e.message, "err");  // например: «Мойка отключена»
    return;
  }
  renderShell();
  const saved = localStorage.getItem("page");
  if (me.role === "superadmin") go("washes");
  else if (me.role === "admin") go(ADMIN_PAGES.some(([id]) => id === saved) ? saved : "shift");
  else go("me");
}

start();
