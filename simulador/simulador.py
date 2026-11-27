import argparse
import os
import random
import time
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import httpx

API_URL = os.getenv("API_URL", "http://api:8000")
BOGOTA_TZ = ZoneInfo("America/Bogota")


def enviar_evento(client: httpx.Client, payload: dict) -> dict:
    resp = client.post(f"{API_URL}/api/v1/eventos", json=payload, timeout=10.0)
    resp.raise_for_status()
    return resp.json()


def ejecutar_prueba_ficha():
    print("=== INICIANDO PRUEBA DETERMINÍSTICA DE LA FICHA (PROYECTO 1) ===")
    ahora = datetime.now(BOGOTA_TZ).replace(minute=10, second=0, microsecond=0)

    with httpx.Client() as client:
        # 1. Bus 101: Tramo exclusivo de 3 km en 6 minutos
        ev_entrada_bus1 = str(uuid.uuid4())
        rec_bus1 = f"REC-FICHA-1-{uuid.uuid4().hex[:6]}"
        r1 = enviar_evento(client, {
            "event_id": ev_entrada_bus1,
            "bus_id": "BUS-101",
            "recorrido_id": rec_bus1,
            "tramo_id": "TRAMO-EXCLUSIVO-3KM",
            "tipo_evento": "ENTRADA",
            "velocidad_kmh": 30.0,
            "timestamp": ahora.isoformat(),
        })
        print(f"[1] Entrada BUS-101: {r1}")

        r2 = enviar_evento(client, {
            "event_id": str(uuid.uuid4()),
            "bus_id": "BUS-101",
            "recorrido_id": rec_bus1,
            "tramo_id": "TRAMO-EXCLUSIVO-3KM",
            "tipo_evento": "SALIDA",
            "velocidad_kmh": 30.0,
            "timestamp": (ahora + timedelta(minutes=6)).isoformat(),
        })
        print(f"[2] Salida BUS-101 (+6 min): {r2}")

        # 2. Bus 102: Tramo exclusivo de 3 km en 12 minutos
        rec_bus2 = f"REC-FICHA-2-{uuid.uuid4().hex[:6]}"
        enviar_evento(client, {
            "event_id": str(uuid.uuid4()),
            "bus_id": "BUS-102",
            "recorrido_id": rec_bus2,
            "tramo_id": "TRAMO-EXCLUSIVO-3KM",
            "tipo_evento": "ENTRADA",
            "velocidad_kmh": 15.0,
            "timestamp": (ahora + timedelta(minutes=1)).isoformat(),
        })
        enviar_evento(client, {
            "event_id": str(uuid.uuid4()),
            "bus_id": "BUS-102",
            "recorrido_id": rec_bus2,
            "tramo_id": "TRAMO-EXCLUSIVO-3KM",
            "tipo_evento": "SALIDA",
            "velocidad_kmh": 15.0,
            "timestamp": (ahora + timedelta(minutes=13)).isoformat(),
        })
        print("[3] Recorrido BUS-102 (+12 min) completado.")

        # 3. Reenvío duplicado del primer evento de entrada
        r_dup = enviar_evento(client, {
            "event_id": ev_entrada_bus1,
            "bus_id": "BUS-101",
            "recorrido_id": rec_bus1,
            "tramo_id": "TRAMO-EXCLUSIVO-3KM",
            "tipo_evento": "ENTRADA",
            "velocidad_kmh": 30.0,
            "timestamp": ahora.isoformat(),
        })
        print(f"[4] Reenvío duplicado entrada BUS-101: {r_dup}")

        # 4. Bus 103: Reporte de velocidad cero (parada en vía)
        rec_bus3 = f"REC-FICHA-3-{uuid.uuid4().hex[:6]}"
        ts_actual = datetime.now(BOGOTA_TZ)
        enviar_evento(client, {
            "event_id": str(uuid.uuid4()),
            "bus_id": "BUS-103",
            "recorrido_id": rec_bus3,
            "tramo_id": "TRAMO-BOYACA-1",
            "tipo_evento": "ENTRADA",
            "velocidad_kmh": 25.0,
            "timestamp": (ts_actual - timedelta(seconds=10)).isoformat(),
        })
        enviar_evento(client, {
            "event_id": str(uuid.uuid4()),
            "bus_id": "BUS-103",
            "recorrido_id": rec_bus3,
            "tramo_id": "TRAMO-BOYACA-1",
            "tipo_evento": "REPORTE_VELOCIDAD",
            "velocidad_kmh": 0.0,
            "timestamp": ts_actual.isoformat(),
        })
        print("[5] Reporte velocidad 0 km/h enviado para BUS-103 (luego se interrumpe transmisión).")

        # Verificación inmediata contra API
        tablero = client.get(f"{API_URL}/api/v1/tablero").json()
        tiempo_real = client.get(f"{API_URL}/api/v1/tiempo-real").json()

        print("\n--- RESULTADO TABLERO ---")
        for item in tablero:
            if item["tramo_id"] in ("TRAMO-EXCLUSIVO-3KM", "TRAMO-SIN-DATOS"):
                print(item)

        print("\n--- RESULTADO TIEMPO REAL ---")
        for bus in tiempo_real:
            print(bus)


def ejecutar_jornada_continua():
    print("=== SIMULADOR DE JORNADA ESCOLAR EN BOGOTÁ (MODO CONTINUO) ===")
    tramos = ["TRAMO-EXCLUSIVO-3KM", "TRAMO-AUTONORTE-SUR", "TRAMO-BOYACA-1"]
    buses = [f"BUS-{i}" for i in range(201, 207)]

    with httpx.Client() as client:
        while True:
            bus = random.choice(buses)
            tramo = random.choice(tramos)
            rec_id = f"REC-{bus}-{uuid.uuid4().hex[:6]}"
            ts = datetime.now(BOGOTA_TZ)
            vel = random.choice([0.0, 18.5, 25.0, 32.0, 40.0])

            try:
                enviar_evento(client, {
                    "event_id": str(uuid.uuid4()),
                    "bus_id": bus,
                    "recorrido_id": rec_id,
                    "tramo_id": tramo,
                    "tipo_evento": "ENTRADA",
                    "velocidad_kmh": vel,
                    "timestamp": ts.isoformat(),
                })
                if vel > 0:
                    enviar_evento(client, {
                        "event_id": str(uuid.uuid4()),
                        "bus_id": bus,
                        "recorrido_id": rec_id,
                        "tramo_id": tramo,
                        "tipo_evento": "SALIDA",
                        "velocidad_kmh": vel,
                        "timestamp": (ts + timedelta(minutes=random.randint(5, 14))).isoformat(),
                    })
                print(f"[{ts.strftime('%H:%M:%S')}] Telemetría enviada {bus} en {tramo} ({vel} km/h)")
            except Exception as exc:
                print(f"Error enviando telemetría: {exc}")

            time.sleep(4)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--modo", choices=["ficha", "jornada"], default="ficha")
    args = parser.parse_args()

    if args.modo == "ficha":
        ejecutar_prueba_ficha()
    else:
        ejecutar_jornada_continua()