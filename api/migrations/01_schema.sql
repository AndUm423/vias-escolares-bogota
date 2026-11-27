-- Configuración de zona horaria por defecto
SET TIME ZONE 'America/Bogota';

-- 1. Corredores viales de Bogotá
CREATE TABLE IF NOT EXISTS corredores (
    id VARCHAR(50) PRIMARY KEY,
    nombre VARCHAR(120) NOT NULL,
    descripcion TEXT
);

-- 2. Tramos pertenecientes a cada corredor
CREATE TABLE IF NOT EXISTS tramos (
    id VARCHAR(50) PRIMARY KEY,
    corredor_id VARCHAR(50) NOT NULL REFERENCES corredores(id) ON DELETE RESTRICT,
    nombre VARCHAR(150) NOT NULL,
    longitud_km NUMERIC(6, 3) NOT NULL CHECK (longitud_km > 0),
    es_exclusivo_escolar BOOLEAN NOT NULL DEFAULT FALSE,
    -- Coordenadas iniciales y finales para renderizado en Leaflet
    lat_inicio DOUBLE PRECISION NOT NULL,
    lon_inicio DOUBLE PRECISION NOT NULL,
    lat_fin DOUBLE PRECISION NOT NULL,
    lon_fin DOUBLE PRECISION NOT NULL
);

-- 3. Recorridos de buses por tramo (ciclo de vida ENTRADA -> SALIDA)
CREATE TABLE IF NOT EXISTS recorridos (
    id VARCHAR(80) PRIMARY KEY,
    bus_id VARCHAR(50) NOT NULL,
    tramo_id VARCHAR(50) NOT NULL REFERENCES tramos(id) ON DELETE RESTRICT,
    hora_entrada TIMESTAMPTZ NOT NULL,
    hora_salida TIMESTAMPTZ NULL,
    estado VARCHAR(20) NOT NULL DEFAULT 'EN_CURSO' CHECK (estado IN ('EN_CURSO', 'TERMINADO')),
    CONSTRAINT chk_horas_recorrido CHECK (hora_salida IS NULL OR hora_salida >= hora_entrada)
);

-- 4. Eventos de telemetría recibidos (garantiza idempotencia por event_id)
CREATE TABLE IF NOT EXISTS eventos_telemetria (
    event_id UUID PRIMARY KEY,
    bus_id VARCHAR(50) NOT NULL,
    recorrido_id VARCHAR(80) NOT NULL REFERENCES recorridos(id) ON DELETE CASCADE,
    tramo_id VARCHAR(50) NOT NULL REFERENCES tramos(id) ON DELETE RESTRICT,
    tipo_evento VARCHAR(25) NOT NULL CHECK (tipo_evento IN ('ENTRADA', 'REPORTE_VELOCIDAD', 'SALIDA')),
    velocidad_kmh NUMERIC(6, 2) NOT NULL CHECK (velocidad_kmh >= 0),
    timestamp_bogota TIMESTAMPTZ NOT NULL,
    recibido_en TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Índices para acelerar consultas de tiempo real y agregaciones del tablero
CREATE INDEX IF NOT EXISTS idx_recorridos_tablero 
    ON recorridos (estado, tramo_id, hora_salida);

CREATE INDEX IF NOT EXISTS idx_recorridos_bus 
    ON recorridos (bus_id, estado);

CREATE INDEX IF NOT EXISTS idx_eventos_bus_tiempo 
    ON eventos_telemetria (bus_id, timestamp_bogota DESC);