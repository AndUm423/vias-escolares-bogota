# Sistema de Monitoreo y Balance de Vías Escolares de Bogotá (Grupo 1)

**Versión presentada:** `v1.0.0`  
**Autor:** Edgar Andrés Umaña Pire (`eaumanap@udistrital.edu.co`)  

## Enlaces de Documentación y Evidencias
* [Documento de Arquitectura y Decisiones (ADR-001)](docs/adr/ADR-001-tablero-y-consistencia.md)
* [Especificación de Requisitos y Reglas de Negocio](docs/requisitos.md)
* [Plan de Pruebas, Escalamiento y Evidencias](docs/plan-pruebas.md)
* [Registro de Uso de Inteligencia Artificial (RA6)](docs/uso-ia.md)

---

## 1. Arquitectura y Justificación Tecnológica
* **FastAPI (Python 3.11):** Ingestión asíncrona de eventos, validación estricta con Pydantic y contrato OpenAPI automático.
* **PostgreSQL 16:** Persistencia relacional con soporte nativo de zona horaria (`America/Bogota`), índices compuestos y garantía de idempotencia mediante clave primaria `event_id` (`ON CONFLICT DO NOTHING`).
* **Nginx + Leaflet:** Interfaz web ligera con mapa interactivo de Bogotá y proxy inverso hacia la API.
* **Docker Compose sobre EC2 vs. Kubernetes:** Dado el presupuesto acotado del sandbox de AWS Academy y la escala del dominio (decenas/cientos de buses), una instancia `t3.small` con Docker Compose ofrece aislamiento de procesos, reinicio automático y consumo mínimo de RAM sin el costo operativo ni de control plane de un clúster EKS.

## 2. Requisitos de Infraestructura en AWS Academy
* **Región recomendada:** `us-east-1` (N. Virginia).
* **Instancia EC2:** `t3.small` (2 vCPU, 2 GiB RAM, 20 GiB EBS gp3) con Ubuntu Server 22.04/24.04 LTS.
* **Permisos y Security Group:**
  * Rol IAM estándar del laboratorio (`LabInstanceProfile`).
  * Reglas de entrada (Inbound): TCP `22` (SSH desde IP del operador), TCP `80` (Interfaz Web y Proxy API), TCP `8000` (API directa para pruebas de carga).
* **Gestión de Secretos:** Ninguna credencial se almacena en el repositorio. Se utiliza un archivo local `deploy/.env` (excluido en `.gitignore`) basado en `deploy/.env.example`.

## 3. Comandos de Despliegue, Pruebas y Operación

### A. Arranque desde cero (copia limpia del repositorio)
```bash
git clone [https://github.com/AndUm423/vias-escolares-bogota.git](https://github.com/AndUm423/vias-escolares-bogota.git)
cd vias-escolares-bogota
cp deploy/.env.example deploy/.env
# Editar deploy/.env si se desea cambiar la contraseña de PostgreSQL
docker compose -f deploy/docker-compose.yml up -d --build