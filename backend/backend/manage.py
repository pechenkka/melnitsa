from __future__ import annotations

import argparse
import logging
import sys

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

def create_superuser(username: str, password: str) -> None:
    from app.settings import app_settings
    from app.db.session import create_db_engine
    from app.db.models.admin_user import AdminUser
    from app.security.password_policy import enforce_password_policy
    from app.security.passwords import hash_password
    from sqlalchemy.orm import Session

    if not app_settings.database_url:
        logger.error("DATABASE_URL is not configured.")
        sys.exit(1)


    try:
        enforce_password_policy(password)
    except ValueError as exc:
        logger.error("Password policy: %s", exc)
        sys.exit(1)

    engine = create_db_engine(app_settings)
    try:
        with Session(engine) as db:
            existing = (
                db.query(AdminUser)
                .filter(AdminUser.username.ilike(username.strip()))
                .first()
            )
            if existing:
                logger.error(
                    "Admin user with username '%s' already exists (id=%s).",
                    username,
                    existing.id,
                )
                sys.exit(1)

            hashed_pwd, algo = hash_password(password)
            admin = AdminUser(
                username=username.strip(),
                hashed_password=hashed_pwd,
                is_active=True,
                is_superuser=True,
                password_algo=algo,
            )
            db.add(admin)
            db.commit()
            logger.info(
                "Superuser created: username=%s id=%s", admin.username, admin.id
            )
    finally:
        engine.dispose()

def main() -> None:
    parser = argparse.ArgumentParser(description="Alpha Term management CLI")
    sub = parser.add_subparsers(dest="command")

    cs = sub.add_parser("create-superuser", help="Create a superuser admin account")
    cs.add_argument("--username", required=True, help="Admin username")
    cs.add_argument("--password", required=True, help="Admin password")

    args = parser.parse_args()

    if args.command == "create-superuser":
        create_superuser(args.username, args.password)
    else:
        parser.print_help()
        sys.exit(1)

if __name__ == "__main__":
    main()
