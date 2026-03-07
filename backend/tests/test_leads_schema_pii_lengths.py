from app.db.models.leads import Lead, Subscriber

def test_lead_encrypted_pii_columns_are_wide_enough() -> None:
    assert getattr(Lead.__table__.c.email.type, "length", None) == 512
    assert getattr(Lead.__table__.c.phone.type, "length", None) == 512
    assert getattr(Lead.__table__.c.name.type, "length", None) == 512

def test_subscriber_encrypted_email_column_is_wide_enough() -> None:
    assert getattr(Subscriber.__table__.c.email.type, "length", None) == 512
