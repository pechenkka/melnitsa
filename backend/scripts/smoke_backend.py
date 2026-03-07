
import argparse
import json
import os
import sys
import urllib.error
import urllib.request

def _request_json(
    method: str, url: str, payload: dict | None = None
) -> tuple[int, dict]:
    data = None
    headers = {"Accept": "application/json"}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"

    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            body = resp.read().decode("utf-8")
            if body:
                return resp.status, json.loads(body)
            return resp.status, {}
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8") if exc.fp else ""
        details = {"error": body.strip()} if body else {}
        return exc.code, details

def main() -> int:
    parser = argparse.ArgumentParser(description="Smoke test for backend endpoints")
    parser.add_argument(
        "--base-url",
        default=os.getenv("SMOKE_BASE_URL", "http://localhost:8000"),
        help="Base URL for backend (default: http://localhost:8000)",
    )
    parser.add_argument(
        "--allow-captcha-required",
        action="store_true",
        help="Treat captcha_required lead response as acceptable (useful for prod-like checks without captcha token).",
    )
    args = parser.parse_args()

    base_url = args.base_url.rstrip("/")
    checks = [
        ("GET", f"{base_url}/healthz", None, "healthz"),
        ("GET", f"{base_url}/readyz", None, "readyz"),
        (
            "POST",
            f"{base_url}/api/lead",
            {
                "type": "contact",
                "form_token": "smoke",
                "form_started": "0",
                "name": "Smoke Test",
                "email": "smoke@example.com",
            },
            "lead",
        ),
    ]

    for method, url, payload, label in checks:
        status, body = _request_json(method, url, payload)
        if status != 200:
            print(f"[{label}] unexpected status: {status} ({body})")
            return 1
        if label in {"healthz", "readyz"}:
            if body.get("status") != "ok":
                print(f"[{label}] unexpected response: {body}")
                return 1
        if label == "lead":
            lead_ok = body.get("ok") is True
            captcha_required = body.get("reason") == "captcha_required"
            if not lead_ok and not (args.allow_captcha_required and captcha_required):
                print(f"[{label}] unexpected response: {body}")
                return 1
        print(f"[{label}] ok")

    return 0

if __name__ == "__main__":
    sys.exit(main())
