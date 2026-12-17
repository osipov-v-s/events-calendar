import secrets
from pathlib import Path

from sqlalchemy.dialects.sqlite import insert

from app.config import BACKEND_DIR, LOCAL_ENV, Settings
from app.database import create_database_engine
from app.features.users.migration import upgrade_users
from app.models import User

DEMO_DATABASE = Path("data/demo.sqlite3")
DEMO_USERS = [
    {"last_name": "Иванов", "first_name": "Иван", "middle_name": "Иванович", "phone": "+70000000001"},
    {"last_name": "Петрова", "first_name": "Анна", "middle_name": "Сергеевна", "phone": "+70000000002"},
    {"last_name": "Сидоров", "first_name": "Павел", "middle_name": "Олегович", "phone": "+70000000003"},
]


def main() -> None:
    try:
        with LOCAL_ENV.open("x", encoding="utf-8") as config:
            config.write(
                f"DATABASE_BACKEND=sqlite\nSQLITE_PATH={DEMO_DATABASE.as_posix()}\n"
                f"JWT_SECRET={secrets.token_urlsafe(32)}\n"
                f"ADMIN_LOGIN=admin\nADMIN_PASSWORD={secrets.token_urlsafe(18)}\n"
                "FIREBASE_CREDENTIALS_FILE=\n"
            )
    except FileExistsError:
        # Сохраняем настройки и пароль уже созданного локального администратора.
        pass

    settings = Settings()
    if settings.database_backend != "sqlite" or settings.sqlite_file != (BACKEND_DIR / DEMO_DATABASE).resolve():
        raise SystemExit("Тестовые записи можно создать только в SQLite по пути backend/data/demo.sqlite3")

    engine = create_database_engine(settings)
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
            User.__table__.create(connection, checkfirst=True)
            upgrade_users(connection)
            connection.execute(insert(User).values(DEMO_USERS).on_conflict_do_nothing(index_elements=[User.phone]))
    finally:
        engine.dispose()

    print("Локальный администратор")
    print(f"Логин: {settings.admin_login}")
    print(f"Пароль: {settings.admin_password.get_secret_value()}")
    print("Вход пользователей по телефону")
    for user in DEMO_USERS:
        print(f"{user['phone']}  {user['last_name']} {user['first_name']} {user['middle_name']}")


if __name__ == "__main__":
    main()
