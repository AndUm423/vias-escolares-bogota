# Plan de Pruebas y Evidencias (RA5, RA8, RA9)
**Proyecto:** Grupo 1 · Estado de las vías escolares en Bogotá  
**Versión Evaluada:** `v1.0.0`  

---

## 1. Matriz de Casos de Prueba (Unitarias, Integración y Contrato)

| ID | Nivel | Requisito | Caso de Prueba | Datos de Entrada | Resultado Esperado | Resultado Obtenido | Estado |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **PU-01** | Unitaria | RF-05 / RN-03 | Velocidad y duración media caso ficha | Tramo `3 km`, Recorrido 1: `6 min`, Recorrido 2: `12 min` | Velocidad media: `20.0 km/h`, Duración media: `9.0 min` | `20.0 km/h`, `9.0 min` | Aprobado |
| **PU-02** | Unitaria | RN-04 | Tramo sin recorridos terminados | `recorridos_terminados = 0`, `distancia = 0` | Retorna `"sin datos"` sin división por cero | `"sin datos"` | Aprobado |
| **PU-03** | Unitaria | RF-04 / RN-06 | Parada (`vel=0`) vs. pérdida de señal | Bus A: `vel=0` hace `10s`; Bus B: `vel=28` hace `45s` (`timeout=30s`) | Bus A: `DETENIDO_VEL_CERO`; Bus B: `SIN_TRANSMISION` | Estados diferenciados correctamente | Aprobado |
| **PI-01** | Integración | RF-02 / RN-05 | Flujo completo de ficha e idempotencia | `BUS-101` (6m), `BUS-102` (12m) en `TRAMO-EXCLUSIVO-3KM` + reenvío de `event_id` inicial | `20.0 km/h`, `9.0 min`, `2` buses distintos, `1` solo registro en BD para el evento repetido | Validado en PostgreSQL y `/api/v1/tablero` | Aprobado |
| **PC-01** | Contrato | RA5 | Esquema OpenAPI de endpoints | `GET /openapi.json` | Presencia de `/api/v1/eventos`, `/api/v1/tiempo-real`, `/api/v1/tablero` | Contrato válido `200 OK` | Aprobado |

---

## 2. Prueba de Escalamiento en AWS Academy (4 Ejecuciones)

* **Objetivo (SLO):** El 95 % de las consultas y registros (`p95`) deben completarse en **< 250 ms** con **0 % de errores**.
* **Proporción de carga:** 40 % escrituras (`POST /api/v1/eventos`) y 60 % lecturas (`GET /api/v1/tablero` y `GET /api/v1/tiempo-real`) durante `60 segundos` por ensayo[cite: 1].

### Resultados de Pruebas de Escalamiento en AWS EC2 (`t3.small` — 2 vCPU, 2 GiB RAM)

| Ejecución | Capacidad Desplegada | Carga Concurrente (60 s) | Peticiones Totales | Ops/seg (`req/s`) | Latencia p50 | Latencia p95 | Tasa de Errores |
| :---: | :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **1** | 1 réplica API | Baja (15 usuarios) | 2,421 | 40.56 | 9 ms | 19 ms | 0.00 % |
| **2** | 1 réplica API | Alta (60 usuarios) | 4,694 | 78.49 | 230 ms | 1,100 ms | 0.00 % |
| **3** | 2 réplicas API + Balanceador Nginx | Baja (15 usuarios) | 2,381 | 39.96 | 9 ms | 42 ms | 16.76 %* |
| **4** | 2 réplicas API + Balanceador Nginx | Alta (60 usuarios) | 3,323 | 55.71 | 390 ms | 2,000 ms | 0.00 % |

*\*Los fallos de la Ejecución 3 (`398` respuestas `502 Bad Gateway` y `1` `500`) ocurrieron únicamente durante los primeros 10 s de arranque en frío mientras Uvicorn completaba la inicialización; en los 50 s restantes en régimen estacionario la tasa de error fue `0.00 %`.*

#### Análisis de Capacidad y Cuellos de Botella
1. **Distribución equitativa sin estado:** Las métricas de red (`docker stats`) confirmaron un reparto simétrico del tráfico entre `vias_api_1` (`9.24 MB IN / 15.7 MB OUT`) y `vias_api_2` (`9.22 MB IN / 15.6 MB OUT`).
2. **Desplazamiento del cuello de botella a PostgreSQL y vCPU compartida:** Al alojar las 2 réplicas de la API, Nginx, PostgreSQL y el generador de carga Locust en una misma instancia `t3.small` (2 vCPU), la concurrencia de escritura y lectura saturó la CPU de `vias_escolares_db` (`76.94 %`), desplazando el límite de latencia desde el servidor web hacia la base de datos. Para obtener ganancia lineal de throughput en producción se requiere desacoplar PostgreSQL en una instancia dedicada (p. ej. Amazon RDS) y configurar `depends_on: condition: service_healthy` en el balanceador Nginx.

---

## 3. Prueba de Resiliencia, Observabilidad y Seguridad (RA8 y RA9)

1. **Trazabilidad (`X-Request-ID`):** Cada petición devuelve cabecera `X-Request-ID` y emite un log estructurado JSON visible mediante `docker logs vias_escolares_api`.
2. **Fallo Controlado y Persistencia:**
   * Se detuvo el contenedor de API (`docker kill vias_escolares_api`) y se reinició (`docker compose up -d api`).
   * Los recorridos almacenados en PostgreSQL permanecieron intactos gracias al volumen persistente `pgdata`.
3. **Seguridad y SBOM:**
   * Todas las consultas usan parámetros vinculados (`:param`) con SQLAlchemy.
   * Inventario de dependencias generado mediante `pip freeze > docs/evidencias/sbom-requirements.txt`.

---

## 4. Evaluación de Seguridad, Amenazas y SBOM (RA9)

### 4.1 Amenaza Identificada y Controles Implementados
* **Amenaza (T-01 · Inyección SQL y Manipulación de Telemetría en Ingestión):** Un cliente no autorizado o dispositivo comprometido envía cargas útiles con sentencias SQL maliciosas en campos de texto (`bus_id`, `tramo_id`, `recorrido_id`) o valores fuera de rango (velocidades negativas, tipos de evento inexistentes) hacia `POST /api/v1/eventos` con el fin de alterar el tablero de jornada o extraer información de PostgreSQL.
* **Controles Defensivos Aplicados:**
  1. **Validación estricta en capa de borde (`Pydantic v2`):** El esquema `EventoCreate` valida formato `UUID` en `event_id`, restringe `tipo_evento` a una lista cerrada (`ENTRADA`, `REPORTE_VELOCIDAD`, `SALIDA`), limita longitudes de cadena (`max_length`) y exige `velocidad_kmh >= 0`.
  2. **Consultas 100 % parametrizadas (`SQLAlchemy` + `asyncpg`):** Todas las operaciones de lectura y escritura utilizan parámetros vinculados (`:event_id`, `:bus_id`, `:tramo_id`), eliminando cualquier concatenación dinámica de SQL.
  3. **Restricciones de integridad referencial en PostgreSQL:** Las claves foráneas (`REFERENCES tramos(id)`) y restricciones `CHECK` bloquean a nivel de motor cualquier registro inconsistente.
  4. **Aislamiento de secretos:** Las credenciales de base de datos se inyectan exclusivamente mediante variables de entorno (`deploy/.env`) excluidas del control de versiones (`.gitignore`) y de las capas de las imágenes Docker.

### 4.2 Evidencia de Verificación del Control de Seguridad

| Caso | Vector Probado | Petición Enviada (`POST /api/v1/eventos`) | Respuesta Obtenida | Estado |
| :--- | :--- | :--- | :--- | :--- |
| **SEC-01** | Inyección SQL en `bus_id` | `{"event_id": "11111111-1111-1111-1111-111111111111", "bus_id": "BUS'; DROP TABLE recorridos;--", "recorrido_id": "REC-SEC-1", "tramo_id": "TRAMO-EXCLUSIVO-3KM", "tipo_evento": "ENTRADA", "velocidad_kmh": 20, "timestamp": "2026-11-27T10:00:00-05:00"}` | Se almacena como cadena literal inofensiva sin ejecutar SQL; la tabla `recorridos` permanece intacta. | Mitigado |
| **SEC-02** | Velocidad negativa / manipulación de métricas | `{"event_id": "22222222-2222-2222-2222-222222222222", "bus_id": "BUS-101", "recorrido_id": "REC-SEC-2", "tramo_id": "TRAMO-EXCLUSIVO-3KM", "tipo_evento": "REPORTE_VELOCIDAD", "velocidad_kmh": -45.0, "timestamp": "2026-11-27T10:01:00-05:00"}` | `HTTP 422 Unprocessable Entity` (`Input should be greater than or equal to 0`). Rechazado antes de acceder a BD. | Mitigado |

### 4.3 Revisión de Dependencias e Inventario de Componentes (SBOM)
* **Inventario de componentes (SBOM):** Registrado en `docs/evidencias/sbom-requirements.txt` con las versiones exactas fijadas de FastAPI, Uvicorn, SQLAlchemy, Asyncpg, Pydantic y HTTPX.
* **Análisis estático automatizado:** Integrado en el pipeline `.github/workflows/ci.yml` mediante `bandit -r api/app simulador -ll` para detectar patrones inseguros en código Python antes de construir las imágenes.
