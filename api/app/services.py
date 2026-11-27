from datetime import datetime
from zoneinfo import ZoneInfo
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from app.config import settings
from app.schemas import EventoCreate

BOGOTA_TZ = ZoneInfo(settings.tz)


def calcular_estado_operativo(velocidad_kmh: float, ultimo_reporte: datetime, ahora: datetime) -> tuple[str, float]:
    """Determina si el bus está en movimiento, detenido (vel=0) o sin transmisión."""
    if ultimo_reporte.tzinfo is None:
        ultimo_reporte = ultimo_reporte.replace(tzinfo=BOGOTA_TZ)
    if ahora.tzinfo is None:
        ahora = ahora.replace(tzinfo=BOGOTA_TZ)

    delta_seg = max(0.0, (ahora - ultimo_reporte).total_seconds())
    if delta_seg > settings.timeout_transmision_seg:
        return "SIN_TRANSMISION", round(delta_seg, 2)
    if velocidad_kmh == 0:
        return "DETENIDO_VEL_CERO", round(delta_seg, 2)
    return "EN_MOVIMIENTO", round(delta_seg, 2)


def calcular_metricas_tramo(
    recorridos_terminados: int,
    distancia_total_km: float,
    tiempo_total_seg: float,
) -> tuple[float | str, float | str]:
    """Calcula velocidad media (dist_total / tiempo_total) y duración media en minutos."""
    if recorridos_terminados == 0 or tiempo_total_seg <= 0:
        return "sin datos", "sin datos"

    tiempo_total_horas = tiempo_total_seg / 3600.0
    velocidad_media = round(distancia_total_km / tiempo_total_horas, 2)
    duracion_media_min = round((tiempo_total_seg / 60.0) / recorridos_terminados, 2)
    return velocidad_media, duracion_media_min


async def procesar_evento(db: AsyncSession, evento: EventoCreate) -> tuple[bool, str]:
    ts_bogota = evento.timestamp.astimezone(BOGOTA_TZ)

    # 1. Asegurar existencia del recorrido si es ENTRADA (idempotente)
    if evento.tipo_evento == "ENTRADA":
        await db.execute(
            text("""
                INSERT INTO recorridos (id, bus_id, tramo_id, hora_entrada, estado)
                VALUES (:recorrido_id, :bus_id, :tramo_id, :hora_entrada, 'EN_CURSO')
                ON CONFLICT (id) DO NOTHING
            """),
            {
                "recorrido_id": evento.recorrido_id,
                "bus_id": evento.bus_id,
                "tramo_id": evento.tramo_id,
                "hora_entrada": ts_bogota,
            },
        )

    # 2. Insertar evento de telemetría con control de idempotencia por event_id
    res = await db.execute(
        text("""
            INSERT INTO eventos_telemetria (
                event_id, bus_id, recorrido_id, tramo_id, tipo_evento, velocidad_kmh, timestamp_bogota
            )
            VALUES (
                :event_id, :bus_id, :recorrido_id, :tramo_id, :tipo_evento, :velocidad_kmh, :timestamp_bogota
            )
            ON CONFLICT (event_id) DO NOTHING
        """),
        {
            "event_id": str(evento.event_id),
            "bus_id": evento.bus_id,
            "recorrido_id": evento.recorrido_id,
            "tramo_id": evento.tramo_id,
            "tipo_evento": evento.tipo_evento,
            "velocidad_kmh": evento.velocidad_kmh,
            "timestamp_bogota": ts_bogota,
        },
    )

    if res.rowcount == 0:
        await db.commit()
        return False, "Evento duplicado ignorado idempotentemente"

    # 3. Si es SALIDA, cerrar el recorrido y registrar hora_salida
    if evento.tipo_evento == "SALIDA":
        await db.execute(
            text("""
                UPDATE recorridos
                SET hora_salida = :hora_salida, estado = 'TERMINADO'
                WHERE id = :recorrido_id AND estado = 'EN_CURSO'
            """),
            {"hora_salida": ts_bogota, "recorrido_id": evento.recorrido_id},
        )

    await db.commit()
    return True, "Evento registrado correctamente"