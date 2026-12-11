// МойкаУчёт — заказы, очередь, клиенты (CRM), онлайн-запись, голосовой ввод.
// Подключается ДО app.js; общие помощники (api, esc, money, icon, openModal…) берутся из app.js при вызове.

const STATUS_FLOW = ["waiting", "accepted", "in_progress", "quality_check", "ready", "done"];
const STATUS_NAMES = {
  waiting: "Ожидает", accepted: "Принят", in_progress: "В работе", quality_check: "Проверка",
  ready: "Готов", done: "Выдан", cancelled: "Отменён",
};
const STATUS_TONE = {
  waiting: "gray", accepted: "blue", in_progress: "yellow", quality_check: "yellow",
  ready: "green", done: "green", cancelled: "red",
};
const METHOD_NAMES = { cash: "Наличные", transfer: "Перевод", qr: "QR" };
const SEGMENTS = [["", "Все"], ["regular", "Постоянные"], ["new", "Новые"], ["occasional", "Иногда"], ["inactive", "Пропали"]];
const SEGMENT_TONE = { regular: "green", new: "blue", occasional: "gray", inactive: "red" };

let customerQuery = "";
let customerSegment = "";
let of = null; // состояние открытой формы заказа

async function ensureRefs() {
  if (!washers.length || !services.length) {
    [washers, services] = await Promise.all([api("/washers"), api("/prices")]);
  }
}

function statusPill(o) {
  return `<span class="pill ${STATUS_TONE[o.status]}">${STATUS_NAMES[o.status]}</span>`;
}

function payStatusPill(o) {
  const tone = { paid: "green", partial: "yellow", unpaid: "red", refunded: "gray", none: "gray" }[o.payment_status];
  const text = o.payment_status === "partial" || o.payment_status === "unpaid"
    ? `долг ${money(o.balance, false)}` : o.payment_label;
  return `<span class="pill ${tone}">${esc(text)}</span>`;
}

function statusUrl(o) {
  return `${location.origin}/status.html?t=${encodeURIComponent(o.public_token)}`;
}

async function copyText(text, ok = "Ссылка скопирована") {
  try {
    await navigator.clipboard.writeText(text);
    toast(ok);
  } catch (e) {
    prompt("Скопируйте ссылку:", text);
  }
}

// ===================== Форма заказа =====================

async function orderForm(prefill = {}) {
  await ensureRefs();
  const active = washers.filter((w) => w.is_active);
  const firstWasher = prefill.washer_id || selWasher || active[0]?.id;
  of = {
    items: (prefill.items && prefill.items.length ? prefill.items : [{ service_id: services[0]?.id }])
      .map((i) => ({ service_id: i.service_id, washer_id: i.washer_id || firstWasher })),
    payments: prefill.payments || [],
    discount: prefill.discount ?? null,          // null — личная скидка клиента посчитается сама
    customerDiscount: 0,
    booking_id: prefill.booking_id || null,
    status: prefill.status || "waiting",
  };
  const warnings = prefill.warnings?.length
    ? `<div class="voice-warn">${icon("alert", 16)}<div>${prefill.warnings.map(esc).join("<br>")}</div></div>` : "";
  openModal(`${modalHead(prefill.title || "Новый заказ", prefill.subtitle || "Несколько услуг, исполнители, скидка и оплата")}
    ${prefill.transcript ? `<p class="voice-said">«${esc(prefill.transcript)}»</p>` : ""}${warnings}
    <form onsubmit="submitOrder(event)" id="orderForm">
      <label class="field"><span>Номер машины</span>
        <input class="input plate-input" name="car_number" maxlength="20" placeholder="1234 AB 01" autocomplete="off"
          value="${esc(prefill.car_number || "")}" onblur="lookupPlate(this.value)"></label>
      <div id="ofKnown"></div>
      <div class="row">
        <label class="field"><span>Клиент</span><input class="input" name="customer_name" maxlength="100" placeholder="Имя (необязательно)" value="${esc(prefill.customer_name || "")}"></label>
        <label class="field"><span>Телефон</span><input class="input" name="phone" maxlength="30" placeholder="+992…" value="${esc(prefill.phone || "")}"></label>
      </div>
      <div class="row">
        <label class="field"><span>Марка</span><input class="input" name="make" maxlength="40" placeholder="Toyota" value="${esc(prefill.make || "")}"></label>
        <label class="field"><span>Модель</span><input class="input" name="model" maxlength="40" placeholder="Camry" value="${esc(prefill.model || "")}"></label>
        <label class="field"><span>Цвет</span><input class="input" name="color" maxlength="30" placeholder="белый" value="${esc(prefill.color || "")}"></label>
      </div>
      <h3 class="sub-head">Услуги и кто моет</h3>
      <div id="ofItems"></div>
      <button type="button" class="btn btn-ghost btn-sm" onclick="ofAddItem()">${icon("plus", 16)} Ещё услуга</button>
      <div class="row" style="margin-top:14px">
        <label class="field"><span>Скидка, сом.</span><input class="input" id="ofDiscount" type="number" min="0"
          placeholder="авто" value="${of.discount ?? ""}" oninput="of.discount = this.value === '' ? null : Number(this.value); ofTotals()"></label>
        <label class="field"><span>Комментарий</span><input class="input" name="comment" maxlength="300" placeholder="Чернение шин, без воска…" value="${esc(prefill.comment || "")}"></label>
      </div>
      <h3 class="sub-head">Статус</h3>
      <div class="seg pay-seg" id="ofStatus">${["waiting", "in_progress", "done"].map((s) =>
        `<button type="button" data-st="${s}" class="${s === of.status ? "on" : ""}" onclick="ofStatus('${s}')">${STATUS_NAMES[s]}</button>`).join("")}</div>
      <h3 class="sub-head">Оплата <small class="muted" style="font-weight:500">— можно частично и разными способами</small></h3>
      <div id="ofPays"></div>
      <div class="quick" id="ofQuickPay"></div>
      <div class="cash-box" id="ofTotal"></div>
      <div class="modal-foot">
        <button type="button" class="btn btn-ghost" onclick="closeModal()">Отмена</button>
        <button class="btn btn-primary" id="ofSubmit">${icon("check", 18)} Создать заказ</button>
      </div>
    </form>`, true);
  ofRender();
  if (prefill.car_number) lookupPlate(prefill.car_number);
}

function ofListTotal() {
  return of.items.reduce((sum, it) => sum + (services.find((s) => s.id === Number(it.service_id))?.price || 0), 0);
}

function ofDiscountValue() {
  if (of.discount !== null) return Math.min(of.discount, ofListTotal());
  return Math.round(ofListTotal() * of.customerDiscount / 100);
}

function ofRender() {
  const active = washers.filter((w) => w.is_active);
  document.getElementById("ofItems").innerHTML = of.items.map((it, i) => `
    <div class="of-item">
      <select class="input" onchange="of.items[${i}].service_id = Number(this.value); ofTotals()">
        ${services.map((s) => `<option value="${s.id}" ${s.id === Number(it.service_id) ? "selected" : ""}>${esc(s.name)} — ${money(s.price)}</option>`).join("")}
      </select>
      <select class="input" onchange="of.items[${i}].washer_id = Number(this.value)">
        ${active.map((w) => `<option value="${w.id}" ${w.id === Number(it.washer_id) ? "selected" : ""}>${esc(w.full_name)}</option>`).join("")}
      </select>
      ${of.items.length > 1 ? `<button type="button" class="icon-btn danger" onclick="of.items.splice(${i}, 1); ofRender()">${icon("close", 16)}</button>` : ""}
    </div>`).join("");
  document.getElementById("ofPays").innerHTML = of.payments.map((p, i) => `
    <div class="of-item">
      <select class="input" onchange="of.payments[${i}].method = this.value">
        ${Object.entries(METHOD_NAMES).map(([m, l]) => `<option value="${m}" ${m === p.method ? "selected" : ""}>${l}</option>`).join("")}
      </select>
      <input class="input" type="number" min="1" value="${p.amount}" oninput="of.payments[${i}].amount = Number(this.value); ofTotals()">
      <button type="button" class="icon-btn danger" onclick="of.payments.splice(${i}, 1); ofRender()">${icon("close", 16)}</button>
    </div>`).join("");
  ofTotals();
}

function ofAddItem() {
  const last = of.items[of.items.length - 1];
  of.items.push({ service_id: services[0]?.id, washer_id: last?.washer_id });
  ofRender();
}

function ofStatus(s) {
  of.status = s;
  document.querySelectorAll("#ofStatus button").forEach((b) => b.classList.toggle("on", b.dataset.st === s));
}

function ofPayFull(method) {
  const total = ofListTotal() - ofDiscountValue();
  of.payments = total > 0 ? [{ method, amount: total }] : [];
  ofRender();
}

function ofTotals() {
  const list = ofListTotal();
  const discount = ofDiscountValue();
  const total = list - discount;
  const paid = of.payments.reduce((s, p) => s + (Number(p.amount) || 0), 0);
  document.getElementById("ofTotal").innerHTML = `
    <div class="cash-line"><span>По прайсу</span><b>${money(list)}</b></div>
    ${discount ? `<div class="cash-line"><span>Скидка${of.discount === null ? ` (личная ${of.customerDiscount}%)` : ""}</span><b>−${money(discount)}</b></div>` : ""}
    <div class="cash-line total"><span>К оплате</span><b>${money(total)}</b></div>
    <div class="cash-line"><span>${paid >= total ? "Оплачено полностью" : paid ? "Оплачено частично" : "Пока не оплачено — будет долг"}</span><b>${money(paid)}</b></div>`;
  document.getElementById("ofQuickPay").innerHTML = Object.entries(METHOD_NAMES).map(([m, l]) =>
    `<button type="button" onclick="ofPayFull('${m}')">Всё — ${l.toLowerCase()}</button>`).join("")
    + `<button type="button" onclick="of.payments.push({method: 'cash', amount: Math.max(${total - paid}, 1)}); ofRender()">+ часть оплаты</button>`
    + (of.payments.length ? `<button type="button" onclick="of.payments = []; ofRender()">Без оплаты</button>` : "");
}

async function lookupPlate(value) {
  const box = document.getElementById("ofKnown");
  if (!box || value.trim().length < 2) return;
  try {
    const r = await api("/customers/lookup?plate=" + encodeURIComponent(value.trim()));
    const c = r.customer;
    if (c) {
      of.customerDiscount = c.discount_percent;
      box.innerHTML = `<div class="known">${icon("user", 16)} <b>${esc(c.name)}</b> · ${c.visits} визитов · ${money(c.total)}
        <span class="pill ${SEGMENT_TONE[c.segment]}">${c.segment_label}</span>${c.discount_percent ? ` <span class="pill green">скидка ${c.discount_percent}%</span>` : ""}</div>`;
      const f = document.getElementById("orderForm");
      if (f && !f.customer_name.value) f.customer_name.placeholder = c.name + " (уже в базе)";
    } else {
      of.customerDiscount = 0;
      box.innerHTML = r.known ? `<div class="known muted">Машина уже была у нас, клиент не указан</div>` : "";
    }
    if (r.vehicle) {
      const f = document.getElementById("orderForm");
      ["make", "model", "color"].forEach((k) => { if (f && !f[k].value && r.vehicle[k]) f[k].value = r.vehicle[k]; });
    }
    ofTotals();
  } catch (e) { /* подсказка не обязательна */ }
}

async function submitOrder(e) {
  e.preventDefault();
  const f = e.target;
  const btn = document.getElementById("ofSubmit");
  btn.disabled = true;
  const body = {
    items: of.items.map((i) => ({ service_id: Number(i.service_id), washer_id: Number(i.washer_id) })),
    car_number: f.car_number.value.trim(), customer_name: f.customer_name.value.trim(), phone: f.phone.value.trim(),
    make: f.make.value.trim(), model: f.model.value.trim(), color: f.color.value.trim(),
    discount: of.discount, comment: f.comment.value.trim(), status: of.status,
    payments: of.payments.filter((p) => Number(p.amount) > 0).map((p) => ({ method: p.method, amount: Number(p.amount) })),
    booking_id: of.booking_id,
  };
  try {
    const o = await api("/orders", { method: "POST", json: body, headers: { "Idempotency-Key": newKey() } });
    closeModal();
    toast(`Заказ №${o.number} создан · ${money(o.total)}`);
    if (page === "queue" || page === "shift") await go(page);
  } catch (err) {
    toast(err.message, "err");
    btn.disabled = false;
  }
}

// ===================== Карточка заказа =====================

async function openOrder(id) {
  let o;
  try {
    o = await api("/orders/" + id);
  } catch (e) {
    return toast(e.message, "err");
  }
  await ensureRefs();
  const editable = o.status !== "cancelled";
  const active = washers.filter((w) => w.is_active);
  const next = STATUS_FLOW.indexOf(o.status);
  openModal(`${modalHead(`Заказ №${o.number}`, `${fmtDate(o.created_at)}, ${fmtTime(o.created_at)}`)}
    <div class="order-top">${plate(o.car_number)} ${o.vehicle ? `<span class="muted">${esc(o.vehicle)}</span>` : ""}
      ${o.customer_id ? `<a href="#" onclick="customerCard(${o.customer_id});return false">${icon("user", 15)} ${esc(o.customer_name)}</a>` : ""}
      ${statusPill(o)} ${payStatusPill(o)}</div>
    ${o.comment ? `<p class="muted">💬 ${esc(o.comment)}</p>` : ""}
    ${o.status === "cancelled" ? `<p class="cash-bad">Отменён: ${esc(o.cancel_reason)}</p>` : `
    <div class="steps">${STATUS_FLOW.map((s, i) => `<button class="${i <= next ? "done" : ""} ${s === o.status ? "now" : ""}"
      onclick="setOrderStatus(${o.id}, '${s}')">${STATUS_NAMES[s]}</button>`).join("")}</div>`}
    <h3 class="sub-head">Услуги</h3>
    <div class="fin-list">${o.items.filter((i) => !i.is_cancelled).map((i) => `
      <div class="fin-row"><div class="grow"><b>${esc(i.service_name)}</b><small>${esc(i.washer_name)} · ${i.percent}% → ${money(i.washer_share)}</small></div>
        <span class="amt">${i.list_price && i.list_price !== i.price ? `<s class="muted">${money(i.list_price, false)}</s> ` : ""}${money(i.price)}</span>
        ${editable ? `<button class="icon-btn danger" title="Убрать услугу" onclick="removeItem(${o.id}, ${i.id})">${icon("close", 16)}</button>` : ""}
      </div>`).join("")}</div>
    ${editable ? `<form class="of-item" onsubmit="addOrderItem(event, ${o.id})">
      <select class="input" name="service_id">${services.map((s) => `<option value="${s.id}">${esc(s.name)} — ${money(s.price)}</option>`).join("")}</select>
      <select class="input" name="washer_id">${active.map((w) => `<option value="${w.id}">${esc(w.full_name)}</option>`).join("")}</select>
      <button class="btn btn-ghost btn-sm">${icon("plus", 16)}</button></form>` : ""}
    <div class="cash-box" style="margin-top:14px">
      ${o.discount ? `<div class="cash-line"><span>Скидка</span><b>−${money(o.discount)}</b></div>` : ""}
      <div class="cash-line total"><span>К оплате</span><b>${money(o.total)}</b></div>
      ${o.payments.map((p) => `<div class="cash-line"><span>${p.amount < 0 ? "Возврат" : "Оплата"} · ${METHOD_NAMES[p.method]} · ${fmtTime(p.created_at)}${p.note ? " · " + esc(p.note) : ""}</span>
        <b>${p.amount < 0 ? "−" + money(-p.amount) : money(p.amount)}</b></div>`).join("")}
      <div class="cash-line"><span>${o.balance > 0 ? "Осталось оплатить" : "Оплачено"}</span><b class="${o.balance > 0 ? "cash-bad" : "cash-ok"}">${money(Math.max(o.balance, 0) || o.paid)}</b></div>
    </div>
    ${o.balance > 0 && o.status !== "cancelled" ? `<form class="of-item" onsubmit="payOrder(event, ${o.id})">
      <select class="input" name="method">${Object.entries(METHOD_NAMES).map(([m, l]) => `<option value="${m}">${l}</option>`).join("")}</select>
      <input class="input" name="amount" type="number" min="1" max="${o.balance}" value="${o.balance}">
      <button class="btn btn-primary btn-sm">Принять</button></form>` : ""}
    <h3 class="sub-head">${icon("link", 18)} Для клиента: статус и чек</h3>
    <div class="client-link">
      <img src="/api/public/orders/${encodeURIComponent(o.public_token)}/qr.svg" alt="QR" width="96" height="96">
      <div>
        <p class="muted" style="font-size:13px;margin-bottom:8px">Клиент видит очередь, готовность и электронный чек — без чужих данных.</p>
        <button class="btn btn-ghost btn-sm" onclick="copyText('${statusUrl(o)}')">${icon("link", 15)} Скопировать ссылку</button>
        <a class="btn btn-ghost btn-sm" href="/status.html?t=${encodeURIComponent(o.public_token)}&print=1" target="_blank">${icon("print", 15)} Чек</a>
      </div>
    </div>
    <h3 class="sub-head">${icon("history", 18)} История</h3>
    <div class="fin-list">${o.events.map((e) => `<div class="fin-row"><div class="grow"><b>${esc(e.label)}</b>
      <small>${fmtDate(e.created_at)}, ${fmtTime(e.created_at)}${e.user_name ? " · " + esc(e.user_name) : ""}${e.note ? " · " + esc(e.note) : ""}</small></div></div>`).join("")}</div>
    <div class="modal-foot">
      ${o.paid > 0 ? `<button class="btn btn-ghost" onclick="refundForm(${o.id}, ${o.paid})">Возврат</button>` : ""}
      ${editable ? `<button class="btn btn-soft-danger" onclick="cancelOrderForm(${o.id})">Отменить заказ</button>` : ""}
      <button class="btn btn-primary" onclick="closeModal()">Готово</button>
    </div>`, true);
}

async function orderAction(id, fn, ok) {
  try {
    await fn();
    if (ok) toast(ok);
    await openOrder(id);
    if (["queue", "shift", "cash"].includes(page)) PAGES[page]().catch(() => {});
  } catch (e) {
    toast(e.message, "err");
  }
}

function setOrderStatus(id, status) {
  orderAction(id, () => api(`/orders/${id}/status`, { method: "POST", json: { status } }), STATUS_NAMES[status]);
}

function removeItem(id, recordId) {
  orderAction(id, () => api(`/orders/${id}/items/${recordId}`, { method: "DELETE" }), "Услуга убрана");
}

function addOrderItem(e, id) {
  e.preventDefault();
  const f = e.target;
  orderAction(id, () => api(`/orders/${id}/items`, { method: "POST",
    json: { service_id: Number(f.service_id.value), washer_id: Number(f.washer_id.value) } }), "Услуга добавлена");
}

function payOrder(e, id) {
  e.preventDefault();
  const f = e.target;
  orderAction(id, () => api(`/orders/${id}/payments`, { method: "POST",
    json: { method: f.method.value, amount: Number(f.amount.value) } }), "Оплата принята");
}

function refundForm(id, paid) {
  openModal(`${modalHead("Возврат денег", "Вернуть можно не больше, чем оплачено этим способом")}
    <form onsubmit="doRefund(event, ${id})">
      <div class="row">
        <label class="field"><span>Способ</span><select class="input" name="method">${Object.entries(METHOD_NAMES).map(([m, l]) => `<option value="${m}">${l}</option>`).join("")}</select></label>
        <label class="field"><span>Сумма</span><input class="input" name="amount" type="number" min="1" max="${paid}" required></label>
      </div>
      <label class="field"><span>Причина</span><input class="input" name="reason" required minlength="3" maxlength="200" placeholder="Плохо помыли салон"></label>
      <div class="modal-foot"><button type="button" class="btn btn-ghost" onclick="openOrder(${id})">Назад</button>
        <button class="btn btn-danger">Вернуть</button></div>
    </form>`);
}

function doRefund(e, id) {
  e.preventDefault();
  const f = e.target;
  orderAction(id, () => api(`/orders/${id}/refunds`, { method: "POST",
    json: { method: f.method.value, amount: Number(f.amount.value), reason: f.reason.value.trim() } }), "Возврат оформлен");
}

function cancelOrderForm(id) {
  openModal(`${modalHead("Отменить заказ?", "Всё оплаченное вернётся клиенту тем же способом. В журнале останется запись.")}
    <form onsubmit="doCancel(event, ${id})">
      <label class="field"><span>Причина отмены</span><input class="input" name="reason" required minlength="3" maxlength="200" placeholder="Клиент уехал, не дождался"></label>
      <div class="modal-foot"><button type="button" class="btn btn-ghost" onclick="openOrder(${id})">Назад</button>
        <button class="btn btn-danger">Отменить заказ</button></div>
    </form>`);
}

function doCancel(e, id) {
  e.preventDefault();
  orderAction(id, () => api(`/orders/${id}/cancel`, { method: "POST", json: { reason: e.target.reason.value.trim() } }),
    "Заказ отменён");
}

// ===================== Очередь =====================

async function renderQueue() {
  const shift = await api("/shifts/current");
  const [queue, all, bookings, settings] = await Promise.all([
    api("/orders?scope=active"), shift ? api("/orders?scope=shift") : [], api("/bookings"), api("/wash/settings"),
  ]);
  const by = (list) => queue.filter((o) => list.includes(o.status));
  const columns = [
    ["Ждут", by(["waiting", "accepted"])],
    ["Моют", by(["in_progress", "quality_check"])],
    ["Готовы", by(["ready"])],
  ];
  const todayBookings = bookings.filter((b) => b.status !== "cancelled");
  app.innerHTML = `
    <div class="page-head"><div><div class="eyebrow">Очередь</div><h1>Машины на мойке</h1>
      <p>Статус меняйте кнопкой на карточке. Клиент видит его по своей ссылке.</p></div>
      <div class="head-btns">
        <button class="btn btn-ghost" onclick="voiceOrder()">${icon("mic", 18)} Голосом</button>
        <button class="btn btn-primary" onclick="${shift ? "orderForm()" : "go('shift')"}">${icon("plus", 18)} Заказ</button>
      </div></div>
    ${shift ? "" : `<section class="card ai-off">${icon("alert", 22)}<div><b>Смена закрыта</b><p>Чтобы принимать машины, начните день на странице «Смена».</p></div></section>`}
    <div class="stats">
      ${stat("Ждут", columns[0][1].length, "clock", "blue")}
      ${stat("Моют", columns[1][1].length, "drop", "yellow")}
      ${stat("Готовы", columns[2][1].length, "check", "green")}
      ${stat("Записей сегодня", todayBookings.length, "user", "purple")}
    </div>
    <div class="board">${columns.map(([title, list]) => `
      <section class="card board-col"><div class="card-head"><h2>${title} <span class="count">${list.length}</span></h2></div>
        ${list.length ? list.map(queueCard).join("") : `<p class="muted" style="font-size:14px">Пусто</p>`}</section>`).join("")}
    </div>
    <section class="card">
      <div class="card-head"><h2>Запись онлайн</h2>
        <button class="btn btn-ghost btn-sm" onclick="bookingSettings()">${icon("edit", 15)} Настройки</button></div>
      ${settings.booking_enabled && settings.public_token ? bookingLinkBox(settings) :
        `<p class="muted">Онлайн-запись выключена. Включите её в настройках — клиенты смогут сами выбрать время.</p>`}
      ${bookings.length ? `<div class="fin-list">${bookings.map(bookingRow).join("")}</div>` : ""}
    </section>
    <section class="card">
      <div class="card-head"><h2>Все заказы смены <span class="count">${all.length}</span></h2></div>
      ${all.length ? `<div class="fin-list">${all.slice().reverse().map((o) => `
        <a href="#" class="fin-row order-row" onclick="openOrder(${o.id});return false">
          <div class="grow"><b>№${o.number} ${o.car_number ? "· " + esc(o.car_number) : ""}</b>
            <small>${fmtTime(o.created_at)} · ${o.items.filter((i) => !i.is_cancelled).map((i) => esc(i.service_name)).join(", ")}${o.customer_name ? " · " + esc(o.customer_name) : ""}</small></div>
          ${statusPill(o)} ${payStatusPill(o)} <span class="amt">${money(o.total)}</span></a>`).join("")}</div>`
        : empty("Заказов пока нет", "Нажмите «Заказ» или запишите машину на странице «Смена».")}
    </section>`;
}

function queueCard(o) {
  const i = STATUS_FLOW.indexOf(o.status);
  const next = STATUS_FLOW[i + 1];
  const items = o.items.filter((x) => !x.is_cancelled);
  return `<div class="q-card">
    <div class="q-top"><b>№${o.number}</b> ${plate(o.car_number)} ${statusPill(o)}</div>
    ${o.vehicle || o.customer_name ? `<small class="muted">${esc([o.vehicle, o.customer_name].filter(Boolean).join(" · "))}</small>` : ""}
    <div class="q-items">${items.map((x) => `${esc(x.service_name)} <span class="muted">· ${esc(firstName(x.washer_name))}</span>`).join("<br>")}</div>
    <div class="q-meta">${icon("clock", 13)} ждёт ${o.wait_minutes ?? 0} мин${o.eta_minutes != null && ["waiting", "accepted"].includes(o.status) ? ` · начнут через ~${o.eta_minutes} мин` : ""}
      · ${payStatusPill(o)}</div>
    <div class="q-btns">
      ${next ? `<button class="btn btn-primary btn-sm" onclick="queueNext(${o.id}, '${next}')">${STATUS_NAMES[next]} →</button>` : ""}
      ${o.balance > 0 ? `<button class="btn btn-ghost btn-sm" onclick="openOrder(${o.id})">Оплата</button>` : ""}
      <button class="btn btn-ghost btn-sm" onclick="openOrder(${o.id})">Открыть</button>
    </div>
  </div>`;
}

async function queueNext(id, status) {
  try {
    await api(`/orders/${id}/status`, { method: "POST", json: { status } });
    toast(STATUS_NAMES[status]);
    await renderQueue();
  } catch (e) {
    toast(e.message, "err");
  }
}

// ===================== Онлайн-запись (админ) =====================

function bookingLinkBox(s) {
  const url = `${location.origin}/book.html?w=${encodeURIComponent(s.public_token)}`;
  return `<div class="client-link">
    <img src="/api/public/wash/${encodeURIComponent(s.public_token)}/qr.svg" alt="QR" width="96" height="96">
    <div><p class="muted" style="font-size:13px;margin-bottom:8px">Ссылка для клиентов: выбор услуг и свободного времени.
      Распечатайте QR и повесьте на мойке.</p>
      <button class="btn btn-ghost btn-sm" onclick="copyText('${url}')">${icon("link", 15)} Скопировать ссылку</button>
      <a class="btn btn-ghost btn-sm" href="${url}" target="_blank">Открыть</a></div></div>`;
}

function bookingRow(b) {
  const tone = { booked: "blue", arrived: "green", cancelled: "gray", no_show: "red" }[b.status];
  const label = { booked: "записан", arrived: "приехал", cancelled: "отменил", no_show: "не пришёл" }[b.status];
  return `<div class="fin-row debt-row">
    <div class="grow"><b>${fmtTime(b.starts_at)} · ${esc(b.customer_name)}</b>
      <small><a href="tel:${esc(b.phone)}">${esc(b.phone)}</a>${b.car_number ? " · " + esc(b.car_number) : ""} · ${esc(b.services_text)} · ~${money(b.estimate)}</small></div>
    <span class="pill ${tone}">${label}</span>
    ${b.status === "booked" ? `<div class="debt-btns">
      <button class="btn btn-primary btn-sm" onclick="bookingArrived(${esc(JSON.stringify({ id: b.id, car: b.car_number, name: b.customer_name, phone: b.phone, services: b.service_ids }))})">Приехал</button>
      <button class="btn btn-ghost btn-sm" onclick="bookingStatus(${b.id}, 'no_show')">Не пришёл</button>
      <button class="btn btn-ghost btn-sm" onclick="bookingStatus(${b.id}, 'cancelled')">Отменить</button></div>` : ""}
    ${b.order_id ? `<a href="#" onclick="openOrder(${b.order_id});return false">заказ</a>` : ""}
  </div>`;
}

async function bookingArrived(b) {
  const shift = await api("/shifts/current");
  if (!shift) return toast("Сначала начните день на странице «Смена»", "err");
  await ensureRefs();
  orderForm({
    title: "Клиент по записи", subtitle: "Проверьте услуги и выберите мойщика",
    booking_id: b.id, car_number: b.car, customer_name: b.name, phone: b.phone,
    items: (b.services || "").split(",").filter(Boolean).map((id) => ({ service_id: Number(id) })),
  });
}

async function bookingStatus(id, status) {
  try {
    await api(`/bookings/${id}/status`, { method: "POST", json: { status } });
    await renderQueue();
  } catch (e) {
    toast(e.message, "err");
  }
}

async function bookingSettings() {
  const s = await api("/wash/settings");
  openModal(`${modalHead("Онлайн-запись и мойка", "Клиенты записываются на свободное время сами")}
    <form onsubmit="saveBookingSettings(event)">
      <label class="check"><input type="checkbox" name="booking_enabled" ${s.booking_enabled ? "checked" : ""}> Онлайн-запись включена</label>
      <div class="row">
        <label class="field"><span>Боксов (машин одновременно)</span><input class="input" name="boxes" type="number" min="1" max="20" value="${s.boxes}"></label>
        <label class="field"><span>Длина записи, мин</span><input class="input" name="slot_minutes" type="number" min="15" max="240" step="15" value="${s.slot_minutes}"></label>
      </div>
      <div class="row">
        <label class="field"><span>Открытие</span><input class="input" name="open_time" type="time" value="${s.open_time}"></label>
        <label class="field"><span>Закрытие</span><input class="input" name="close_time" type="time" value="${s.close_time}"></label>
      </div>
      <label class="field"><span>Адрес (видят клиенты)</span><input class="input" name="address" maxlength="200" value="${esc(s.address)}"></label>
      <label class="field"><span>Телефон мойки</span><input class="input" name="phone" maxlength="30" value="${esc(s.phone)}"></label>
      <div class="modal-foot">
        ${s.public_token ? `<button type="button" class="btn btn-ghost" onclick="newBookingLink()">Новая ссылка</button>` : ""}
        <button class="btn btn-primary">Сохранить</button>
      </div>
    </form>`);
}

async function saveBookingSettings(e) {
  e.preventDefault();
  const f = e.target;
  try {
    await api("/wash/settings", { method: "PATCH", json: {
      booking_enabled: f.booking_enabled.checked, boxes: Number(f.boxes.value), slot_minutes: Number(f.slot_minutes.value),
      open_time: f.open_time.value, close_time: f.close_time.value, address: f.address.value.trim(), phone: f.phone.value.trim(),
    } });
    closeModal();
    toast("Сохранено");
    if (page === "queue") renderQueue();
  } catch (err) {
    toast(err.message, "err");
  }
}

function newBookingLink() {
  confirmBox("Новая ссылка?", "Старая ссылка и QR-код перестанут работать — их придётся заменить.", "Сделать новую", async () => {
    await api("/wash/settings/new-link", { method: "POST" });
    closeModal();
    toast("Готово: новая ссылка");
    if (page === "queue") renderQueue();
  });
}

// ===================== Клиенты (CRM) =====================

async function renderCustomers() {
  const list = await api(`/customers?q=${encodeURIComponent(customerQuery)}&segment=${customerSegment}`);
  const all = customerQuery || customerSegment ? await api("/customers") : list;
  const count = (seg) => all.filter((c) => c.segment === seg).length;
  app.innerHTML = `
    <div class="page-head"><div><div class="eyebrow">Клиенты</div><h1>База клиентов</h1>
      <p>Клиент узнаётся по номеру машины: история, средний чек, любимые услуги, личная скидка.</p></div>
      <button class="btn btn-primary" onclick="customerForm()">${icon("plus", 18)} Клиент</button></div>
    <div class="stats">
      ${stat("Всего клиентов", all.length, "users", "blue")}
      ${stat("Постоянные", count("regular"), "check", "green", "3+ визита, были недавно")}
      ${stat("Пропали", count("inactive"), "alert", "red", "не были больше 60 дней")}
      ${stat("Согласны на акции", all.filter((c) => c.marketing_consent).length, "wallet", "purple")}
    </div>
    <section class="card">
      <div class="row" style="align-items:center;flex-wrap:wrap">
        <input class="input" id="custSearch" placeholder="Имя, телефон или номер машины" value="${esc(customerQuery)}"
          oninput="clearTimeout(window._cs); window._cs = setTimeout(() => { customerQuery = this.value; renderCustomers().then(() => { const el = document.getElementById('custSearch'); el.focus(); el.setSelectionRange(el.value.length, el.value.length); }); }, 350)">
        <div class="seg">${SEGMENTS.map(([k, l]) => `<button class="${k === customerSegment ? "on" : ""}" onclick="customerSegment='${k}'; renderCustomers()">${l}</button>`).join("")}</div>
      </div>
      ${list.length ? `<div class="fin-list">${list.map((c) => `
        <a href="#" class="fin-row order-row" onclick="customerCard(${c.id});return false">${avatar(c.name, c.id, 40)}
          <div class="grow"><b>${esc(c.name)} ${c.discount_percent ? `<span class="pill green">−${c.discount_percent}%</span>` : ""}</b>
            <small>${c.phone ? esc(c.phone) + " · " : ""}${c.vehicles.map((v) => esc(v.plate)).join(", ") || "без машины"} · ${c.visits} виз. · ${money(c.total)}${c.last_visit ? " · был " + fmtDate(c.last_visit) : ""}</small></div>
          <span class="pill ${SEGMENT_TONE[c.segment]}">${c.segment_label}</span></a>`).join("")}</div>`
        : empty(customerQuery ? "Никого не нашли" : "Клиентов пока нет", "Клиенты появляются сами из заказов с телефоном и из онлайн-записи. Можно добавить и вручную.")}
    </section>`;
}

function customerForm() {
  openModal(`${modalHead("Новый клиент")}
    <form onsubmit="saveCustomer(event)">
      <div class="row">
        <label class="field"><span>Имя</span><input class="input" name="name" required maxlength="100"></label>
        <label class="field"><span>Телефон</span><input class="input" name="phone" maxlength="30" placeholder="+992…"></label>
      </div>
      <div class="row">
        <label class="field"><span>Номер машины</span><input class="input" name="plate" maxlength="20" placeholder="1234 AB 01"></label>
        <label class="field"><span>Марка и модель</span><input class="input" name="make" maxlength="40" placeholder="Toyota Camry"></label>
      </div>
      <label class="field"><span>Личная скидка, %</span><input class="input" name="discount_percent" type="number" min="0" max="100" value="0"></label>
      <label class="check"><input type="checkbox" name="marketing_consent"> Клиент согласен получать сообщения об акциях</label>
      <div class="modal-foot"><button type="button" class="btn btn-ghost" onclick="closeModal()">Отмена</button>
        <button class="btn btn-primary">Сохранить</button></div>
    </form>`);
}

async function saveCustomer(e) {
  e.preventDefault();
  const f = e.target;
  const [make, ...model] = f.make.value.trim().split(" ");
  try {
    const c = await api("/customers", { method: "POST", json: {
      name: f.name.value.trim(), phone: f.phone.value.trim(), discount_percent: Number(f.discount_percent.value) || 0,
      marketing_consent: f.marketing_consent.checked,
      vehicles: f.plate.value.trim() ? [{ plate: f.plate.value.trim(), make: make || "", model: model.join(" ") }] : [],
    } });
    toast("Клиент добавлен");
    await customerCard(c.id);
    if (page === "customers") renderCustomers();
  } catch (err) {
    toast(err.message, "err");
  }
}

async function customerCard(id) {
  let c;
  try {
    c = await api("/customers/" + id);
  } catch (e) {
    return toast(e.message, "err");
  }
  openModal(`${modalHead(esc(c.name), c.anonymized ? "Данные удалены по просьбе клиента" : `Клиент с ${fmtDate(c.created_at)}`)}
    <div class="stats" style="margin-bottom:14px">
      ${stat("Визитов", c.visits, "car", "blue")}
      ${stat("Всего", money(c.total), "coins", "navy")}
      ${stat("Средний чек", money(c.avg_check), "chart", "green")}
      ${stat("Сегмент", c.segment_label, "user", SEGMENT_TONE[c.segment] === "red" ? "red" : "purple", c.last_visit ? "был " + fmtDate(c.last_visit) : "")}
    </div>
    ${c.favorite_services.length ? `<p class="muted">Любит: ${c.favorite_services.map((f) => `${esc(f.name)} (${f.count})`).join(", ")}</p>` : ""}
    ${c.anonymized ? "" : `
    <form onsubmit="updateCustomer(event, ${c.id})">
      <div class="row">
        <label class="field"><span>Имя</span><input class="input" name="name" maxlength="100" value="${esc(c.name)}"></label>
        <label class="field"><span>Телефон</span><input class="input" name="phone" maxlength="30" value="${esc(c.phone)}"></label>
        <label class="field" style="max-width:120px"><span>Скидка, %</span><input class="input" name="discount_percent" type="number" min="0" max="100" value="${c.discount_percent}"></label>
      </div>
      <label class="field"><span>Заметка</span><input class="input" name="note" maxlength="300" value="${esc(c.note)}" placeholder="Любит без воска, всегда торопится…"></label>
      <label class="check"><input type="checkbox" name="marketing_consent" ${c.marketing_consent ? "checked" : ""}> Согласен получать сообщения об акциях</label>
      <button class="btn btn-ghost btn-sm">${icon("check", 15)} Сохранить</button>
    </form>
    <h3 class="sub-head">Машины</h3>
    <div class="fin-list">${c.vehicles.map((v) => `<div class="fin-row">${plate(v.plate)}<div class="grow"><small>${esc([v.make, v.model, v.color].filter(Boolean).join(" ") || "—")}</small></div></div>`).join("") || `<p class="muted">Нет машин</p>`}</div>
    <form class="of-item" onsubmit="addVehicle(event, ${c.id})">
      <input class="input" name="plate" required minlength="2" maxlength="20" placeholder="Номер машины">
      <input class="input" name="make" maxlength="40" placeholder="Марка">
      <button class="btn btn-ghost btn-sm">${icon("plus", 15)}</button></form>`}
    <h3 class="sub-head">История заказов</h3>
    <div class="fin-list">${c.orders.map((o) => `<a href="#" class="fin-row order-row" onclick="openOrder(${o.id});return false">
      <div class="grow"><b>№${o.number} · ${fmtDate(o.created_at)}</b><small>${o.items.filter((i) => !i.is_cancelled).map((i) => esc(i.service_name)).join(", ")}</small></div>
      ${statusPill(o)} <span class="amt">${money(o.total)}</span></a>`).join("") || `<p class="muted">Заказов пока нет</p>`}</div>
    <div class="modal-foot">
      ${c.anonymized ? "" : `<button class="btn btn-soft-danger" onclick="anonymizeCustomer(${c.id})">Удалить данные клиента</button>`}
      <button class="btn btn-primary" onclick="closeModal()">Готово</button>
    </div>`, true);
}

async function updateCustomer(e, id) {
  e.preventDefault();
  const f = e.target;
  try {
    await api("/customers/" + id, { method: "PATCH", json: {
      name: f.name.value.trim(), phone: f.phone.value.trim(), discount_percent: Number(f.discount_percent.value) || 0,
      note: f.note.value.trim(), marketing_consent: f.marketing_consent.checked } });
    toast("Сохранено");
    await customerCard(id);
    if (page === "customers") renderCustomers();
  } catch (err) {
    toast(err.message, "err");
  }
}

async function addVehicle(e, id) {
  e.preventDefault();
  const f = e.target;
  try {
    await api(`/customers/${id}/vehicles`, { method: "POST", json: { plate: f.plate.value.trim(), make: f.make.value.trim() } });
    await customerCard(id);
  } catch (err) {
    toast(err.message, "err");
  }
}

function anonymizeCustomer(id) {
  confirmBox("Удалить данные клиента?",
    "Имя, телефон, заметки и привязка машин будут стёрты навсегда. Заказы останутся в отчётах без личных данных.",
    "Удалить данные", async () => {
      await api(`/customers/${id}/anonymize`, { method: "POST" });
      closeModal();
      toast("Данные клиента удалены");
      if (page === "customers") renderCustomers();
    });
}

// ===================== Голосовой ввод =====================

let recorder = null;

async function voiceOrder() {
  const shift = await api("/shifts/current");
  if (!shift) return toast("Сначала начните день", "err");
  const canMic = window.isSecureContext && navigator.mediaDevices && window.MediaRecorder;
  openModal(`${modalHead("Заказ голосом", "Скажите: машина, номер, услуга, кто моет, сумма и как оплатили")}
    <p class="voice-example">«Белая Тойота Камри, номер 1234 AB 01, комплексная мойка, моет Фаридун, 80 сомони, наличными»</p>
    ${canMic ? `<button class="mic-btn" id="micBtn" onclick="toggleRecord()">${icon("mic", 40)}<span id="micText">Нажмите и говорите</span></button>`
      : `<p class="voice-warn">${icon("alert", 16)} Микрофон работает только по HTTPS (или на localhost). Напишите команду текстом — результат тот же.</p>`}
    <form onsubmit="voiceText(event)" class="of-item" style="margin-top:14px">
      <input class="input" name="text" minlength="3" maxlength="500" placeholder="…или напишите команду текстом">
      <button class="btn btn-primary btn-sm">Разобрать</button>
    </form>
    <p class="form-note">ИИ только заполняет черновик — заказ сохраните сами после проверки.</p>`);
}

async function toggleRecord() {
  const btn = document.getElementById("micBtn");
  const label = document.getElementById("micText");
  if (recorder && recorder.state === "recording") {
    recorder.stop();
    return;
  }
  let stream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({ audio: true });
  } catch (e) {
    return toast("Нет доступа к микрофону — разрешите его в браузере", "err");
  }
  const chunks = [];
  recorder = new MediaRecorder(stream);
  recorder.ondataavailable = (e) => e.data.size && chunks.push(e.data);
  recorder.onstop = async () => {
    stream.getTracks().forEach((t) => t.stop());
    btn.classList.remove("rec");
    btn.disabled = true;
    label.textContent = "ИИ слушает запись…";
    const blob = new Blob(chunks, { type: recorder.mimeType || "audio/webm" });
    const fd = new FormData();
    fd.append("audio", blob, "voice." + ((recorder.mimeType || "").includes("mp4") ? "mp4" : "webm"));
    try {
      voiceDraft(await api("/ai/voice", { method: "POST", body: fd }));
    } catch (err) {
      toast(err.message, "err");
      btn.disabled = false;
      label.textContent = "Нажмите и говорите";
    }
  };
  recorder.start();
  btn.classList.add("rec");
  label.textContent = "Говорите… нажмите ещё раз, чтобы закончить";
}

async function voiceText(e) {
  e.preventDefault();
  const text = e.target.text.value.trim();
  if (text.length < 3) return;
  e.submitter && (e.submitter.disabled = true);
  try {
    voiceDraft(await api("/ai/voice-text", { method: "POST", json: { text } }));
  } catch (err) {
    toast(err.message, "err");
    e.submitter && (e.submitter.disabled = false);
  }
}

function voiceDraft(d) {
  orderForm({
    title: "Проверьте заказ", subtitle: "Заполнено по голосу — исправьте, если ИИ ошибся",
    transcript: d.transcript, warnings: d.warnings, car_number: d.car_number, make: d.make, model: d.model,
    color: d.color, customer_name: d.customer_name, phone: d.phone, comment: d.comment,
    items: d.items.map((i) => ({ service_id: i.service_id, washer_id: i.washer_id })),
    discount: d.discount || null, status: "done",
    payments: d.payment && d.payment !== "debt" && d.total > 0 ? [{ method: d.payment, amount: d.total }] : [],
  });
}
