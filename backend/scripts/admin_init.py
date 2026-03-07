from __future__ import annotations

import getpass
import sys
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session


sys.path.insert(0, str(Path(__file__).parent.parent))

from app.db.session import create_db_engine
from app.db.base import Base
from app.db.models.admin_user import AdminUser
from app.db.models.admin_role import AdminRole, AdminPermission
from app.security.passwords import hash_password
from app.security.password_policy import enforce_password_policy
from app.settings import app_settings

def create_tables() -> None:
    engine = create_db_engine(app_settings)
    Base.metadata.create_all(engine)
    print("✓ Database tables created/verified")

def create_default_roles(db: Session) -> None:
    roles_to_create = [
        AdminRole(
            name="Superuser",
            description="Full access to all admin functions",
            permissions=AdminPermission.superuser_permissions(),
            is_builtin=True,
        ),
        AdminRole(
            name="Editor",
            description="Can manage news, view leads, audit logs",
            permissions=AdminPermission.editor_permissions(),
            is_builtin=True,
        ),
        AdminRole(
            name="Viewer",
            description="Read-only access to news, leads, audit logs",
            permissions=AdminPermission.viewer_permissions(),
            is_builtin=True,
        ),
    ]

    for role_data in roles_to_create:
        existing = db.query(AdminRole).filter_by(name=role_data.name).first()
        if not existing:
            db.add(role_data)
            print(f"✓ Created role: {role_data.name}")
        else:
            print(f"✓ Role exists: {role_data.name}")

    db.commit()

def create_admin_user(db: Session) -> None:
    existing_count = db.query(AdminUser).count()
    if existing_count > 0:
        print(f"\n✓ Admin users exist ({existing_count}). Skipping creation.")
        return

    print("\n" + "=" * 60)
    print("Creating first admin user")
    print("=" * 60)

    while True:
        username = input("Admin username: ").strip()
        if not username:
            print("✗ Username cannot be empty. Try again.")
            continue
        break

    while True:
        full_name = input("Full name (optional): ").strip() or None
        break

    while True:
        password = getpass.getpass(
            "Password (min 12 chars, uppercase, lowercase, digit, special char): "
        )
        try:
            enforce_password_policy(password)
            break
        except ValueError as e:
            print(f"✗ {e}")

    while True:
        password_confirm = getpass.getpass("Confirm password: ")
        if password == password_confirm:
            break
        print("✗ Passwords do not match. Try again.")


    hashed_password, algo = hash_password(password)


    admin_user = AdminUser(
        username=username,
        full_name=full_name,
        hashed_password=hashed_password,
        password_algo=algo,
        password_changed_at=datetime.now(timezone.utc),
        is_active=True,
        is_superuser=True,
        last_login_at=None,
        failed_login_attempts=0,
        totp_enabled=False,
    )

    db.add(admin_user)
    db.commit()
    db.refresh(admin_user)

    print(f"\n✓ Admin user created: {username} (ID: {admin_user.id})")
    print("  Role: Superuser (can be changed later)")

def verify_setup(db: Session) -> None:
    print("\n" + "=" * 60)
    print("Setup Verification")
    print("=" * 60)


    role_count = db.query(AdminRole).count()
    print(f"Admin roles: {role_count}")
    for role in db.query(AdminRole).all():
        print(f"  - {role.name}")


    user_count = db.query(AdminUser).count()
    print(f"Admin users: {user_count}")
    for user in db.query(AdminUser).all():
        status = "active" if user.is_active else "LOCKED"
        role = "Superuser" if user.is_superuser else "Custom roles"
        print(f"  - {user.username} ({role}) [{status}]")

    if user_count == 0:
        print("  ✗ WARNING: No admin users created!")

    print("\n" + "=" * 60)
    print("Setup Complete!")
    print("=" * 60)
    print("\nTo login:")
    print(
        "  1. Start the backend: python -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
    )
    print("  2. Open: http://localhost:8000/admin")
    print("  3. Click 'Login' and use your username/password")
    print("\nFor remote access, use SSH tunnel:")
    print("  ssh -L 8000:localhost:8000 user@your-server.com")

def main() -> None:
    print("\n" + "=" * 60)
    print("Alpha Terminal Admin Panel - Initialization")
    print("=" * 60)

    if not app_settings.database_url:
        print("✗ DATABASE_URL not set")
        sys.exit(1)

    try:

        create_tables()


        engine = create_db_engine(app_settings)
        with Session(engine) as db:

            create_default_roles(db)


            create_admin_user(db)


            verify_setup(db)

    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback

        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()
