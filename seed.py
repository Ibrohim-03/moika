"""
Заполняет базу демо-данными: мойка, админ, мойщики, услуги,
смены за последние 3 недели, машины, авансы и расходы.

Запуск:  py seed.py
         py seed.py --if-demo   — только если DEMO_MODE=1 (так запускает Render: в production демо-данных нет)
Админ:    admin / admin123
Мойщики:  faridun, suhrob, bakhtiyor, umed — пароль 123456
Если админ уже есть — скрипт ничего не делает.
"""
import os
import random
import sys
from datetime import datetime, time, timedelta

from app.auth.security import hash_password
from app.core import clock
from app.db.database import Base, SessionLocal, engine, upgrade_sqlite
from app.models import Advance, CarWash, Expense, Record, Service, Shift, User

random.seed(7)

WASHERS = [
    # (логин, имя, процент, телефон, «сила» — как часто моет)
    ("faridun", "Фаридун Саидов", 60, "+992 93 512 44 10", 5),
    ("suhrob", "Сухроб Каримов", 60, "+992 90 771 20 35", 4),
    ("bakhtiyor", "Бахтиёр Назаров", 60, "+992 92 305 18 77", 4),
    ("umed", "Умед Рахимов", 55, "+992 98 640 92 01", 2),
]

SERVICES = [
    # (название, цена, картинка, как часто заказывают)
    ("Только кузов", 30, "sedan", 3),
    ("Легковая", 50, "sedan", 10),
    ("Джип / кроссовер", 70, "suv", 6),
    ("Минивэн", 80, "van", 2),
    ("Комплекс: кузов + салон", 100, "foam", 3),
    ("Газель / грузовая", 120, "truck", 1),
    ("Химчистка салона", 250, "interior", 1),
]

LETTERS = "ABCDEHKMOPTX"


def plate() -> str:
    """Номер в стиле Таджикистана: 1234 AB 01"""
    region = random.choice(["01", "01", "01", "02", "03", "04"])
    return f"{random.randint(1, 9999):04d} {random.choice(LETTERS)}{random.choice(LETTERS)} {region}"


def main():
    if "--if-demo" in sys.argv and os.getenv("DEMO_MODE") != "1":
        print("DEMO_MODE не включён — демо-данные не создаём")
        return
    upgrade_sqlite()
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    if db.query(User).filter_by(username="admin").first():
        print("Демо-данные уже есть. Вход: admin / admin123")
        return

    wash = CarWash(name="Мойка «Чистый блеск»")
    db.add(wash)
    db.flush()

    db.add(User(
        wash_id=wash.id, username="admin", hashed_password=hash_password("admin123"),
        full_name="Администратор", role="admin", percent=0,
    ))
    pwd = hash_password("123456")
    washers = []
    for username, name, percent, phone, _ in WASHERS:
        w = User(wash_id=wash.id, username=username, hashed_password=pwd,
                 full_name=name, role="washer", percent=percent, phone=phone)
        db.add(w)
        washers.append(w)

    services = []
    for name, price, kind, _ in SERVICES:
        s = Service(wash_id=wash.id, name=name, price=price, kind=kind)
        db.add(s)
        services.append(s)
    db.flush()

    washer_weights = [w[4] for w in WASHERS]
    service_weights = [s[3] for s in SERVICES]
    today = clock.today()
    now = clock.now()

    def add_cars(shift: Shift, times: list[datetime]):
        for t in times:
            w = random.choices(washers, washer_weights)[0]
            s = random.choices(services, service_weights)[0]
            db.add(Record(
                wash_id=wash.id, shift_id=shift.id, washer_id=w.id, service_id=s.id,
                service_name=s.name, service_kind=s.kind, price=s.price, percent=w.percent,
                car_number=plate() if random.random() < 0.8 else "", created_at=t,
            ))

    # Прошлые смены (закрытые)
    for days_ago in range(21, 0, -1):
        day = today - timedelta(days=days_ago)
        opened = datetime.combine(day, time(8, random.randint(0, 30)))
        closed = datetime.combine(day, time(20, random.randint(0, 50)))
        shift = Shift(wash_id=wash.id, opened_at=opened, closed_at=closed)
        db.add(shift)
        db.flush()
        cars = random.randint(14, 30) + (8 if day.weekday() >= 5 else 0)
        minutes = sorted(random.sample(range(10, 12 * 60), cars))
        add_cars(shift, [opened + timedelta(minutes=m) for m in minutes])

        if random.random() < 0.35:
            w = random.choice(washers)
            db.add(Advance(wash_id=wash.id, washer_id=w.id, amount=random.choice([50, 100, 150, 200]),
                           note=random.choice(["На обед", "Взял вперёд", "На дорогу", ""]),
                           created_at=opened + timedelta(hours=random.randint(2, 10))))
        if day.weekday() == 0:
            db.add(Expense(wash_id=wash.id, title="Химия (шампунь, воск)", amount=420,
                           created_at=opened + timedelta(hours=1)))
        if day.day in (1, 15):
            db.add(Expense(wash_id=wash.id, title="Свет", amount=650, created_at=closed))
            db.add(Expense(wash_id=wash.id, title="Вода", amount=280, created_at=closed))
        if random.random() < 0.15:
            db.add(Expense(wash_id=wash.id, title=random.choice(["Тряпки и губки", "Ремонт керхера", "Пылесос — фильтр"]),
                           amount=random.choice([60, 90, 150, 300]), created_at=closed))

    # Сегодня: смена открыта, уже помыли несколько машин
    opened = datetime.combine(today, time(8, 5))
    if now < opened + timedelta(hours=1):
        opened = now - timedelta(hours=3)
    shift = Shift(wash_id=wash.id, opened_at=opened)
    db.add(shift)
    db.flush()
    span = int((now - opened).total_seconds() // 60) - 5
    count = max(6, min(14, span // 35))
    minutes = sorted(random.sample(range(5, max(span, count + 6)), count))
    add_cars(shift, [opened + timedelta(minutes=m) for m in minutes])
    db.add(Advance(wash_id=wash.id, washer_id=washers[1].id, amount=100, note="На обед",
                   created_at=opened + timedelta(minutes=min(span, 200))))

    db.commit()
    print("Готово! Вход для админа: admin / admin123, мойщики: faridun / 123456")


if __name__ == "__main__":
    main()
