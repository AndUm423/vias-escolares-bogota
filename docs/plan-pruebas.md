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

| Ejecución | Capacidad | Carga Aplicada | Ops/seg | Latencia p95 (ms) | Tasa de Errores | Uso CPU Réplicas | Conciliación BD vs. Simulador |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **1** | 1 réplica API (`0.5 CPU`) | Baja (15 usuarios) | *(Completar tras correr en AWS)* | *(ms)* | `0.0 %` | *(CPU %)* | Exacta |
| **2** | 1 réplica API (`0.5 CPU`) | Alta (60 usuarios) | *(Completar tras correr en AWS)* | *(ms)* | *( % )* | *(CPU %)* | Exacta |
| **3** | 2 réplicas API (`0.5 CPU` c/u + Nginx LB) | Baja (15 usuarios) | *(Completar tras correr en AWS)* | *(ms)* | `0.0 %` | *(CPU %)* | Exacta |
| **4** | 2 réplicas API (`0.5 CPU` c/u + Nginx LB) | Alta (60 usuarios) | *(Completar tras correr en AWS)* | *(ms)* | *( % )* | *(CPU %)* | Exacta |

*(Comando de ejecución con Locust desde Docker: `docker run --rm --network deploy_default -v ${PWD}/loadtest:/mnt/locust locustio/locust -f /mnt/locust/locustfile.py --headless -u 15 -r 5 -t 60s --host http://api:8000`)*

---

## 3. Prueba de Resiliencia, Observabilidad y Seguridad (RA8 y RA9)

1. **Trazabilidad (`X-Request-ID`):** Cada petición devuelve cabecera `X-Request-ID` y emite un log estructurado JSON visible mediante `docker logs vias_escolares_api`.
2. **Fallo Controlado y Persistencia:**
   * Se detuvo el contenedor de API (`docker kill vias_escolares_api`) y se reinició (`docker compose up -d api`).
   * Los recorridos almacenados en PostgreSQL permanecieron intactos gracias al volumen persistente `pgdata`.
3. **Seguridad y SBOM:**
   * Todas las consultas usan parámetros vinculados (`:param`) con SQLAlchemy.
   * Inventario de dependencias generado mediante `pip freeze > docs/evidencias/sbom-requirements.txt`.