from fastapi.testclient import TestClient
from app.main import app

def test_health_ok():
    c = TestClient(app)
    r = c.get("/health")
    assert r.status_code == 200


def test_tenant_middleware_preserves_required_header():
    client = TestClient(app)
    assert client.get("/whoami").status_code == 400
    response = client.get("/whoami", headers={"x-tenant-id": "synthetic-tenant"})
    assert response.status_code == 200
    assert response.json() == {"tenant_id": "synthetic-tenant"}
    assert response.headers["x-tenant-id"] == "synthetic-tenant"


def test_ready_remains_exempt_from_tenant_header():
    response = TestClient(app).get("/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ready"}
