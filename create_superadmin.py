"""
Создаёт суперадмина (хозяина сайта) или меняет ему пароль.

Запуск:  py create_superadmin.py ЛОГИН ПАРОЛЬ
   или:  py create_superadmin.py   — логин и пароль из переменных SUPERADMIN_LOGIN / SUPERADMIN_PASSWORD
         (так безопаснее: пароль не виден в списке процессов и истории команд)
Суперадмин создаёт мойки и их админов, админы мойки — своих мойщиков.
"""
import os
import sys

from sqlalchemy import select

from app.auth.security import hash_password, verify_password
from app.db.database import Base, SessionLocal, engine, upgrade_sqlite
from app.models import User


def main():
    if len(sys.argv) == 3:
        username, password = sys.argv[1], sys.argv[2]
    else:
        username, password = os.getenv("SUPERADMIN_LOGIN", ""), os.getenv("SUPERADMIN_PASSWORD", "")
    if not username or not password:
        print(__doc__)
        sys.exit(1)
    if len(password) < 8:
        print("Пароль суперадмина — минимум 8 символов")
        sys.exit(1)

    upgrade_sqlite()
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.username == username))
        if user is None:
            db.add(User(
                wash_id=None, username=username, hashed_password=hash_password(password),
                full_name="Суперадмин", role="superadmin", percent=0,
            ))
            print(f"Суперадмин «{username}» создан")
        elif user.role != "superadmin":
            print("Этот логин уже занят админом или мойщиком — выберите другой")
            sys.exit(1)
        elif verify_password(password, user.hashed_password):
            print(f"Суперадмин «{username}» уже есть, пароль тот же")
        else:
            user.hashed_password = hash_password(password)
            user.token_version += 1  # старые входы с прежним паролем больше не работают
            print(f"Пароль суперадмина «{username}» изменён")
        db.commit()


if __name__ == "__main__":
    main()
