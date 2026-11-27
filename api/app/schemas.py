from datetime import datetime
from typing import Literal, Optional, Union
from uuid import UUID
from pydantic import BaseModel, Field


class EventoCreate(BaseModel):
    event_id: UUID
    bus_id: str = Field(..., min_length=1, max_length=50)
    recorrido_id: str = Field(..., min_length=1, max_length=80)
    tramo_id: str = Field(..., min_length=1, max_length=50)
    tipo_evento: Literal["ENTRADA", "REPORTE_VELOCIDAD", "SALIDA"]
    velocidad_kmh: float = Field(..., ge=0)
    timestamp: datetime


class EventoResponse(BaseModel):
    event_id: UUID
    procesado: bool
    mensaje: str


class BusTiempoReal(BaseModel):
    bus_id: str
    tramo_id: str
    tramo_nombre: str
    es_exclusivo_escolar: bool
    velocidad_kmh: float
    ultimo_reporte: datetime
    segundos_sin_reporte: float
    estado_operativo: Literal["EN_MOVIMIENTO", "DETENIDO_VEL_CERO", "SIN_TRANSMISION"]


class IndicadorFranjaCorredor(BaseModel):
    corredor_id: str
    corredor_nombre: str
    tramo_id: str
    tramo_nombre: str
    es_exclusivo_escolar: bool
    franja_horaria: str
    recorridos_terminados: int
    velocidad_media_kmh: Union[float, Literal["sin datos"]]
    duracion_media_min: Union[float, Literal["sin datos"]]
    buses_distintos_exclusivos: int