<p align="center">
  <img src="app/static/icon.jpg" alt="SlotCraft API Logo" width="96" height="96" />
</p>

<h1 align="center">SlotCraft API</h1>

<p align="center">
  <strong>API REST multi-negocio para gestión de turnos y reservas diseñada para producción.</strong><br />
  Construida con Python 3.12, FastAPI, SQLAlchemy 2.0, Alembic y PostgreSQL.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/python-%233670A0.svg?style=for-the-badge&logo=python&logoColor=ffdd54" alt="Python 3.12" />
  <img src="https://img.shields.io/badge/fastapi-%23009688.svg?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/postgres-%23316192.svg?style=for-the-badge&logo=postgresql&logoColor=white" alt="PostgreSQL" />
  <img src="https://img.shields.io/badge/sqlalchemy-%23D71F00.svg?style=for-the-badge&logo=sqlalchemy&logoColor=white" alt="SQLAlchemy 2.0" />
  <img src="https://img.shields.io/badge/docker-%230db7ed.svg?style=for-the-badge&logo=docker&logoColor=white" alt="Docker" />
  <img src="https://img.shields.io/badge/OpenAPI-3.1-6BA539?style=flat-square&logo=openapiinitiative&logoColor=white" alt="OpenAPI 3.1" />
</p>

---

Diseñada para impulsar negocios con agenda de turnos (barberías, consultorios, estudios, canchas deportivas) con **manejo seguro de zonas horarias en UTC**, **cálculo dinámico de horarios disponibles**, **prevención de doble reserva bajo concurrencia**, **autenticación Argon2id + JWT con roles**, **rate limiting** y **observabilidad estructurada**.

---

## Galería del Proyecto

### Documentación OpenAPI 3.1 — Endpoints principales
| Estado, Autenticación y Negocios | Servicios, Disponibilidad y Turnos |
| :---: | :---: |
| ![Estado, Autenticación y Negocios](screenshots/Screenshot_5.png) | ![Servicios, Disponibilidad y Turnos](screenshots/Screenshot_6.png) |

### Autenticación OAuth2 / JWT integrada
![Modal OAuth2 Authorize en Swagger UI](screenshots/Screenshot_9.png)

### Esquemas Tipados (Pydantic v2 / OpenAPI 3.1)
| Modelos de Turnos, Disponibilidad y Negocios | Modelos de Servicios, Tokens y Usuarios |
| :---: | :---: |
| ![Schemas Parte 1](screenshots/Screenshot_7.png) | ![Schemas Parte 2](screenshots/Screenshot_8.png) |

---

## Aspectos Técnicos Destacados

- **Arquitectura Limpia por Capas:** Separación estricta entre `routers` (HTTP), `schemas` (contratos Pydantic v2), `services` (reglas de negocio), `models` (ORM SQLAlchemy 2.0) y `core` (seguridad, middlewares y errores).
- **Zonas Horarias IANA y UTC:** Cada negocio opera en su zona horaria validada (ej. `America/Argentina/Buenos_Aires`), mientras todos los turnos se persisten estrictamente en UTC y se devuelven en UTC y hora local.
- **Prevención de Doble Reserva:** Bloqueo a nivel de fila en PostgreSQL (`SELECT ... FOR UPDATE`) sobre el negocio padre, detección de solapamientos totales o parciales e índice compuesto en `(business_id, starts_at, ends_at, status)`.
- **Integridad de Datos y Dinero:** Precios en `NUMERIC(10, 2)` (`Decimal`, nunca `float`), claves primarias UUID y `CheckConstraint`s a nivel de base de datos (`ends_at > starts_at`, `price >= 0`, roles y estados válidos).
- **Seguridad y RBAC:** Contraseñas hasheadas con **Argon2id** (`pwdlib`), tokens **JWT** (`PyJWT`), flujo OAuth2 para Swagger/Scalar y control de acceso por roles (`owner`, `client`, `admin`) con aislamiento entre negocios.
- **Endurecimiento para Producción:** Rate limiting por ventana deslizante (`429` + `Retry-After`), headers `X-Request-ID` y `X-Process-Time-Ms`, formato uniforme de errores JSON, Docker y CI en GitHub Actions.

---

## Arquitectura

```text
app/
├── main.py                  # App factory, lifespan, cadena de middlewares y error handlers
├── core/
│   ├── config.py            # pydantic-settings tipado + normalización de URLs PostgreSQL
│   ├── security.py          # Hashing Argon2id y firma/validación JWT
│   ├── middleware.py        # X-Request-ID, logs de latencia y rate limiting
│   ├── rate_limit.py        # Limitador thread-safe por ventana deslizante
│   ├── exceptions.py        # Envoltorio uniforme de errores (400/401/403/404/409/422/429/500)
│   └── datetime_utils.py    # Normalización UTC entre SQLite y PostgreSQL
├── db/
│   ├── base.py              # DeclarativeBase + naming convention + mixins UUID/UTC
│   └── session.py           # Engine dual SQLite/PostgreSQL y dependencia get_db()
├── models/                  # SQLAlchemy 2.0: User, Business, Service, AvailabilityRule, Appointment
├── schemas/                 # DTOs y validadores Pydantic v2
├── services/                # Lógica de negocio (auth, negocios, motor de slots y reservas)
└── api/
    ├── portal.py            # Portal de Desarrolladores (/) y Scalar API Reference (/reference)
    ├── deps.py              # get_current_user y require_roles (RBAC)
    └── v1/routers/          # Endpoints REST versionados (/api/v1/*)
```

---

## Endpoints de la API (`/api/v1`)

| Módulo | Método y Ruta | Acceso | Descripción |
| :--- | :--- | :--- | :--- |
| **Estado** | `GET /health` | Público | Estado de la API + verificación real de DB (`SELECT 1`) |
| **Autenticación** | `POST /auth/register` | Público | Registrar cuenta `client` u `owner` |
| **Autenticación** | `POST /auth/login` | Público | Login JSON (devuelve Bearer JWT) |
| **Autenticación** | `POST /auth/token` | Público | Flujo OAuth2 para el botón **Authorize** en Swagger/Scalar |
| **Autenticación** | `GET /auth/me` | Auth | Obtener perfil del usuario autenticado |
| **Negocios** | `POST /businesses` | `owner` / `admin` | Crear negocio con zona horaria IANA y política de cancelación |
| **Negocios** | `GET /businesses` | Público | Buscar y paginar negocios activos |
| **Negocios** | `GET /businesses/{id}` | Público | Obtener detalle de un negocio |
| **Negocios** | `PATCH /businesses/{id}` | Owner / `admin` | Actualizar configuración del negocio |
| **Servicios** | `POST /businesses/{id}/services` | Owner / `admin` | Crear servicio reservable (duración y precio `Decimal`) |
| **Servicios** | `GET /businesses/{id}/services` | Público | Listar servicios de un negocio |
| **Servicios** | `PATCH /businesses/{id}/services/{service_id}` | Owner / `admin` | Actualizar un servicio |
| **Disponibilidad** | `POST /businesses/{id}/availability` | Owner / `admin` | Agregar ventana horaria semanal (sin solapamientos) |
| **Disponibilidad** | `GET /businesses/{id}/availability` | Público | Listar reglas semanales de disponibilidad |
| **Disponibilidad** | `DELETE /businesses/{id}/availability/{rule_id}` | Owner / `admin` | Eliminar regla de disponibilidad |
| **Horarios** | `GET /businesses/{id}/slots` | Público | Calcular horarios disponibles en UTC y hora local |
| **Turnos** | `POST /businesses/{id}/appointments` | Auth | Reservar turno (protegido contra doble reserva) |
| **Turnos** | `GET /appointments` | Auth | Listar turnos (filtrado por rol, estado y paginado) |
| **Turnos** | `GET /appointments/{id}` | Cliente / Owner | Obtener detalle de un turno |
| **Turnos** | `POST /appointments/{id}/cancel` | Cliente / Owner | Cancelar turno (valida ventana mínima de aviso) |
| **Turnos** | `POST /appointments/{id}/reschedule` | Cliente / Owner | Reprogramar turno de forma segura |

---

## Inicio Rápido (Desarrollo Local)

```powershell
# 1. Crear y activar entorno virtual
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Instalar aplicación y herramientas de desarrollo
pip install -e ".[dev]"

# 3. Configurar variables de entorno
Copy-Item .env.example .env

# 4. Aplicar migraciones de base de datos
alembic upgrade head

# 5. (Opcional) Cargar datos demo de "Barbería Don Carlos"
python scripts/seed_demo.py

# 6. Levantar servidor de desarrollo
uvicorn app.main:app --reload
```

- **Portal de Desarrolladores:** `http://127.0.0.1:8000/`
- **Scalar API Reference (UI Moderna):** `http://127.0.0.1:8000/reference`
- **Swagger UI:** `http://127.0.0.1:8000/docs`
- **ReDoc:** `http://127.0.0.1:8000/redoc`

---

## Ejecutar con Docker Compose (API + PostgreSQL 16)

```bash
docker compose up --build
```

Levanta PostgreSQL 16 con healthchecks, aplica `alembic upgrade head`, carga los datos demo (`SEED_DEMO_DATA=true`) y expone la API en `http://localhost:8000/`.

---

## Deploy en 1 Clic (Render)

Este repositorio incluye [render.yaml](render.yaml) para provisionar automáticamente:
1. Base de datos **PostgreSQL** administrada (`slotcraft-db`)
2. Servicio web **SlotCraft API** contenerizado (`slotcraft-api`) con migraciones automáticas, health check (`/api/v1/health`), datos demo precargados y `SECRET_KEY` autogenerado.

En Render Dashboard: **New + → Blueprint → Conectar este repositorio → Apply**.

---

## Tests y Calidad de Código

```powershell
# Correr suite completa (20 tests unitarios y de integración)
pytest

# Correr linter
ruff check .

# Verificar reversibilidad de migraciones
alembic downgrade base
alembic upgrade head
```
