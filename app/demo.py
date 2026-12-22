"""Локальная демонстрация с тестовыми аккаунтами и новой базой на каждый запуск."""
import argparse
import os
import secrets
import socket
import tempfile
import webbrowser
from pathlib import Path

import uvicorn

ACCOUNTS = (
    {
        "email": "client@example.com",
        "password": "client123",
        "role": "client",
        "display_name": "Клиент",
        "redirect": "/",
    },
    {
        "email": "petrov@repair.local",
        "password": "specialist123",
        "role": "specialist",
        "display_name": "Специалист",
        "redirect": "/profile",
    },
    {
        "email": "admin@repair.local",
        "password": "admin123",
        "role": "admin",
        "display_name": "Администратор",
        "redirect": "/admin",
    },
)


def local_socket():
    try:
        return socket.create_server(("127.0.0.1", 8001))
    except OSError:
        return socket.create_server(("127.0.0.1", 0))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--open", action="store_true", help="Открыть страницу входа в браузере")
    args = parser.parse_args()

    with tempfile.TemporaryDirectory(prefix="repairfind-demo-") as folder, local_socket() as listener:
        root = Path(folder)
        db_path = root / "demo.sqlite3"
        port = listener.getsockname()[1]
        os.environ["REPAIR_DATABASE_URL"] = f"sqlite:///{db_path.as_posix()}"
        os.environ["JWT_SECRET_KEY"] = secrets.token_urlsafe(48)

        from app.database import Base, SessionLocal, engine
        from app.main import app, ensure_schema_compatibility, seed_data
        from app.routers import profile as profile_router

        if engine.url.database != db_path.as_posix() or db_path.exists():
            raise RuntimeError("Для демонстрации нужна новая временная база.")

        profile_router.CERTIFICATE_DIR = root / "certificates"
        try:
            Base.metadata.create_all(bind=engine)
            ensure_schema_compatibility()
            with SessionLocal() as db:
                seed_data(db)
            app.state.demo_accounts = ACCOUNTS
            url = f"http://127.0.0.1:{port}/login"
            print(f"Демо RepairFind — {url}  (Ctrl+C для остановки)", flush=True)
            if args.open:
                webbrowser.open(url)
            server = uvicorn.Server(uvicorn.Config(app, lifespan="off", proxy_headers=False))
            server.run(sockets=[listener])
        finally:
            engine.dispose()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass
