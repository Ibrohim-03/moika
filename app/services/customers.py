"""CRM: клиенты, их машины, история и сегменты.

Персональные данные (имя, телефон, номер машины) видит только админ своей мойки.
По просьбе клиента данные можно обезличить: статистика заказов останется, имя и телефон — нет."""
import re
from datetime import timedelta

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core import clock
from app.models import Customer, Order, Record, User, Vehicle
from app.schemas.orders import CustomerIn, CustomerUpdate, VehicleIn
from app.services import audit

SEGMENT_LABELS = {"new": "Новый", "regular": "Постоянный", "occasional": "Иногда", "inactive": "Пропал"}
REGULAR_VISITS = 3      # от стольких визитов — постоянный
REGULAR_DAYS = 45       # ...если был за последние 45 дней
INACTIVE_DAYS = 60      # не был дольше — «пропал»
NEW_DAYS = 30           # первый визит недавно — новый


def norm_plate(plate: str) -> str:
    """«1234 ab 01» → «1234AB01»: так один номер не превратится в разные машины."""
    return re.sub(r"[\s\-]+", "", plate or "").upper()


def norm_phone(phone: str) -> str:
    """Один номер — одна запись, как его ни напиши:
    «+992 93 512-44-10», «992935124410» и «93 512 44 10» → «+992935124410».
    Местный номер из 9 цифр дополняем кодом Таджикистана 992."""
    digits = re.sub(r"\D", "", phone or "")
    if len(digits) == 9:
        digits = "992" + digits
    return "+" + digits if digits else ""


# ---------- Поиск и создание ----------

def get_or_404(db: Session, wash_id: int, customer_id: int) -> Customer:
    customer = db.scalar(select(Customer).where(Customer.id == customer_id, Customer.wash_id == wash_id))
    if customer is None:
        raise HTTPException(404, "Клиент не найден")
    return customer


def find_vehicle(db: Session, wash_id: int, plate: str) -> Vehicle | None:
    plate = norm_plate(plate)
    if not plate:
        return None
    return db.scalar(select(Vehicle).where(Vehicle.wash_id == wash_id, Vehicle.plate == plate))


def find_or_create_vehicle(db: Session, wash_id: int, plate: str, **info) -> Vehicle | None:
    """Машина по номеру. Новую создаём; марку и цвет дописываем, если раньше их не знали."""
    plate = norm_plate(plate)
    if not plate:
        return None
    vehicle = find_vehicle(db, wash_id, plate)
    if vehicle is None:
        vehicle = Vehicle(wash_id=wash_id, plate=plate)
        db.add(vehicle)
    for key in ("make", "model", "color"):
        value = (info.get(key) or "").strip()
        if value and not getattr(vehicle, key):
            setattr(vehicle, key, value)
    db.flush()
    return vehicle


def find_by_phone(db: Session, wash_id: int, phone: str) -> Customer | None:
    phone = norm_phone(phone)
    if len(phone.lstrip("+")) < 5:
        return None
    return db.scalar(select(Customer).where(Customer.wash_id == wash_id, Customer.phone == phone,
                                            Customer.anonymized_at.is_(None)))


def find_or_create_customer(db: Session, wash_id: int, name: str = "", phone: str = "",
                            consent: bool = False) -> Customer | None:
    customer = find_by_phone(db, wash_id, phone)
    if customer is None and (name.strip() or phone.strip()):
        customer = Customer(wash_id=wash_id, name=name.strip() or "Клиент", phone=norm_phone(phone))
        db.add(customer)
    if customer is not None and consent and not customer.marketing_consent:
        customer.marketing_consent, customer.consent_at = True, clock.now()
    db.flush()
    return customer


# ---------- Статистика и сегменты ----------

def _stats(db: Session, wash_id: int, customer_ids: list[int]) -> dict[int, dict]:
    """Визиты, сумма, последний визит по клиентам — одним запросом (без N+1)."""
    if not customer_ids:
        return {}
    order_totals = (
        select(Order.id, Order.customer_id, Order.created_at, func.coalesce(func.sum(Record.price), 0).label("total"))
        .join(Record, (Record.order_id == Order.id) & (Record.is_cancelled.is_(False)))
        .where(Order.wash_id == wash_id, Order.customer_id.in_(customer_ids), Order.status != "cancelled")
        .group_by(Order.id)
        .subquery()
    )
    rows = db.execute(
        select(order_totals.c.customer_id, func.count(order_totals.c.id), func.sum(order_totals.c.total),
               func.max(order_totals.c.created_at), func.min(order_totals.c.created_at))
        .group_by(order_totals.c.customer_id)
    ).all()
    return {cid: {"visits": visits, "total": int(total or 0), "last": last, "first": first}
            for cid, visits, total, last, first in rows}


def segment(visits: int, last, first) -> str:
    now = clock.now()
    if visits == 0 or (first and now - first <= timedelta(days=NEW_DAYS) and visits < REGULAR_VISITS):
        return "new"
    if last and now - last > timedelta(days=INACTIVE_DAYS):
        return "inactive"
    if visits >= REGULAR_VISITS and last and now - last <= timedelta(days=REGULAR_DAYS):
        return "regular"
    return "occasional"


def _vehicles(db: Session, wash_id: int, customer_ids: list[int]) -> dict[int, list[Vehicle]]:
    result: dict[int, list[Vehicle]] = {}
    if customer_ids:
        for v in db.scalars(select(Vehicle).where(Vehicle.wash_id == wash_id, Vehicle.customer_id.in_(customer_ids))
                            .order_by(Vehicle.id)):
            result.setdefault(v.customer_id, []).append(v)
    return result


def to_out(customer: Customer, stats: dict | None, vehicles: list[Vehicle]) -> dict:
    s = stats or {"visits": 0, "total": 0, "last": None, "first": None}
    seg = segment(s["visits"], s["last"], s["first"])
    return {
        "id": customer.id, "name": customer.name, "phone": customer.phone,
        "discount_percent": customer.discount_percent, "marketing_consent": customer.marketing_consent,
        "note": customer.note, "anonymized": customer.anonymized_at is not None,
        "vehicles": vehicles, "visits": s["visits"], "total": s["total"],
        "avg_check": round(s["total"] / s["visits"]) if s["visits"] else 0,
        "last_visit": s["last"], "segment": seg, "segment_label": SEGMENT_LABELS[seg],
        "created_at": customer.created_at,
    }


def list_customers(db: Session, admin: User, q: str = "", segment_filter: str = "", limit: int = 200) -> list[dict]:
    """Поиск по имени, телефону и номеру машины + фильтр по сегменту."""
    stmt = select(Customer).where(Customer.wash_id == admin.wash_id, Customer.anonymized_at.is_(None))
    customers = list(db.scalars(stmt.order_by(Customer.id.desc()).limit(5000)))
    q = q.strip()
    if q:
        # Имя сравниваем в Python: SQLite не умеет «без учёта регистра» для кириллицы («фари» ≠ «Фари»)
        needle, plate, phone = q.casefold(), norm_plate(q), norm_phone(q).lstrip("+")
        by_plate = set(db.scalars(select(Vehicle.customer_id).where(
            Vehicle.wash_id == admin.wash_id, Vehicle.plate.contains(plate)))) if plate else set()
        customers = [c for c in customers
                     if needle in c.name.casefold() or c.id in by_plate
                     or (len(phone) >= 3 and phone in c.phone)]
    ids = [c.id for c in customers]
    stats, vehicles = _stats(db, admin.wash_id, ids), _vehicles(db, admin.wash_id, ids)
    rows = [to_out(c, stats.get(c.id), vehicles.get(c.id, [])) for c in customers]
    if segment_filter:
        rows = [r for r in rows if r["segment"] == segment_filter]
    rows.sort(key=lambda r: (r["last_visit"] is None, -(r["last_visit"].timestamp() if r["last_visit"] else 0)))
    return rows[:limit]


def customer_detail(db: Session, admin: User, customer_id: int, order_to_out) -> dict:
    customer = get_or_404(db, admin.wash_id, customer_id)
    out = to_out(customer, _stats(db, admin.wash_id, [customer.id]).get(customer.id),
                 _vehicles(db, admin.wash_id, [customer.id]).get(customer.id, []))
    favorites = db.execute(
        select(Record.service_name, func.count(Record.id))
        .join(Order, Order.id == Record.order_id)
        .where(Order.customer_id == customer.id, Order.status != "cancelled", Record.is_cancelled.is_(False))
        .group_by(Record.service_name).order_by(func.count(Record.id).desc()).limit(3)
    ).all()
    out["favorite_services"] = [{"name": name, "count": count} for name, count in favorites]
    orders = db.scalars(
        select(Order).options(selectinload(Order.items).joinedload(Record.washer), selectinload(Order.payments))
        .where(Order.customer_id == customer.id).order_by(Order.created_at.desc()).limit(50)
    ).all()
    out["orders"] = [order_to_out(o) for o in orders]
    return out


def lookup_plate(db: Session, admin: User, plate: str) -> dict:
    vehicle = find_vehicle(db, admin.wash_id, plate)
    customer = None
    if vehicle and vehicle.customer_id:
        c = db.get(Customer, vehicle.customer_id)
        if c and c.anonymized_at is None:
            customer = to_out(c, _stats(db, admin.wash_id, [c.id]).get(c.id),
                              _vehicles(db, admin.wash_id, [c.id]).get(c.id, []))
    return {"known": vehicle is not None, "vehicle": vehicle, "customer": customer}


# ---------- Изменения ----------

def create_customer(db: Session, admin: User, data: CustomerIn) -> dict:
    phone = norm_phone(data.phone)
    if phone and find_by_phone(db, admin.wash_id, phone):
        raise HTTPException(409, "Клиент с таким телефоном уже есть")
    customer = Customer(wash_id=admin.wash_id, name=data.name.strip(), phone=phone,
                        discount_percent=data.discount_percent, marketing_consent=data.marketing_consent,
                        consent_at=clock.now() if data.marketing_consent else None, note=data.note)
    db.add(customer)
    db.flush()
    for v in data.vehicles:
        _attach_vehicle(db, admin.wash_id, customer, v)
    db.commit()
    return to_out(customer, None, _vehicles(db, admin.wash_id, [customer.id]).get(customer.id, []))


def update_customer(db: Session, admin: User, customer_id: int, data: CustomerUpdate) -> dict:
    customer = get_or_404(db, admin.wash_id, customer_id)
    if customer.anonymized_at:
        raise HTTPException(400, "Данные клиента удалены — изменить нельзя")
    changes = data.model_dump(exclude_unset=True)
    if "phone" in changes:
        changes["phone"] = norm_phone(changes["phone"])
        other = find_by_phone(db, admin.wash_id, changes["phone"])
        if other and other.id != customer.id:
            raise HTTPException(409, "Клиент с таким телефоном уже есть")
    if changes.get("marketing_consent") and not customer.marketing_consent:
        customer.consent_at = clock.now()
    if "discount_percent" in changes and changes["discount_percent"] != customer.discount_percent:
        audit.log(db, admin, "customer_discount",
                  f"{customer.name}: скидка {customer.discount_percent}% → {changes['discount_percent']}%")
    for key, value in changes.items():
        setattr(customer, key, value)
    db.commit()
    return to_out(customer, _stats(db, admin.wash_id, [customer.id]).get(customer.id),
                  _vehicles(db, admin.wash_id, [customer.id]).get(customer.id, []))


def _attach_vehicle(db: Session, wash_id: int, customer: Customer, data: VehicleIn) -> Vehicle:
    vehicle = find_or_create_vehicle(db, wash_id, data.plate, make=data.make, model=data.model, color=data.color)
    if vehicle.customer_id and vehicle.customer_id != customer.id:
        raise HTTPException(409, f"Машина {vehicle.plate} уже записана на другого клиента")
    vehicle.customer_id = customer.id
    # Прошлые заказы этой машины без клиента — теперь в его истории
    db.execute(Order.__table__.update()
               .where(Order.vehicle_id == vehicle.id, Order.customer_id.is_(None))
               .values(customer_id=customer.id))
    return vehicle


def add_vehicle(db: Session, admin: User, customer_id: int, data: VehicleIn) -> Vehicle:
    customer = get_or_404(db, admin.wash_id, customer_id)
    vehicle = _attach_vehicle(db, admin.wash_id, customer, data)
    db.commit()
    return vehicle


def anonymize(db: Session, admin: User, customer_id: int) -> None:
    """Клиент попросил удалить его данные: стираем имя, телефон, заметки, отвязываем машины.
    Заказы остаются (это финансовая история мойки), но уже без личных данных."""
    customer = get_or_404(db, admin.wash_id, customer_id)
    audit.log(db, admin, "customer_anonymized", f"клиент №{customer.id}")
    customer.name, customer.phone, customer.note = f"Клиент №{customer.id} (данные удалены)", "", ""
    customer.marketing_consent, customer.consent_at, customer.discount_percent = False, None, 0
    customer.anonymized_at = clock.now()
    db.execute(Vehicle.__table__.update().where(Vehicle.customer_id == customer.id).values(customer_id=None))
    db.commit()
