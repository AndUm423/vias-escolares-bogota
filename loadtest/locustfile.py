import random
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from locust import HttpUser, between, task

BOGOTA = ZoneInfo("America/Bogota")
TRAMOS = ["TRAMO-EXCLUSIVO-3KM", "TRAMO-AUTONORTE-SUR", "TRAMO-BOYACA-1"]


class OperadorYFlotaUser(HttpUser):
    wait_time = between(0.2, 0.8)

    @task(3)
    def consultar_tablero(self):
        self.client.get("/api/v1/tablero", name="/api/v1/tablero")

    @task(3)
    def consultar_tiempo_real(self):
        self.client.get("/api/v1/tiempo-real", name="/api/v1/tiempo-real")

    @task(4)
    def enviar_recorrido_bus(self):
        bus_id = f"BUS-LOAD-{random.randint(1, 50)}"
        tramo_id = random.choice(TRAMOS)
        rec_id = f"REC-LOAD-{uuid.uuid4().hex[:8]}"
        ts = datetime.now(BOGOTA)

        self.client.post("/api/v1/eventos", json={
            "event_id": str(uuid.uuid4()),
            "bus_id": bus_id,
            "recorrido_id": rec_id,
            "tramo_id": tramo_id,
            "tipo_evento": "ENTRADA",
            "velocidad_kmh": 28.0,
            "timestamp": ts.isoformat(),
        }, name="/api/v1/eventos [ENTRADA]")

        self.client.post("/api/v1/eventos", json={
            "event_id": str(uuid.uuid4()),
            "bus_id": bus_id,
            "recorrido_id": rec_id,
            "tramo_id": tramo_id,
            "tipo_evento": "SALIDA",
            "velocidad_kmh": 28.0,
            "timestamp": (ts + timedelta(minutes=8)).isoformat(),
        }, name="/api/v1/eventos [SALIDA]")