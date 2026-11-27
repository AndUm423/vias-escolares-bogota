# ADR-001: Arquitectura del Sistema de Monitoreo y Balance de Vías Escolares de Bogotá

**Estado:** Aceptado  
**Versión del Sistema:** `v1.0.0`  
**Proyecto:** Grupo 1 · Estado de las vías escolares en Bogotá  

---

## 1. Contexto, Usuarios y Restricciones del Dominio (RA1)

### 1.1 Actores y Usuarios del Sistema
* **Coordinador de Movilidad Escolar (Usuario Final / Operador):** Consulta la vista en tiempo real para detectar demoras en ruta, diferenciar detenciones por tráfico de pérdidas de señal, y analiza el tablero al cierre de la jornada para identificar corredores y franjas críticas.
* **Sistema Embarcado / Simulador de Buses (Actor Externo Productor):** Emite eventos discretos de entrada/salida de tramos y reportes periódicos de velocidad con marca de tiempo e identificador único[cite: 1].

### 1.2 Restricciones Técnicas y Operativas
* **Presupuesto y Entorno de Despliegue:** Despliegue obligado dentro del laboratorio Sandbox de AWS Academy (instancia EC2 `t3.small` con recursos limitados, sin servicios administrados costosos como EKS o RDS Multi-AZ)[cite: 1].
* **Zona Horaria Única:** Todos los cálculos de franjas horarias y reportes de jornada operan estrictamente bajo la hora local de Bogotá (`America/Bogota`, UTC-5)[cite: 1].
* **Regla de Clasificación por Franja Horaria:** Si un recorrido inicia en una franja horaria y finaliza en la siguiente (ej. inicia `06:55` y sale a las `07:05`), **el recorrido se asigna íntegramente a la franja horaria de su evento de salida (finalización)**, dado que el cálculo de velocidad media exige recorridos terminados y es en ese instante cuando se consolida su tiempo total[cite: 1].
* **Tolerancia a Fallos de Red:** Los buses pueden reenviar paquetes duplicados por reintentos de red o sufrir interrupciones temporales de transmisión; el sistema no debe duplicar métricas ni confundir un bus detenido (`velocidad = 0`) con uno desconectado[cite: 1].

---

## 2. Propiedad de Datos y Requisitos de Consistencia (RA2)

| Módulo / Componente | Datos que Escribe | Modelo de Consistencia | Justificación Técnica |
| :--- | :--- | :--- | :--- |
| **API de Ingestión (`FastAPI`)** | Eventos de telemetría (`ENTRADA`, `REPORTE_VELOCIDAD`, `SALIDA`) y ciclo de vida de `recorridos`. | **Consistencia Inmediata (ACID) + Idempotencia** | Un evento duplicado no puede alterar el conteo de buses ni sumar distancias ficticias. Se garantiza mediante clave primaria `event_id` (`ON CONFLICT DO NOTHING`) y transacciones SQL. |
| **Motor de Vista Tiempo Real** | Solo lectura sobre el último estado de cada bus. | **Consistencia Eventual Acotada (Polling 3 s)** | Admite una demora de visualización de pocos segundos entre el `POST` del simulador y el refresco del mapa en Leaflet sin afectar la integridad operativa. |
| **Motor de Tablero de Jornada** | Solo lectura (agregaciones sobre recorridos terminados y tramos exclusivos). | **Consistencia Inmediata al Consultar** | Al calcularse bajo demanda sobre los datos consolidados en PostgreSQL, cualquier reporte tardío que cierre un recorrido se refleja de inmediato en la siguiente consulta del coordinador[cite: 1]. |

---

## 3. Decisión Arquitectónica: Estrategia de Actualización del Tablero (RA3 / RA4)

### 3.1 Planteamiento del Problema
Se debe determinar cómo calcular las métricas del tablero de cierre de jornada (velocidad media por corredor/franja, duración media por recorrido y conteo de buses distintos en tramos exclusivos) frente a la llegada continua de reportes y posibles eventos tardíos o duplicados[cite: 1].

### 3.2 Comparación de Alternativas

* **Alternativa A: Cálculo Dinámico Bajo Demanda mediante Agregaciones SQL (`GROUP BY` + Índices)**
  * *Mecanismo:* La API almacena los eventos idempotentes y actualiza el estado del recorrido (`hora_salida`, `estado = 'TERMINADO'`). Cuando el coordinador consulta `GET /api/v1/tablero`, PostgreSQL ejecuta la agregación sobre los recorridos terminados filtrados por franja y corredor.
  * *Ventajas:* Cero riesgo de desincronización ante reportes tardíos o fuera de orden; manejo nativo y exacto de `COUNT(DISTINCT bus_id)` en tramos exclusivos; menor complejidad de código y mantenimiento.
  * *Desventajas:* Mayor uso de CPU en base de datos si miles de operadores consultan el tablero simultáneamente sin caché[cite: 1].

* **Alternativa B: Tabla de Resumen Incremental Actualizada en Cada Reporte (`POST`)**
  * *Mecanismo:* Cada vez que llega un evento de salida, una transacción suma la distancia y el tiempo a una tabla `resumen_jornada` y actualiza un conjunto de buses vistos.
  * *Ventajas:* Lectura en tiempo constante $O(1)$ para el tablero.
  * *Desventajas:* Alta contención de bloqueos (*row-level locks*) sobre las filas de resumen cuando múltiples buses terminan recorrido al mismo tiempo; lógica compleja de reversión/recalculo si llega un reporte tardío que pertenece a una franja anterior; dificultad para mantener `COUNT(DISTINCT bus_id)` incremental[cite: 1].

### 3.3 Decisión Adoptada y Justificación (Costo y Desempeño)
Se adopta la **Alternativa A (Cálculo Dinámico Bajo Demanda sobre PostgreSQL indexado)**[cite: 1].

1. **Costo en AWS Academy:** Evita incorporar componentes adicionales de mensajería o caché distribuida (como Redis o Kafka) que consumirían memoria RAM crítica dentro de una instancia EC2 `t3.small` del laboratorio.
2. **Exactitud ante Anomalías:** Garantiza que un reporte duplicado (descartado por `event_id`) jamás altere los acumulados, y un reporte tardío se incorpore automáticamente a la franja que le corresponde según su `hora_salida`.
3. **Verificación Empírica:** Dado el volumen del dominio (decenas/cientos de buses escolares y un grupo reducido de coordinadores), una consulta agregada con índices compuestos `(estado, tramo_id, hora_salida)` responde en **< 15 ms**, cumpliendo holgadamente con el SLO definido (< 250 ms en p95)[cite: 1].

---

## 4. Comunicación entre Módulos y Stack Tecnológico (RA3)

* **Simulador $\rightarrow$ API (`HTTP/REST` JSON síncrono):** Se descarta mensajería asíncrona (RabbitMQ/Kafka) porque el volumen de telemetría es manejable directamente por los *workers* asíncronos de **FastAPI** y la respuesta HTTP `201/200` permite al simulador confirmar la recepción o aplicar reintentos controlados. Se descarta gRPC para mantener contratos abiertos (OpenAPI/Swagger) fáciles de inspeccionar y probar durante la sustentación.
* **API $\rightarrow$ Base de Datos (`PostgreSQL 16` via SQLAlchemy Async / Asyncpg):** Garantiza integridad referencial entre corredores, tramos, recorridos y eventos, además de soporte nativo para zonas horarias (`TIMESTAMPTZ`).
* **Frontend (`Leaflet` + HTML/JS servido por Nginx) $\rightarrow$ API (`HTTP/REST` Polling):** El navegador consulta `GET /api/v1/tiempo-real` cada 3 segundos para actualizar marcadores y colores de estado en el mapa de Bogotá sin requerir gestión de estado compleja de WebSockets[cite: 1].

---

## 5. Vistas Arquitectónicas (C4 y Secuencia UML)

### 5.1 Diagrama C4 - Nivel 1: Contexto del Sistema

```mermaid
C4Context
    title Diagrama de Contexto - Sistema de Vías Escolares de Bogotá

    Person(coordinador, "Coordinador de Movilidad", "Supervisa demoras en tiempo real y analiza el balance de corredores al cierre de jornada.")
    System(sistema, "Sistema Vías Escolares Bogotá", "Recibe telemetría de buses, detecta detenciones o pérdidas de señal y calcula indicadores por corredor y franja.")
    System_Ext(simulador, "Simulador de Flota Escolar", "Genera eventos de entrada/salida de tramos y reportes periódicos de velocidad.")

    Rel(simulador, sistema, "Envía eventos de telemetría y velocidad", "HTTP / JSON")
    Rel(coordinador, sistema, "Consulta mapa en tiempo real y tablero de jornada", "HTTP / Web")
```

### 5.2 Diagrama C4 - Nivel 2: Contenedores (Despliegue en EC2)

```mermaid
C4Container
    title Diagrama de Contenedores - Instancia EC2 (Docker Compose)

    Person(coordinador, "Coordinador de Movilidad", "Navegador Web")

    Container_Boundary(ec2, "AWS EC2 Instance (Docker Compose)") {
        Container(web, "Frontend Web (Nginx + Leaflet)", "HTML5, JS, Leaflet", "Renderiza mapa de tramos de Bogotá, estado de buses y tablero de indicadores.")
        Container(api, "API Backend", "Python 3.11, FastAPI", "Valida eventos, garantiza idempotencia, detecta timeouts y calcula agregaciones.")
        Container(sim, "Simulador de Buses", "Python 3.11, HTTPX", "Ejecuta escenarios de prueba de ficha y simulación de jornada.")
        ContainerDb(db, "Base de Datos", "PostgreSQL 16", "Almacena corredores, tramos, recorridos y eventos de telemetría con persistencia en volumen.")
    }

    Rel(coordinador, web, "Accede a la interfaz", "HTTP :80")
    Rel(web, api, "Consume endpoints REST", "HTTP/JSON :8000")
    Rel(sim, api, "Publica eventos (POST /eventos)", "HTTP/JSON :8000")
    Rel(api, db, "Lee y escribe datos transaccionales", "TCP/SQL :5432")
```

### 5.3 Diagrama de Secuencia UML: Ingestión Idempotente y Consulta de Tablero

```mermaid
sequenceDiagram
    autonumber
    actor Sim as Simulador Python
    participant API as FastAPI Backend
    participant DB as PostgreSQL
    actor Coord as Coordinador (Web)

    Note over Sim, DB: Flujo 1: Reporte de Entrada / Salida (Idempotente)
    Sim->>API: POST /api/v1/eventos {event_id, bus_id, tramo_id, tipo, vel, ts}
    API->>DB: BEGIN TRANSACTION
    API->>DB: INSERT INTO eventos_telemetria ... ON CONFLICT (event_id) DO NOTHING
    alt Evento Nuevo (rowcount == 1)
        alt tipo == ENTRADA
            API->>DB: INSERT INTO recorridos (estado='EN_CURSO', hora_entrada=ts)
        else tipo == SALIDA
            API->>DB: UPDATE recorridos SET estado='TERMINADO', hora_salida=ts
        end
        API->>DB: COMMIT
        API-->>Sim: 201 Created (Evento procesado)
    else Evento Duplicado (rowcount == 0)
        API->>DB: COMMIT (Sin cambios)
        API-->>Sim: 200 OK (Duplicado ignorado idempotentemente)
    end

    Note over Coord, DB: Flujo 2: Consulta del Tablero de Jornada
    Coord->>API: GET /api/v1/tablero?fecha=2026-11-27
    API->>DB: SELECT corredor, franja, SUM(dist)/SUM(tiempo), AVG(duracion), COUNT(DISTINCT bus_id) FROM recorridos TERMINADOS
    DB-->>API: Resultados agregados por corredor y franja
    API->>API: Formatea tramos sin recorridos terminados como "sin datos"
    API-->>Coord: 200 OK (JSON con métricas de jornada)
```
