import importlib
import os
import traceback

from app.settings import AppSettings
import app.settings as settings


os.environ["ALLOWED_HOSTS"] = "localhost,127.0.0.1,testserver"


importlib.reload(settings)


try:
    test_settings = AppSettings(
        app_env="prod",
        require_database=True,
        require_redis=True,
        database_url=None,
        redis_url=None,
        pii_encryption_key="enc" * 32,
        pii_hash_salt="salt",
        pii_hash_pepper="pepper",
    )
    print("AppSettings created successfully")
    print(f"app_env: {test_settings.app_env}")
    print(f"require_database (passed True): {test_settings.require_database}")
    print(f"require_redis (passed True): {test_settings.require_redis}")
    print(f"database_url: {test_settings.database_url}")
    print(f"redis_url: {test_settings.redis_url}")
    print(f"__pydantic_fields_set__: {test_settings.__pydantic_fields_set__}")
except Exception as e:
    print(f"Error creating AppSettings: {e}")
    traceback.print_exc()
