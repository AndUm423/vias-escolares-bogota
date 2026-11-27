import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from app.database import AsyncSessionLocal
from app.main import app

BOGOTA = ZoneInfo("America/Bogota")


@pytest.mark.asyncio
async def test_integracion_ficha_idempotencia_y_tablero():
    # Limpiar tablas transaccionales antes de la prueba
    async with AsyncSessionLocal() as db:
        await db.execute(text("TRUNCATE TABLE eventos_telemetria, recorridos CASCADE"))
        await db.commit()

    base_ts = datetime.now(BOGOTA).replace(minute=5, second=0, microsecond=0)
    ev_entrada_1 = str(uuid.uuid4())
    rec_1 = "REC-INT-1"
    rec_2 = "REC-INT-2"

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Bus 1: 3 km en 6 min
        r1 = await client.post("/api/v1/eventos", json={
            "event_id": ev_entrada_1, "bus_id": "BUS-A", "recorrido_id": rec_1,
            "tramo_id": "TRAMO-EXCLUSIVO-3KM", "tipo_evento": "ENTRADA",
            "velocidad_kmh": 30.0, "timestamp": base_ts.isoformat()
        })
        assert r1.status_code == 201

        await client.post("/api/v1/eventos", json={
            "event_id": str(uuid.uuid4()), "bus_id": "BUS-A", "recorrido_id": rec_1,
            "tramo_id": "TRAMO-EXCLUSIVO-3KM", "tipo_evento": "SALIDA",
            "velocidad_kmh": 30.0, "timestamp": (base_ts + timedelta(minutes=6)).isoformat()
        })

        # Bus 2: 3 km en 12 min
        await client.post("/api/v1/eventos", json={
            "event_id": str(uuid.uuid4()), "bus_id": "BUS-B", "recorrido_id": rec_2,
            "tramo_id": "TRAMO-EXCLUSIVO-3KM", "tipo_evento": "ENTRADA",
            "velocidad_kmh": 15.0, "timestamp": base_ts.isoformat()
        })
        await client.post("/api/v1/eventos", json={
            "event_id": str(uuid.uuid4()), "bus_id": "BUS-B", "recorrido_id": rec_2,
            "tramo_id": "TRAMO-EXCLUSIVO-3KM", "tipo_evento": "SALIDA",
            "velocidad_kmh": 15.0, "timestamp": (base_ts + timedelta(minutes=12)).isoformat()
        })

        # Reenviar primer evento de entrada (duplicado)
        r_dup = await client.post("/api/v1/eventos", json={
            "event_id": ev_entrada_1, "bus_id": "BUS-A", "recorrido_id": rec_1,
            "tramo_id": "TRAMO-EXCLUSIVO-3KM", "tipo_evento": "ENTRADA",
            "velocidad_kmh": 30.0, "timestamp": base_ts.isoformat()
        })
        assert r_dup.status_code == 200
        assert r_dup.json()["procesado"] is False

        # Consultar tablero
        resp_tablero = await client.get("/api/v1/tablero")
        assert resp_tablero.status_code == 200
        datos = resp_tablero.json()

        tramo_3km = next(x for x in datos if x["tramo_id"] == "TRAMO-EXCLUSIVO-3KM")
        tramo_vacio = next(x for x in datos if x["tramo_id"] == "TRAMO-SIN-DATOS")

        assert tramo_3km["velocidad_media_kmh"] == 20.0
        assert tramo_3km["duracion_media_min"] == 9.0
        assert tramo_3km["buses_distintos_exclusivos"] == 2
        assert tramo_vacio["velocidad_media_kmh"] == "sin datos"

    # Verificar en BD que el evento duplicado figura una sola vez
    async with AsyncSessionLocal() as db:
        count_ev = (await db.execute(
            text("SELECT COUNT(*) FROM eventos_telemetria WHERE event_id = :eid"),
            {"eid": ev_entrada_1}
        )).scalar_one()
        assert count_ev == 1