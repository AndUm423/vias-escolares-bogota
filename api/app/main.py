import json
import logging
import time
import uuid
from datetime import date, datetime
from typing import Optional
from zoneinfo import ZoneInfo

from fastapi import Depends, FastAPI, Query, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.schemas import BusTiempoReal, EventoCreate, EventoResponse, IndicadorFranjaCorredor
from app.services import BOGOTA_TZ, calcular_estado_operativo, calcular_metricas_tramo, procesar_evento

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger("vias_escolares_api")

app = FastAPI(
    title="API Estado de Vías Escolares - Bogotá",
    version="1.0.0",
    description="Servicio de telemetría en tiempo real y balance de jornada escolar.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def observabilidad_middleware(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    inicio = time.perf_counter()
    response = await call_next(request)
    duracion_ms = round((time.perf_counter() - inicio) * 1000, 2)
    response.headers["X-Request-ID"] = request_id

    log_entry = {
        "timestamp": datetime.now(BOGOTA_TZ).isoformat(),
        "request_id": request_id,
        "method": request.method,
        "path": request.url.path,
        "status_code": response.status_code,
        "duration_ms": duracion_ms,
    }
    logger.info(json.dumps(log_entry))
    return response


@app.get("/health")
async def health_check(db: AsyncSession = Depends(get_db)):
    await db.execute(text("SELECT 1"))
    return {"status": "ok", "timezone": settings.tz}


@app.post("/api/v1/eventos", response_model=EventoResponse)
async def registrar_evento(evento: EventoCreate, db: AsyncSession = Depends(get_db)):
    procesado, mensaje = await procesar_evento(db, evento)
    codigo = status.HTTP_201_CREATED if procesado else status.HTTP_200_OK
    return JSONResponse(
        status_code=codigo,
        content={"event_id": str(evento.event_id), "procesado": procesado, "mensaje": mensaje},
    )


@app.get("/api/v1/tiempo-real", response_model=list[BusTiempoReal])
async def obtener_tiempo_real(db: AsyncSession = Depends(get_db)):
    ahora = datetime.now(BOGOTA_TZ)
    query = text("""
        SELECT DISTINCT ON (e.bus_id)
            e.bus_id,
            e.tramo_id,
            t.nombre AS tramo_nombre,
            t.es_exclusivo_escolar,
            e.velocidad_kmh,
            e.timestamp_bogota
        FROM eventos_telemetria e
        JOIN tramos t ON t.id = e.tramo_id
        ORDER BY e.bus_id, e.timestamp_bogota DESC
    """)
    rows = (await db.execute(query)).mappings().all()

    resultado = []
    for r in rows:
        estado, delta_seg = calcular_estado_operativo(float(r["velocidad_kmh"]), r["timestamp_bogota"], ahora)
        resultado.append(
            BusTiempoReal(
                bus_id=r["bus_id"],
                tramo_id=r["tramo_id"],
                tramo_nombre=r["tramo_nombre"],
                es_exclusivo_escolar=r["es_exclusivo_escolar"],
                velocidad_kmh=float(r["velocidad_kmh"]),
                ultimo_reporte=r["timestamp_bogota"],
                segundos_sin_reporte=delta_seg,
                estado_operativo=estado,
            )
        )
    return resultado


@app.get("/api/v1/tablero", response_model=list[IndicadorFranjaCorredor])
async def obtener_tablero(
    fecha: Optional[str] = Query(None, description="Fecha en formato YYYY-MM-DD (hora Bogotá)"),
    db: AsyncSession = Depends(get_db),
):
    fecha_filtro = date.fromisoformat(fecha) if fecha else datetime.now(BOGOTA_TZ).date()

    # Agrupa por tramo y franja horaria de salida (criterio RN-02)
    query = text("""
        WITH metricas_tramo AS (
            SELECT
                t.id AS tramo_id,
                TO_CHAR(r.hora_salida AT TIME ZONE 'America/Bogota', 'HH24:00') || '-' ||
                TO_CHAR((r.hora_salida AT TIME ZONE 'America/Bogota') + INTERVAL '1 hour', 'HH24:00') AS franja,
                COUNT(r.id) AS recorridos_terminados,
                SUM(t.longitud_km) AS distancia_total_km,
                SUM(EXTRACT(EPOCH FROM (r.hora_salida - r.hora_entrada))) AS tiempo_total_seg
            FROM recorridos r
            JOIN tramos t ON t.id = r.tramo_id
            WHERE r.estado = 'TERMINADO'
              AND DATE(r.hora_salida AT TIME ZONE 'America/Bogota') = CAST(:fecha AS DATE)
            GROUP BY t.id, franja
        ),
        buses_exclusivos AS (
            SELECT
                e.tramo_id,
                COUNT(DISTINCT e.bus_id) AS total_buses_exclusivos
            FROM eventos_telemetria e
            JOIN tramos t ON t.id = e.tramo_id
            WHERE t.es_exclusivo_escolar = TRUE
              AND DATE(e.timestamp_bogota AT TIME ZONE 'America/Bogota') = CAST(:fecha AS DATE)
            GROUP BY e.tramo_id
        )
        SELECT
            c.id AS corredor_id,
            c.nombre AS corredor_nombre,
            t.id AS tramo_id,
            t.nombre AS tramo_nombre,
            t.es_exclusivo_escolar,
            COALESCE(m.franja, 'JORNADA_COMPLETA') AS franja_horaria,
            COALESCE(m.recorridos_terminados, 0) AS recorridos_terminados,
            COALESCE(m.distancia_total_km, 0) AS distancia_total_km,
            COALESCE(m.tiempo_total_seg, 0) AS tiempo_total_seg,
            COALESCE(b.total_buses_exclusivos, 0) AS buses_distintos_exclusivos
        FROM tramos t
        JOIN corredores c ON c.id = t.corredor_id
        LEFT JOIN metricas_tramo m ON m.tramo_id = t.id
        LEFT JOIN buses_exclusivos b ON b.tramo_id = t.id
        ORDER BY c.nombre, t.id, franja_horaria
    """)

    rows = (await db.execute(query, {"fecha": fecha_filtro})).mappings().all()

    tablero = []
    for r in rows:
        vel_media, dur_media = calcular_metricas_tramo(
            int(r["recorridos_terminados"]),
            float(r["distancia_total_km"]),
            float(r["tiempo_total_seg"]),
        )
        tablero.append(
            IndicadorFranjaCorredor(
                corredor_id=r["corredor_id"],
                corredor_nombre=r["corredor_nombre"],
                tramo_id=r["tramo_id"],
                tramo_nombre=r["tramo_nombre"],
                es_exclusivo_escolar=r["es_exclusivo_escolar"],
                franja_horaria=r["franja_horaria"],
                recorridos_terminados=int(r["recorridos_terminados"]),
                velocidad_media_kmh=vel_media,
                duracion_media_min=dur_media,
                buses_distintos_exclusivos=int(r["buses_distintos_exclusivos"]),
            )
        )
    return tablero