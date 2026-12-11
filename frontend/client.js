// МойкаУчёт — личный кабинет клиента: регистрация, вход, выбор мойки, запись, мои записи и заказы.
// Подключается до app.js; общие помощники (api, esc, money, icon, openModal…) берутся из app.js при вызове.

let cBook = null; // выбор на странице записи: { wash, day, time }

const pad2 = (n) => String(n).padStart(2, "0");
const isoDay = (d) => `${d.getFullYear()}-${pad2(d.getMonth() + 1)}-${pad2(d.getDate())}`;

// ===================== Вход и регистрация =====================

function showClientAuth(mode = "register") {
  const reg = mode === "register";
  document.getElementById("authCard").innerHTML = `
    <div class="seg" style="margin-bottom:18px">
      <button class="${reg ? "on" : ""}" onclick="showClientAuth('register')">Регистрация</button>
      <button class="${reg ? "" : "on"}" onclick="showClientAuth('login')">Вход</button>
    </div>
    <h2>${reg ? "Кабинет клиента" : "Вход для клиентов"}</h2>
    <p>${reg ? "Зарегистрируйтесь, выберите мойку и удобное время." : "Войдите по номеру телефона и паролю."}</p>
    <form onsubmit="submitClientAuth(event, '${mode}')">
      ${reg ? `<label class="field"><span>Имя</span>
        <div class="input-ic">${icon("user", 20)}<input class="input" name="name" required minlength="2" maxlength="100" autocomplete="name"></div></label>` : ""}
      <label class="field"><span>Телефон</span>
        <div class="input-ic">${icon("phone", 20)}<input class="input" name="phone" type="tel" required minlength="7" maxlength="30"
          placeholder="+992 90 123 45 67" autocomplete="tel"></div></label>
      <label class="field"><span>Пароль${reg ? " (минимум 6 символов)" : ""}</span>
        <div class="input-ic">${icon("lock", 20)}<input class="input" name="password" type="password" required minlength="${reg ? 6 : 1}"
          autocomplete="${reg ? "new-password" : "current-password"}"></div></label>
      ${reg ? `<label class="check"><input type="checkbox" name="consent"> Хочу получать сообщения об акциях и скидках</label>` : ""}
      <button class="btn btn-primary btn-lg btn-block" id="clientBtn">${reg ? "Зарегистрироваться" : "Войти"}</button>
    </form>
    <p class="auth-note"><a href="#" onclick="renderAuthForm();return false">← Я сотрудник мойки</a></p>`;
}

async function submitClientAuth(e, mode) {
  e.preventDefault();
  const f = e.target;
  const btn = document.getElementById("clientBtn");
  btn.disabled = true;
  const body = { phone: f.phone.value.trim(), password: f.password.value };
  if (mode === "register") Object.assign(body, { name: f.name.value.trim(), consent: f.consent.checked });
  try {
    const res = await api("/client/" + mode, { method: "POST", json: body });
    token = res.access_token;
    localStorage.setItem("token", token);
    localStorage.setItem("kind", "client");
    await startClient();
    toast(mode === "register" ? "Готово! Выберите мойку" : "С возвращением, " + firstName(me.full_name));
  } catch (err) {
    toast(err.message, "err");
    btn.disabled = false;
  }
}

async function startClient() {
  try {
    const c = await api("/client/me");
    me = { id: c.id, full_name: c.name, username: c.phone, role: "client", wash: null };
  } catch (e) {
    return showAuth();
  }
  renderShell();
  go("cwashes");
}

// ===================== Мойки =====================

async function renderClientWashes() {
  const washes = await api("/client/washes");
  app.innerHTML = `
    <div class="page-head"><div><div class="eyebrow">Здравствуйте, ${esc(firstName(me.full_name))}!</div><h1>Выберите мойку</h1>
      <p>Запишитесь заранее — приезжайте к своему времени без очереди.</p></div></div>
    ${washes.length ? `<div class="wash-grid">${washes.map((w) => `
      <button class="w-card wash-pick" onclick="clientWash(${w.id})">
        <div class="wash-ic">${icon("drop", 26)}</div>
        <div><b>${esc(w.name)}</b><small>${esc(w.address || "Адрес уточняйте по телефону")}</small></div>
        <div class="wash-meta"><span>${icon("clock", 14)} ${w.open_time}–${w.close_time}</span>
          <span>${w.services_count} услуг · от ${money(w.price_from)}</span></div>
        <span class="btn btn-primary btn-block">Записаться</span>
      </button>`).join("")}</div>`
      : `<section class="card">${empty("Пока нет моек с онлайн-записью", "Скоро появятся — загляните позже.")}</section>`}`;
}

async function clientWash(id) {
  app.innerHTML = loader();
  const wash = await api("/client/washes/" + id);
  cBook = { wash, day: isoDay(new Date()), time: null };
  const days = [];
  for (let i = 0; i <= wash.days_ahead; i++) {
    const d = new Date();
    d.setDate(d.getDate() + i);
    days.push(d);
  }
  app.innerHTML = `
    <div class="page-head"><div><div class="eyebrow"><a href="#" onclick="go('cwashes');return false">← Все мойки</a></div>
      <h1>${esc(wash.name)}</h1><p>${esc(wash.address)}${wash.phone ? ` · <a href="tel:${esc(wash.phone)}">${esc(wash.phone)}</a>` : ""} · ${wash.open_time}–${wash.close_time}</p></div></div>
    <form class="card" onsubmit="clientBook(event)">
      <h3 class="sub-head" style="margin-top:0">1. Что помыть</h3>
      ${wash.services.map((s) => `<label class="svc-opt"><input type="checkbox" name="svc" value="${s.id}" onchange="clientEstimate()">
        <span class="svc-pic kind-${s.kind}">${carSvg(s.kind)}</span><b>${esc(s.name)}</b><span>${money(s.price)}</span></label>`).join("")}
      <p id="cEst" class="cash-ok"></p>
      <h3 class="sub-head">2. Когда</h3>
      <div class="chips" id="cDays">${days.map((d) => `<button type="button" data-d="${isoDay(d)}" class="${isoDay(d) === cBook.day ? "on" : ""}"
        onclick="clientPickDay('${isoDay(d)}')">${d.toLocaleDateString("ru-RU", { weekday: "short" })}<br>${d.getDate()}.${pad2(d.getMonth() + 1)}</button>`).join("")}</div>
      <div id="cSlots"></div>
      <h3 class="sub-head">3. Машина</h3>
      <label class="field"><span>Номер машины (необязательно)</span><input class="input plate-input" name="car_number" maxlength="20" placeholder="1234 AB 01"></label>
      <button class="btn btn-primary btn-lg btn-block" id="cBookBtn">Записаться</button>
      <p class="form-note">Мойка увидит ваше имя и телефон, чтобы связаться по записи.</p>
    </form>`;
  clientSlots();
}

function clientEstimate() {
  const ids = [...document.querySelectorAll("input[name=svc]:checked")].map((i) => Number(i.value));
  const sum = cBook.wash.services.filter((s) => ids.includes(s.id)).reduce((a, s) => a + s.price, 0);
  document.getElementById("cEst").textContent = sum ? "Примерная стоимость: " + money(sum) : "";
  return ids;
}

function clientPickDay(day) {
  cBook.day = day;
  cBook.time = null;
  document.querySelectorAll("#cDays button").forEach((b) => b.classList.toggle("on", b.dataset.d === day));
  clientSlots();
}

async function clientSlots(target = "cSlots", washId = cBook.wash.id) {
  const box = document.getElementById(target);
  box.innerHTML = `<p class="muted">Загружаю свободное время…</p>`;
  try {
    const slots = await api(`/client/washes/${washId}/slots?day=${cBook.day}`);
    box.innerHTML = slots.length ? `<div class="chips">${slots.map((s) => `<button type="button" ${s.free ? "" : "disabled"}
      data-t="${s.time}" onclick="clientPickTime(this, '${target}')">${s.time}<br><small>${s.free ? "своб. " + s.free : "занято"}</small></button>`).join("")}</div>`
      : `<p class="muted">На этот день свободного времени нет — выберите другой.</p>`;
  } catch (e) {
    box.innerHTML = `<p class="cash-bad">${esc(e.message)}</p>`;
  }
}

function clientPickTime(btn, target) {
  cBook.time = btn.dataset.t;
  document.querySelectorAll(`#${target} button`).forEach((b) => b.classList.toggle("on", b === btn));
  const move = document.getElementById("cMoveBtn");
  if (move) move.disabled = false;
}

async function clientBook(e) {
  e.preventDefault();
  const ids = clientEstimate();
  if (!ids.length) return toast("Выберите услугу", "err");
  if (!cBook.time) return toast("Выберите время", "err");
  const btn = document.getElementById("cBookBtn");
  btn.disabled = true;
  try {
    const b = await api("/client/bookings", { method: "POST", json: {
      wash_id: cBook.wash.id, day: cBook.day, time: cBook.time, service_ids: ids, car_number: e.target.car_number.value.trim() } });
    toast(`Вы записаны: ${fmtDate(b.starts_at)}, ${fmtTime(b.starts_at)}`);
    go("cbookings");
  } catch (err) {
    toast(err.message, "err");
    btn.disabled = false;
    clientSlots();
  }
}

// ===================== Мои записи и заказы =====================

async function renderMyBookings() {
  const [bookings, orders] = await Promise.all([api("/client/bookings"), api("/client/orders")]);
  const tone = { booked: "blue", arrived: "green", cancelled: "gray", no_show: "red" };
  app.innerHTML = `
    <div class="page-head"><div><div class="eyebrow">Личный кабинет</div><h1>Мои записи</h1></div>
      <button class="btn btn-primary" onclick="go('cwashes')">${icon("plus", 18)} Новая запись</button></div>
    <section class="card">
      ${bookings.length ? `<div class="fin-list">${bookings.map((b) => `
        <div class="fin-row debt-row">
          <div class="grow"><b>${cap(fmtDay(new Date(b.starts_at)))}, ${fmtTime(b.starts_at)}</b>
            <small>${esc(b.wash_name)}${b.wash_address ? " · " + esc(b.wash_address) : ""} · ${esc(b.services_text)} · ~${money(b.estimate)}${b.car_number ? " · " + esc(b.car_number) : ""}</small></div>
          <span class="pill ${tone[b.status]}">${esc(b.status_label)}</span>
          ${b.can_change ? `<div class="debt-btns">
            <button class="btn btn-ghost btn-sm" onclick="clientMoveForm(${b.id}, ${b.wash_id})">Перенести</button>
            <button class="btn btn-ghost btn-sm" onclick="clientCancel(${b.id})">Отменить</button></div>` : ""}
        </div>`).join("")}</div>`
        : empty("Записей пока нет", "Нажмите «Новая запись», выберите мойку и время.")}
    </section>
    <section class="card">
      <div class="card-head"><h2>Мои заказы</h2><span class="hint">статус и чек</span></div>
      ${orders.length ? `<div class="fin-list">${orders.map((o) => `
        <a class="fin-row order-row" href="/status.html?t=${encodeURIComponent(o.public_token)}" target="_blank">
          <div class="grow"><b>№${o.number} · ${esc(o.wash_name)}</b><small>${fmtDate(o.created_at)} · ${esc(o.services)}${o.car_number ? " · " + esc(o.car_number) : ""}</small></div>
          <span class="pill ${o.status === "cancelled" ? "gray" : ["ready", "done"].includes(o.status) ? "green" : "blue"}">${esc(o.status_label)}</span>
          <span class="amt">${money(o.total)}</span></a>`).join("")}</div>`
        : `<p class="muted">Здесь появятся заказы, которые мойка оформила на ваш телефон.</p>`}
    </section>`;
}

function clientCancel(id) {
  confirmBox("Отменить запись?", "Время освободится для других клиентов.", "Отменить запись", async () => {
    await api(`/client/bookings/${id}/cancel`, { method: "POST" });
    closeModal();
    toast("Запись отменена");
    renderMyBookings();
  });
}

function clientMoveForm(id, washId) {
  cBook = { wash: { id: washId }, day: isoDay(new Date()), time: null };
  const days = [];
  for (let i = 0; i <= 14; i++) {
    const d = new Date();
    d.setDate(d.getDate() + i);
    days.push(d);
  }
  openModal(`${modalHead("Перенести запись", "Выберите новый день и время")}
    <div class="chips" id="mDays">${days.map((d) => `<button type="button" data-d="${isoDay(d)}" class="${isoDay(d) === cBook.day ? "on" : ""}"
      onclick="cBook.day='${isoDay(d)}'; cBook.time=null; document.querySelectorAll('#mDays button').forEach((b) => b.classList.toggle('on', b.dataset.d === cBook.day)); clientSlots('mSlots', ${washId})">${d.toLocaleDateString("ru-RU", { weekday: "short" })}<br>${d.getDate()}.${pad2(d.getMonth() + 1)}</button>`).join("")}</div>
    <div id="mSlots"></div>
    <div class="modal-foot"><button class="btn btn-ghost" onclick="closeModal()">Отмена</button>
      <button class="btn btn-primary" id="cMoveBtn" disabled onclick="clientMove(${id})">Перенести</button></div>`);
  clientSlots("mSlots", washId);
}

async function clientMove(id) {
  try {
    await api(`/client/bookings/${id}/move`, { method: "POST", json: { day: cBook.day, time: cBook.time } });
    closeModal();
    toast("Запись перенесена");
    renderMyBookings();
  } catch (e) {
    toast(e.message, "err");
  }
}
