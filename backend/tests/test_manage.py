import pytest

def test_manage_create_superuser_requires_db(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.setattr("app.settings.app_settings.database_url", None)

    from manage import create_superuser

    with pytest.raises(SystemExit):
        create_superuser("admin", "StrongPass123!")

def test_manage_bad_password_rejected(monkeypatch):
    monkeypatch.setattr("app.settings.app_settings.database_url", "sqlite:///:memory:")
    from manage import create_superuser

    with pytest.raises(SystemExit):
        create_superuser("admin", "short")
