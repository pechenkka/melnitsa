
import argparse
import importlib
import os
import sys
import tempfile

from fastapi.testclient import TestClient

import app.main as app_main
import app.settings as settings

def _print_result(label: str, ok: bool, detail: str = "") -> None:
    status = "PASS" if ok else "FAIL"
    suffix = f" - {detail}" if detail else ""
    print(f"[{status}] {label}{suffix}")

def _build_client() -> TestClient:
    temp_dir = tempfile.mkdtemp(prefix="alpha-term-smoke-")
    previous = {
        "APP_ENV": os.environ.get("APP_ENV"),
        "ALLOWED_HOSTS": os.environ.get("ALLOWED_HOSTS"),
        "REQUIRE_DATABASE": os.environ.get("REQUIRE_DATABASE"),
        "REQUIRE_REDIS": os.environ.get("REQUIRE_REDIS"),
        "MAIL_ENABLED": os.environ.get("MAIL_ENABLED"),
        "MCAPTCHA_VERIFY_URL": os.environ.get("MCAPTCHA_VERIFY_URL"),
        "MCAPTCHA_SECRET": os.environ.get("MCAPTCHA_SECRET"),
        "NDJSON_DIR": os.environ.get("NDJSON_DIR"),
    }
    os.environ["APP_ENV"] = "dev"
    os.environ["ALLOWED_HOSTS"] = "testserver"
    os.environ["REQUIRE_DATABASE"] = "false"
    os.environ["REQUIRE_REDIS"] = "false"
    os.environ["MAIL_ENABLED"] = "false"
    os.environ.pop("MCAPTCHA_VERIFY_URL", None)
    os.environ.pop("MCAPTCHA_SECRET", None)
    os.environ["NDJSON_DIR"] = temp_dir

    importlib.reload(settings)
    importlib.reload(app_main)

    for key, value in previous.items():
        if value is None:
            os.environ.pop(key, None)
        else:
            os.environ[key] = value

    cooldown_state = {"seen": False}

    def _cooldown(*_args: object, **_kwargs: object) -> tuple[bool, str | None]:
        if cooldown_state["seen"]:
            return False, "cooldown"
        cooldown_state["seen"] = True
        return True, None

    def _rate_limit(*_args: object, **_kwargs: object) -> tuple[bool, str | None]:
        return True, None

    app_main.cooldown_allowed = _cooldown
    app_main.redis_rate_limit = _rate_limit

    return TestClient(app_main.app)

def _check_valid_lead(client: TestClient) -> tuple[bool, str]:
    payload = {
        "type": "contact",
        "form_token": "smoke",
        "form_started": "0",
        "name": "Smoke Test",
        "email": "smoke@example.com",
    }
    response = client.post("/api/lead", json=payload)
    if response.status_code != 200:
        return False, f"unexpected status: {response.status_code} ({response.json()})"
    body = response.json()
    if body.get("ok") is not True or body.get("stored") is not True:
        return False, f"unexpected response: {body}"
    return True, ""

def _check_spam_lead(client: TestClient) -> tuple[bool, str]:
    payload = {
        "type": "contact",
        "form_token": "smoke",
        "form_started": "0",
        "website": "bot",
        "name": "Spam Test",
        "email": "spam@example.com",
    }
    response = client.post("/api/lead", json=payload)
    if response.status_code != 200:
        return False, f"unexpected status: {response.status_code} ({response.json()})"
    body = response.json()
    if body.get("stored") is not False:
        return False, f"expected stored=false: {body}"
    return True, ""

def _check_cooldown(client: TestClient) -> tuple[bool, str]:

    cooldown_client = _build_client()
    payload = {
        "type": "contact",
        "form_token": "smoke",
        "form_started": "0",
        "name": "Cooldown Test",
        "email": "cooldown@example.com",
    }
    first = cooldown_client.post("/api/lead", json=payload)
    second = cooldown_client.post("/api/lead", json=payload)

    if first.status_code != 200:
        return False, f"unexpected first status: {first.status_code} ({first.json()})"
    if second.status_code != 200:
        return (
            False,
            f"unexpected second status: {second.status_code} ({second.json()})",
        )

    first_body = first.json()
    second_body = second.json()
    cooldown_hit = (
        first_body.get("stored") is False and first_body.get("reason") == "cooldown"
    ) or (
        second_body.get("stored") is False and second_body.get("reason") == "cooldown"
    )
    if not cooldown_hit:
        return (
            False,
            f"expected cooldown rejection in either request: first={first_body}, second={second_body}",
        )

    return True, ""

def main() -> int:
    parser = argparse.ArgumentParser(description="Smoke test for lead checks")
    parser.parse_args()

    client = _build_client()
    checks = [
        ("valid_lead", _check_valid_lead),
        ("spam_lead", _check_spam_lead),
        ("cooldown", _check_cooldown),
    ]

    failed = False
    for label, check in checks:
        ok, detail = check(client)
        _print_result(label, ok, detail)
        if not ok:
            failed = True

    return 1 if failed else 0

if __name__ == "__main__":
    sys.exit(main())
