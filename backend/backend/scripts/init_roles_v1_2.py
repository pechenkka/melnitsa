import sys
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import AdminRole
from app.db.models.admin_role import AdminPermission
from app.db.session import create_db_engine
from app.settings import AppSettings

def init_roles_v1_2():
    print("🔧 Initializing v1.2 roles...")

    settings = AppSettings()
    engine = create_db_engine(settings)

    with Session(engine) as session:

        roles_config = [
            {
                "name": "owner",
                "description": "Owner - full system access",
                "permissions": AdminPermission.superuser_permissions(),
            },
            {
                "name": "admin",
                "description": "Administrator - operations management",
                "permissions": AdminPermission.admin_permissions(),
            },
            {
                "name": "editor",
                "description": "Editor - content creation",
                "permissions": AdminPermission.editor_permissions(),
            },
            {
                "name": "operator",
                "description": "Operator - support tickets",
                "permissions": AdminPermission.operator_permissions(),
            },
            {
                "name": "analyst",
                "description": "Analyst - read-only + export",
                "permissions": AdminPermission.analyst_permissions(),
            },
            {
                "name": "viewer",
                "description": "Viewer - basic read access",
                "permissions": AdminPermission.viewer_permissions(),
            },
        ]

        created_count = 0
        updated_count = 0

        for role_data in roles_config:

            existing = session.scalar(
                select(AdminRole).where(AdminRole.name == role_data["name"])
            )

            if existing:

                existing.permissions = role_data["permissions"]
                existing.description = role_data["description"]
                updated_count += 1
                print(f"  ♻️  Updated: {role_data['name']}")
            else:

                role = AdminRole(
                    name=role_data["name"],
                    description=role_data["description"],
                    permissions=role_data["permissions"],
                    is_builtin=True,
                )
                session.add(role)
                created_count += 1
                print(f"  ✅ Created: {role_data['name']}")

        session.commit()

    print(f"\n✅ Roles initialized: {created_count} created, {updated_count} updated")
    print("\n📋 Available roles:")
    print("  • owner - Full access to all features")
    print("  • admin - Operations management")
    print("  • editor - Content creation and publishing")
    print("  • operator - Support ticket handling")
    print("  • analyst - Read-only with export capabilities")
    print("  • viewer - Basic read access")

if __name__ == "__main__":
    try:
        init_roles_v1_2()
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
