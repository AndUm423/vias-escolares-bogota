# Especificación de Requisitos y Reglas de Negocio
**Proyecto:** Grupo 1 · Estado de las vías escolares en Bogotá  
**Versión:** `v1.0.0`  

---

## 1. Propósito y Alcance
El sistema permite monitorear en tiempo real la circulación de los buses escolares en Bogotá, identificar demoras operativas diferenciando detenciones en vía de pérdidas de transmisión, y consolidar el balance de desempeño por corredor vial y franja horaria al cierre de la jornada[cite: 1].

---

## 2. Requisitos Funcionales (RF)

* **RF-01 · Registro de Catálogo Vial:** El sistema debe almacenar los corredores viales de Bogotá y sus tramos asociados, registrando para cada tramo su identificador, nombre, longitud en kilómetros (`longitud_km`) y un indicador booleano de uso exclusivo escolar (`es_exclusivo_escolar`)[cite: 1].
* **RF-02 · Ingestión Idempotente de Telemetría:** La API debe recibir eventos emitidos por los buses con identificador único (`event_id`), identificador de bus (`bus_id`), recorrido (`recorrido_id`), tramo (`tramo_id`), tipo de evento (`ENTRADA`, `REPORTE_VELOCIDAD`, `SALIDA`), velocidad (`velocidad_kmh`) y marca de tiempo (`timestamp`)[cite: 1]. Si se recibe un `event_id` previamente procesado, el sistema debe ignorarlo sin alterar conteos ni métricas[cite: 1].
* **RF-03 · Vista de Monitoreo en Tiempo Real:** La interfaz debe mostrar sobre un mapa o esquema vial el último tramo conocido de cada bus activo y la hora exacta de su último reporte, actualizándose dinámicamente ante la llegada de nuevos datos[cite: 1].
* **RF-04 · Diferenciación de Parada vs. Interrupción:** El sistema debe distinguir explícitamente entre un bus detenido por tráfico/parada (último reporte reciente con `velocidad_kmh == 0`) y una interrupción de transmisión (tiempo transcurrido desde el último reporte superior al umbral configurado)[cite: 1].
* **RF-05 · Tablero de Balance de Jornada:** Al cierre o durante la jornada, el coordinador debe poder consultar por corredor y franja horaria:
  * Velocidad media del corredor/franja[cite: 1].
  * Duración media por recorrido[cite: 1].
  * Cantidad de buses distintos que ingresaron a tramos de uso exclusivo escolar[cite: 1].

---

## 3. Reglas de Negocio (RN)

### RN-01 · Zona Horaria Oficial
Todas las marcas de tiempo, agrupaciones por franja horaria y reportes de jornada se procesan y presentan estrictamente en la zona horaria oficial de Bogotá (`America/Bogota`, UTC-5)[cite: 1].

### RN-02 · Criterio de Asignación de Franja Horaria
Cuando un recorrido inicia en una franja horaria y finaliza en una franja posterior (por ejemplo, entrada a las `06:55` y salida a las `07:05`), **el recorrido completo se contabiliza dentro de la franja horaria correspondiente a su hora de salida (`hora_salida`)**[cite: 1].  
*Justificación:* Un recorrido solo aporta al cálculo de velocidad media una vez finalizado; asignar la franja por el instante de cierre garantiza consistencia determinística y evita fraccionar distancias o tiempos de un mismo tramo[cite: 1].

### RN-03 · Cálculo de Velocidad Media
La velocidad media ($V_m$) de un corredor y franja horaria se calcula exclusivamente sobre **recorridos terminados** (con evento `ENTRADA` y evento `SALIDA` registrados), dividiendo la suma total de distancias recorridas entre la suma total de tiempos empleados[cite: 1]:

$$V_m = \frac{\sum_{i=1}^{n} \text{Distancia}_i\text{ (km)}}{\sum_{i=1}^{n} \text{Tiempo}_i\text{ (h)}}$$

*(No se utiliza el promedio aritmético simple de velocidades instantáneas)[cite: 1].*

### RN-04 · Manejo de Tramos sin Recorridos Terminados
Si un tramo o corredor no registra ningún recorrido terminado dentro de la franja consultada, el sistema debe evitar divisiones por cero y retornar explícitamente el estado **`"sin datos"`**[cite: 1].

### RN-05 · Conteo de Buses en Tramos Exclusivos
El indicador de buses en vías exclusivas contabiliza el número de vehículos únicos (`COUNT(DISTINCT bus_id)`) que registraron al menos un evento válido en tramos marcados con `es_exclusivo_escolar = TRUE` durante la jornada[cite: 1].

### RN-06 · Umbral de Pérdida de Transmisión

Se define un umbral máximo de silencio 
(`TIMEOUT_TRANSMISION_SEG = 30`). Si se cumple 
la siguiente condición:

$$
t_{\text{actual}} - t_{\text{último reporte}} > 30\,\text{s}
$$

El estado del bus pasa automáticamente a 
`SIN_TRANSMISION`, independientemente de si su 
última velocidad reportada fue mayor o igual a cero.

---

## 4. Requisitos No Funcionales (RNF)

* **RNF-01 · Despliegue en Sandbox AWS Academy:** La solución completa (Frontend, API, Base de Datos y Simulador) debe ejecutarse mediante contenedores Docker Compose dentro de los límites de cómputo y presupuesto del laboratorio[cite: 1].
* **RNF-02 · Desempeño (SLO):** El 95 % de las consultas al tablero (`GET /api/v1/tablero`) y reportes de telemetría (`POST /api/v1/eventos`) deben responder en menos de `250 ms` bajo carga nominal[cite: 1].
* **RNF-03 · Seguridad y Gestión de Secretos:** Ninguna credencial, contraseña de base de datos o llave privada debe almacenarse en el código fuente ni en las imágenes Docker[cite: 1]. Todas las consultas SQL deben ejecutarse mediante parámetros vinculados[cite: 1].
* **RNF-04 · Observabilidad:** Cada petición HTTP debe incluir un identificador de correlación (`X-Request-ID`) registrado en logs estructurados para permitir la trazabilidad de extremo a extremo[cite: 1].
