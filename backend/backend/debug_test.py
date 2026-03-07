from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)
try:
    response = client.get("/healthz")
    print(f"Status: {response.status_code}")
    print(f"Response: {response.text}")
    print(f"Headers: {dict(response.headers)}")
except Exception as e:
    print(f"Error: {e}")
    import traceback

    traceback.print_exc()
