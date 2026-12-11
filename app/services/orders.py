"""Заказы, очередь и оплаты.

Заказ — одна машина: одна или несколько услуг (строки Record), у каждой свой исполнитель.
Статус обслуживания (очередь) и оплата хранятся отдельно: машину можно выдать в долг
и можно оплатить заранее. Деньги — только в таблице payments (возврат = оплата с минусом),
поэтому одна операция никогда не учитывается дважды."""
import math
import secrets

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload, selectinload

from app.core import clock
from app.models import Booking, CarWash, Order, OrderEvent, Payment, Record, Shift, User
from app.repositories import records as records_repo
from app.repositories import shifts as shifts_repo
from app.schemas.orders import (
    METHOD_LABELS, PAYMENT_LABELS, STATUS_LABELS, OrderIn, PaymentIn, RefundIn,
)
from app.services import audit
from app.services import customers as customers_service
from app.services import prices as prices_service
from app.services import washers as washers_service

ACTIVE = ("waiting", "accepted", "in_progress", "quality_check", "ready")   # машина ещё на мойке
QUEUE_STEPS = ["waiting", "accepted", "in_progress", "quality_check", "ready", "done"]


def new_token() -> str:
    return secrets.token_urlsafe(16)


# ---------- Чтение ----------

def _load(db: Session, wash_id: int, order_id: int) -> Order:
    order = db.scalar(
        select(Order)
        .options(selectinload(Order.items).joinedload(Record.washer), selectinload(Order.payments),
                 joinedload(Order.customer), joinedload(Order.vehicle))
        .where(Order.id == order_id, Order.wash_id == wash_id)
    )
    if order is None:
        raise HTTPException(404, "Заказ не найден")
    return order


def _orders_query(wash_id: int):
    return (select(Order)
            .options(selectinload(Order.items).joinedload(Record.washer), selectinload(Order.payments),
                     joinedload(Order.customer), joinedload(Order.vehicle))
            .where(Order.wash_id == wash_id))


def vehicle_text(order: Order) -> str:
    v = order.vehicle
    if not v:
        return ""
    return ", ".join(x for x in [" ".join(x for x in [v.make, v.model] if x), v.color] if x)


def to_out(order: Order, wait: int | None = None, eta: int | None = None) -> dict:
    customer = order.customer
    return {
        "id": order.id, "number": order.number, "shift_id": order.shift_id, "status": order.status,
        "status_label": STATUS_LABELS[order.status], "car_number": order.car_number,
        "vehicle": vehicle_text(order), "customer_id": order.customer_id,
        "customer_name": customer.name if customer else "", "customer_phone": customer.phone if customer else "",
        "discount": order.discount, "comment": order.comment, "cancel_reason": order.cancel_reason,
        "total": order.total, "paid": order.paid, "balance": order.balance,
        "payment_status": order.payment_status, "payment_label": PAYMENT_LABELS[order.payment_status],
        "public_token": order.public_token, "items": order.items, "payments": order.payments,
        "created_at": order.created_at, "updated_at": order.updated_at,
        "wait_minutes": wait, "eta_minutes": eta,
    }


def _durations(db: Session, wash_id: int) -> dict[str, int]:
    from app.models import Service
    return {s.name: s.duration_minutes for s in db.scalars(select(Service).where(Service.wash_id == wash_id))}


def _queue_times(db: Session, wash_id: int, orders: list[Order]) -> dict[int, tuple[int, int | None]]:
    """Сколько машина ждёт и примерно через сколько минут начнут мыть.
    Простая оценка: машины впереди делим на число боксов."""
    wash = db.get(CarWash, wash_id)
    boxes = max(wash.boxes if wash else 1, 1)
    dur = _durations(db, wash_id)
    now = clock.now()
    times, ahead = {}, 0
    for o in sorted((o for o in orders if o.status in ACTIVE), key=lambda o: o.created_at):
        minutes = sum(dur.get(r.service_name, 30) for r in o.active_items) or 30
        wait = max(int((now - o.created_at).total_seconds() // 60), 0)
        eta = math.ceil(ahead / boxes) if o.status in ("waiting", "accepted") else None
        times[o.id] = (wait, eta)
        if o.status in ("waiting", "accepted", "in_progress"):
            ahead += minutes
    return times


def list_orders(db: Session, admin: User, scope: str = "active", shift_id: int | None = None) -> list[dict]:
    """scope=active — очередь (кто ещё на мойке); shift — все заказы смены."""
    stmt = _orders_query(admin.wash_id)
    if scope == "active":
        stmt = stmt.where(Order.status.in_(ACTIVE))
    else:
        if shift_id is None:
            shift = shifts_repo.get_open_shift(db, admin.wash_id)
            if shift is None:
                return []
            shift_id = shift.id
        stmt = stmt.where(Order.shift_id == shift_id)
    orders = list(db.scalars(stmt.order_by(Order.created_at)).unique())
    times = _queue_times(db, admin.wash_id, orders)
    return [to_out(o, *times.get(o.id, (None, None))) for o in orders]


def get_detail(db: Session, admin: User, order_id: int) -> dict:
    order = _load(db, admin.wash_id, order_id)
    events = db.scalars(select(OrderEvent).options(joinedload(OrderEvent.user))
                        .where(OrderEvent.order_id == order.id).order_by(OrderEvent.id)).all()
    out = to_out(order)
    out["events"] = [{"status": e.status, "label": STATUS_LABELS.get(e.status, e.status), "note": e.note,
                      "user_name": e.user.full_name if e.user else None, "created_at": e.created_at}
                     for e in events]
    return out


def list_debts(db: Session, admin: User) -> list[dict]:
    """Должники: заказы, оплаченные не полностью (кроме отменённых)."""
    unpaid = (select(Order.id)
              .join(Record, (Record.order_id == Order.id) & (Record.is_cancelled.is_(False)))
              .where(Order.wash_id == admin.wash_id, Order.status != "cancelled")
              .group_by(Order.id)
              .having(func.sum(Record.price) > select(func.coalesce(func.sum(Payment.amount), 0))
                      .where(Payment.order_id == Order.id).correlate(Order).scalar_subquery()))
    orders = db.scalars(_orders_query(admin.wash_id).where(Order.id.in_(unpaid))
                        .order_by(Order.created_at)).unique().all()
    return [to_out(o) for o in orders]


# ---------- Создание ----------

def _open_shift(db: Session, wash_id: int) -> Shift:
    shift = shifts_repo.get_open_shift(db, wash_id)
    if shift is None:
        raise HTTPException(400, "Сначала начните день (откройте смену)")
    return shift


def _split_discount(prices: list[int], discount: int) -> list[int]:
    """Скидку делим между услугами пропорционально цене; копейки-остаток — на последнюю."""
    total = sum(prices)
    if discount <= 0 or total == 0:
        return prices
    parts = [discount * p // total for p in prices]
    parts[-1] += discount - sum(parts)
    return [p - d for p, d in zip(prices, parts)]


def _next_number(db: Session, wash_id: int) -> int:
    return (db.scalar(select(func.max(Order.number)).where(Order.wash_id == wash_id)) or 1000) + 1


def _event(db: Session, order: Order, status: str, user: User | None, note: str = "") -> None:
    db.add(OrderEvent(order_id=order.id, status=status, user_id=user.id if user else None, note=note))


def create_order(db: Session, admin: User, data: OrderIn, client_key: str | None = None) -> Order:
    if client_key:  # повторная отправка того же запроса — возвращаем уже созданный заказ
        existing = records_repo.get_by_client_key(db, admin.wash_id, client_key)
        if existing is not None and existing.order_id:
            return _load(db, admin.wash_id, existing.order_id)
    shift = _open_shift(db, admin.wash_id)

    lines = []
    for item in data.items:
        washer = washers_service.get_or_404(db, admin.wash_id, item.washer_id)
        if not washer.is_active:
            raise HTTPException(400, f"Мойщик {washer.full_name} отключён")
        lines.append((prices_service.get_or_404(db, admin.wash_id, item.service_id), washer))

    plate = customers_service.norm_plate(data.car_number)
    vehicle = customers_service.find_or_create_vehicle(db, admin.wash_id, plate, make=data.make,
                                                       model=data.model, color=data.color) if plate else None
    customer = None
    if data.customer_id is not None:
        customer = customers_service.get_or_404(db, admin.wash_id, data.customer_id)
    elif vehicle is not None and vehicle.customer_id:
        customer = customers_service.get_or_404(db, admin.wash_id, vehicle.customer_id)
    elif data.customer_name.strip() or data.phone.strip():
        customer = customers_service.find_or_create_customer(db, admin.wash_id, data.customer_name, data.phone)
    if customer is not None and customer.anonymized_at:
        customer = None
    if vehicle is not None and customer is not None and vehicle.customer_id is None:
        vehicle.customer_id = customer.id

    list_prices = [service.price for service, _ in lines]
    discount = data.discount
    if discount is None:  # не указали — личная скидка клиента
        discount = round(sum(list_prices) * customer.discount_percent / 100) if customer else 0
    if discount > sum(list_prices):
        raise HTTPException(400, "Скидка больше суммы заказа")
    prices = _split_discount(list_prices, discount)
    total = sum(prices)
    if sum(p.amount for p in data.payments) > total:
        raise HTTPException(400, f"Оплата больше суммы заказа ({total} сом.)")

    order = Order(wash_id=admin.wash_id, number=_next_number(db, admin.wash_id), shift_id=shift.id,
                  customer_id=customer.id if customer else None, vehicle_id=vehicle.id if vehicle else None,
                  car_number=data.car_number.strip().upper(), status=data.status, discount=discount,
                  comment=data.comment.strip(), public_token=new_token(), created_by_id=admin.id)
    db.add(order)
    db.flush()

    pay_kind = _payment_kind(data.payments, total)
    for i, ((service, washer), price) in enumerate(zip(lines, prices)):
        db.add(Record(wash_id=admin.wash_id, shift_id=shift.id, order_id=order.id, washer_id=washer.id,
                      service_id=service.id, service_name=service.name, service_kind=service.kind,
                      list_price=service.price, price=price, percent=washer.percent,
                      car_number=order.car_number, payment=pay_kind, client_key=client_key if i == 0 else None))
    for p in data.payments:
        db.add(Payment(wash_id=admin.wash_id, order_id=order.id, shift_id=shift.id, method=p.method,
                       amount=p.amount, user_id=admin.id))
    _event(db, order, data.status, admin, "заказ создан")
    if data.booking_id is not None:
        booking = db.scalar(select(Booking).where(Booking.id == data.booking_id, Booking.wash_id == admin.wash_id))
        if booking is None:
            raise HTTPException(404, "Запись не найдена")
        booking.status, booking.order_id = "arrived", order.id
    if discount:
        audit.log(db, admin, "order_discount", f"заказ №{order.number}: скидка {discount} сом.", discount,
                  shift_id=shift.id)
    try:
        db.commit()
    except IntegrityError:
        # Два админа одновременно взяли один номер заказа, или тот же Idempotency-Key пришёл дважды
        db.rollback()
        if client_key:
            existing = records_repo.get_by_client_key(db, admin.wash_id, client_key)
            if existing is not None and existing.order_id:
                return _load(db, admin.wash_id, existing.order_id)
        raise HTTPException(409, "Не удалось создать заказ — нажмите ещё раз")
    db.expire(order)
    return _load(db, admin.wash_id, order.id)


def _payment_kind(payments: list[PaymentIn], total: int) -> str:
    """Поле records.payment (для старых отчётов): как в целом оплатили заказ."""
    paid = sum(p.amount for p in payments)
    if paid < total:
        return "debt"
    methods = {p.method for p in payments}
    return methods.pop() if len(methods) == 1 else "mixed"


def quick_order(db: Session, admin: User, washer_id: int, service_id: int, car_number: str, payment: str,
                client_key: str | None) -> Record:
    """Быстрая запись «в 2 клика»: один мойщик, одна услуга, машина уже помыта (статус «выдан»).
    payment = cash / transfer / qr — оплачено сразу; debt — в долг."""
    if payment == "debt" and not customers_service.norm_plate(car_number):
        raise HTTPException(400, "Для долга укажите номер машины — иначе не найдём, кто должен")
    service = prices_service.get_or_404(db, admin.wash_id, service_id)
    data = OrderIn(items=[{"service_id": service_id, "washer_id": washer_id}], car_number=car_number,
                   status="done", discount=0,
                   payments=[] if payment == "debt" else [{"method": payment, "amount": service.price}])
    order = create_order(db, admin, data, client_key)
    return order.items[0]


# ---------- Изменения ----------

def _editable(db: Session, order: Order) -> None:
    """Состав и статус заказа меняем только в открытой смене этого заказа (закрытая — финансовый документ)."""
    if order.status == "cancelled":
        raise HTTPException(400, "Заказ отменён")
    shift = db.get(Shift, order.shift_id)
    if shift.closed_at is not None:
        raise HTTPException(400, "Смена этого заказа закрыта — менять нельзя (оплату долга принять можно)")


def set_status(db: Session, admin: User, order_id: int, status: str, note: str = "") -> Order:
    order = _load(db, admin.wash_id, order_id)
    _editable(db, order)
    if order.status != status:
        order.status, order.updated_at = status, clock.now()
        _event(db, order, status, admin, note)
        db.commit()
    return _load(db, admin.wash_id, order.id)


def add_item(db: Session, admin: User, order_id: int, service_id: int, washer_id: int) -> Order:
    """Дополнительная услуга к заказу (без скидки)."""
    order = _load(db, admin.wash_id, order_id)
    _editable(db, order)
    service = prices_service.get_or_404(db, admin.wash_id, service_id)
    washer = washers_service.get_or_404(db, admin.wash_id, washer_id)
    if not washer.is_active:
        raise HTTPException(400, "Этот мойщик отключён")
    db.add(Record(wash_id=admin.wash_id, shift_id=order.shift_id, order_id=order.id, washer_id=washer.id,
                  service_id=service.id, service_name=service.name, service_kind=service.kind,
                  list_price=service.price, price=service.price, percent=washer.percent,
                  car_number=order.car_number, payment="debt" if order.balance + service.price > 0 else "cash"))
    order.updated_at = clock.now()
    _event(db, order, order.status, admin, f"добавлена услуга: {service.name}")
    db.commit()
    db.expire(order)
    return _load(db, admin.wash_id, order.id)


def remove_item(db: Session, admin: User, order_id: int, record_id: int) -> Order:
    order = _load(db, admin.wash_id, order_id)
    _editable(db, order)
    item = next((r for r in order.active_items if r.id == record_id), None)
    if item is None:
        raise HTTPException(404, "Услуга не найдена в заказе")
    if len(order.active_items) == 1:
        raise HTTPException(400, "Это последняя услуга — отмените заказ целиком")
    if order.paid > order.total - item.price:
        raise HTTPException(400, "Клиент уже заплатил больше, чем останется — сначала оформите возврат")
    item.is_cancelled = True
    order.updated_at = clock.now()
    _event(db, order, order.status, admin, f"убрана услуга: {item.service_name}")
    audit.log(db, admin, "order_item_removed", f"заказ №{order.number}: {item.service_name}", item.price,
              shift_id=order.shift_id)
    db.commit()
    db.expire(order)
    return _load(db, admin.wash_id, order.id)


def add_payment(db: Session, admin: User, order_id: int, data: PaymentIn) -> Order:
    """Оплата (в т. ч. частичная, в т. ч. долга из прошлой смены). Деньги — в кассу текущей смены."""
    order = _load(db, admin.wash_id, order_id)
    if order.status == "cancelled":
        raise HTTPException(400, "Заказ отменён")
    if data.amount > order.balance:
        raise HTTPException(400, f"Осталось оплатить только {order.balance} сом.")
    shift = shifts_repo.get_open_shift(db, admin.wash_id)
    if data.method == "cash" and shift is None:
        raise HTTPException(400, "Чтобы принять наличные, сначала начните день")
    db.add(Payment(wash_id=admin.wash_id, order_id=order.id, shift_id=shift.id if shift else None,
                   method=data.method, amount=data.amount, user_id=admin.id))
    order.updated_at = clock.now()
    if order.shift_id != (shift.id if shift else None):
        audit.log(db, admin, "debt_paid", f"заказ №{order.number}, {order.car_number}, {METHOD_LABELS[data.method]}",
                  data.amount)
    db.commit()
    db.expire(order)
    return _load(db, admin.wash_id, order.id)


def refund(db: Session, admin: User, order_id: int, data: RefundIn) -> Order:
    """Возврат денег клиенту: оплата с минусом. Вернуть можно не больше, чем оплачено этим способом."""
    order = _load(db, admin.wash_id, order_id)
    paid_by_method = sum(p.amount for p in order.payments if p.method == data.method)
    if data.amount > paid_by_method:
        raise HTTPException(400, f"Способом «{METHOD_LABELS[data.method]}» оплачено только {paid_by_method} сом.")
    shift = shifts_repo.get_open_shift(db, admin.wash_id)
    if data.method == "cash" and shift is None:
        raise HTTPException(400, "Вернуть наличные можно только в открытую смену")
    db.add(Payment(wash_id=admin.wash_id, order_id=order.id, shift_id=shift.id if shift else None,
                   method=data.method, amount=-data.amount, note=data.reason, user_id=admin.id))
    order.updated_at = clock.now()
    audit.log(db, admin, "order_refund", f"заказ №{order.number}: {data.reason}", data.amount)
    db.commit()
    db.expire(order)
    return _load(db, admin.wash_id, order.id)


def cancel(db: Session, admin: User, order_id: int, reason: str) -> Order:
    """Отмена заказа с причиной. Всё, что клиент заплатил, автоматически возвращается тем же способом."""
    order = _load(db, admin.wash_id, order_id)
    _editable(db, order)
    shift = shifts_repo.get_open_shift(db, admin.wash_id)
    by_method: dict[str, int] = {}
    for p in order.payments:
        by_method[p.method] = by_method.get(p.method, 0) + p.amount
    for method, amount in by_method.items():
        if amount > 0:
            db.add(Payment(wash_id=admin.wash_id, order_id=order.id, shift_id=shift.id if shift else None,
                           method=method, amount=-amount, note=f"возврат: {reason}", user_id=admin.id))
    total_before = order.total
    order.status, order.cancel_reason, order.updated_at = "cancelled", reason, clock.now()
    for item in order.items:
        item.is_cancelled = True
    _event(db, order, "cancelled", admin, reason)
    audit.log(db, admin, "order_cancelled", f"заказ №{order.number}, {order.car_number or 'без номера'}: {reason}",
              total_before, shift_id=order.shift_id)
    db.commit()
    db.expire(order)
    return _load(db, admin.wash_id, order.id)


def delete_quick_record(db: Session, admin: User, record_id: int) -> None:
    """Кнопка «удалить машину» на экране смены = отмена её заказа с возвратом денег.
    Запись остаётся в базе (отменённой) и в журнале — так видно, что и кто удалял."""
    record = records_repo.get_record(db, admin.wash_id, record_id)
    if record is None or record.is_cancelled:
        raise HTTPException(404, "Запись не найдена")
    shift = db.get(Shift, record.shift_id)
    if shift.closed_at is not None:
        raise HTTPException(400, "Смена закрыта — записи менять нельзя")
    order = _load(db, admin.wash_id, record.order_id)
    if len(order.active_items) > 1:
        raise HTTPException(400, "В заказе несколько услуг — откройте заказ и уберите услугу там")
    pay = {"cash": "наличные", "transfer": "перевод", "qr": "QR", "debt": "в долг", "mixed": "смешанная"}
    details = (f"{record.service_name}, {record.washer.full_name}, {pay.get(record.payment, record.payment)}, "
               f"номер: {record.car_number or 'нет'}")
    audit.log(db, admin, "record_deleted", details, record.price, shift_id=shift.id)
    cancel(db, admin, order.id, "удалено с экрана смены")


# ---------- Ссылка клиента: статус и электронный чек ----------

def public_status(db: Session, token: str) -> dict:
    order = db.scalar(select(Order).options(selectinload(Order.items), selectinload(Order.payments))
                      .where(Order.public_token == token))
    if order is None:
        raise HTTPException(404, "Заказ не найден")
    wash = db.get(CarWash, order.wash_id)
    position, eta = None, None
    if order.status in ACTIVE:
        active = db.scalars(_orders_query(order.wash_id).where(Order.status.in_(ACTIVE))).unique().all()
        times = _queue_times(db, order.wash_id, list(active))
        eta = times.get(order.id, (None, None))[1]
        if order.status in ("waiting", "accepted"):
            position = 1 + sum(1 for o in active if o.status in ("waiting", "accepted") and o.created_at < order.created_at)
    current = QUEUE_STEPS.index(order.status) if order.status in QUEUE_STEPS else -1
    return {
        "wash_name": wash.name, "wash_address": wash.address, "wash_phone": wash.phone,
        "number": order.number, "status": order.status, "status_label": STATUS_LABELS[order.status],
        "steps": [{"status": s, "label": STATUS_LABELS[s], "done": i <= current} for i, s in enumerate(QUEUE_STEPS)],
        "queue_position": position, "eta_minutes": eta, "car_number": order.car_number,
        "items": [{"name": r.service_name, "list_price": r.list_price or r.price, "price": r.price}
                  for r in order.active_items],
        "discount": order.discount, "total": order.total, "paid": order.paid, "balance": order.balance,
        "payment_label": PAYMENT_LABELS[order.payment_status],
        "payments": [{"method": METHOD_LABELS.get(p.method, p.method), "amount": p.amount,
                      "created_at": p.created_at} for p in order.payments],
        "created_at": order.created_at, "updated_at": order.updated_at,
    }
