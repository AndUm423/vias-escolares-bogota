SET TIME ZONE 'America/Bogota';

-- Corredores principales de Bogotá
INSERT INTO corredores (id, nombre, descripcion) VALUES
    ('CORR-AUTONORTE', 'Autopista Norte', 'Corredor escolar norte entre Calle 100 y Calle 170'),
    ('CORR-BOYACA', 'Avenida Boyacá', 'Corredor occidental de rutas escolares'),
    ('CORR-CALLE80', 'Calle 80', 'Corredor noroccidental hacia salida a Siberia')
ON CONFLICT (id) DO NOTHING;

-- Tramos viales (incluye el tramo exclusivo de 3 km para la prueba de ficha)
INSERT INTO tramos (id, corredor_id, nombre, longitud_km, es_exclusivo_escolar, lat_inicio, lon_inicio, lat_fin, lon_fin) VALUES
    ('TRAMO-EXCLUSIVO-3KM', 'CORR-AUTONORTE', 'Carril Escolar Exclusivo Autonorte (Cll 127 - Cll 153)', 3.000, TRUE, 4.7042, -74.0545, 4.7311, -74.0502),
    ('TRAMO-AUTONORTE-SUR', 'CORR-AUTONORTE', 'Autonorte Tramo Cll 100 - Cll 127', 2.800, FALSE, 4.6845, -74.0575, 4.7042, -74.0545),
    ('TRAMO-BOYACA-1', 'CORR-BOYACA', 'Av. Boyacá Cll 80 - Cll 116', 4.200, TRUE, 4.6921, -74.0853, 4.7185, -74.0721),
    ('TRAMO-SIN-DATOS', 'CORR-CALLE80', 'Calle 80 Av. Ciudad de Cali - Puente Guadua', 3.500, FALSE, 4.7095, -74.1098, 4.7250, -74.1280)
ON CONFLICT (id) DO NOTHING;