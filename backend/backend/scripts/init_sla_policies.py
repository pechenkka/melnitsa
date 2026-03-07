import sys
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import SLAPolicy
from app.db.session import create_db_engine
from app.settings import AppSettings

def init_sla_policies():
    print("🔧 Initializing SLA policies...")

    settings = AppSettings()
    engine = create_db_engine(settings)

    with Session(engine) as session:

        existing = session.scalar(select(SLAPolicy))
        if existing:
            print("⚠️  SLA policies already exist. Skipping...")
            return


        default_policy = SLAPolicy(
            name="default_business_hours",
            description="Standard policy for regular inquiries (business hours)",
            applies_to_types=["support", "quote", "handoff"],
            applies_to_priorities=["normal"],
            first_response_minutes=120,
            resolution_minutes=1440,
            business_hours_only=True,
            business_hours={
                "mon": "09:00-18:00",
                "tue": "09:00-18:00",
                "wed": "09:00-18:00",
                "thu": "09:00-18:00",
                "fri": "09:00-18:00",
            },
            is_active=True,
        )
        session.add(default_policy)
        print("  ✅ Created: default_business_hours")


        urgent_policy = SLAPolicy(
            name="urgent_24_7",
            description="Critical inquiries - 24/7 monitoring",
            applies_to_types=["complaint"],
            applies_to_priorities=["urgent", "high"],
            first_response_minutes=15,
            resolution_minutes=120,
            business_hours_only=False,
            is_active=True,
        )
        session.add(urgent_policy)
        print("  ✅ Created: urgent_24_7")


        quote_policy = SLAPolicy(
            name="quote_fast_track",
            description="Fast-track for quote requests",
            applies_to_types=["quote"],
            applies_to_priorities=["high", "urgent"],
            first_response_minutes=60,
            resolution_minutes=480,
            business_hours_only=True,
            business_hours={
                "mon": "09:00-18:00",
                "tue": "09:00-18:00",
                "wed": "09:00-18:00",
                "thu": "09:00-18:00",
                "fri": "09:00-18:00",
            },
            is_active=True,
        )
        session.add(quote_policy)
        print("  ✅ Created: quote_fast_track")

        session.commit()

    print("✅ SLA policies initialized successfully!")

if __name__ == "__main__":
    try:
        init_sla_policies()
    except Exception as e:
        print(f"❌ Error: {e}")
        sys.exit(1)
