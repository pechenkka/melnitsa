import importlib
import os

from fastapi.testclient import TestClient

from app.settings import AppSettings
import app.main as main
import app.settings as settings


os.environ["ALLOWED_HOSTS"] = "localhost,127.0.0.1,testserver"


importlib.reload(settings)
importlib.reload(main)


original_settings = main.app.state.settings
try:
    main.app.state.settings = AppSettings(
        app_env="prod",
        require_database=True,
        require_redis=True,
        database_url=None,
        redis_url=None,
        pii_encryption_key="enc",
        pii_hash_salt="salt",
        pii_hash_pepper="pepper",
    )
    client = TestClient(main.app, base_url="http://localhost")
    response = client.get("/readyz")
    print(f"Status: {response.status_code}")
    print(f"Response: {response.json()}")
    print("Expected: 503")
    print(
        f"app.state.settings.require_database: {main.app.state.settings.require_database}"
    )
    print(f"app.state.settings.database_url: {main.app.state.settings.database_url}")
finally:
    main.app.state.settings = original_settings
