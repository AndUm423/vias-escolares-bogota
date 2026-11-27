from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_contrato_openapi_disponible_y_rutas_clave():
    resp = client.get("/openapi.json")
    assert resp.status_code == 200
    spec = resp.json()
    paths = spec["paths"]
    assert "/api/v1/eventos" in paths
    assert "/api/v1/tiempo-real" in paths
    assert "/api/v1/tablero" in paths
    assert "post" in paths["/api/v1/eventos"]
    assert "get" in paths["/api/v1/tablero"]