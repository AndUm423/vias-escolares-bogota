from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from app.services import calcular_estado_operativo, calcular_metricas_tramo

BOGOTA = ZoneInfo("America/Bogota")


def test_velocidad_y_duracion_media_caso_ficha():
    # Tramo de 3 km recorrido dos veces: 6 min (360 s) y 12 min (720 s) -> Total 6 km en 1080 s (0.3 h)
    vel_media, dur_media = calcular_metricas_tramo(
        recorridos_terminados=2,
        distancia_total_km=6.0,
        tiempo_total_seg=1080.0,
    )
    assert vel_media == 20.0
    assert dur_media == 9.0


def test_tramo_sin_recorridos_retorna_sin_datos():
    vel_media, dur_media = calcular_metricas_tramo(
        recorridos_terminados=0,
        distancia_total_km=0.0,
        tiempo_total_seg=0.0,
    )
    assert vel_media == "sin datos"
    assert dur_media == "sin datos"


def test_estado_detenido_vs_sin_transmision():
    ahora = datetime(2026, 11, 27, 7, 30, 0, tzinfo=BOGOTA)

    # Reporte hace 10s con velocidad 0 -> DETENIDO_VEL_CERO
    estado_parada, _ = calcular_estado_operativo(0.0, ahora - timedelta(seconds=10), ahora)
    assert estado_parada == "DETENIDO_VEL_CERO"

    # Reporte hace 45s (> 30s timeout) incluso con velocidad > 0 -> SIN_TRANSMISION
    estado_timeout, _ = calcular_estado_operativo(28.0, ahora - timedelta(seconds=45), ahora)
    assert estado_timeout == "SIN_TRANSMISION"