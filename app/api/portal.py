from typing import Annotated

from fastapi import APIRouter, Depends, Response
from fastapi.openapi.docs import get_redoc_html, get_swagger_ui_html
from fastapi.responses import HTMLResponse

from app.core.config import Settings, get_settings

router = APIRouter(include_in_schema=False)

FAVICON_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128">
  <defs>
    <linearGradient id="g" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#6366f1"/>
      <stop offset="100%" stop-color="#10b981"/>
    </linearGradient>
  </defs>
  <rect width="128" height="128" rx="28" fill="url(#g)"/>
  <text x="64" y="82" text-anchor="middle" font-family="monospace" font-weight="700"
    font-size="54" fill="#ffffff">SC</text>
</svg>"""


def _render_portal_html(settings: Settings) -> str:
    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{settings.app_name} — Portal de Desarrolladores</title>
  <link rel="icon" type="image/svg+xml" href="/favicon.svg" />
  <link rel="preconnect" href="https://fonts.googleapis.com" />
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin />
  <link
    href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap"
    rel="stylesheet"
  />
  <style>
    :root {{
      --bg: #090b10;
      --surface: #111520;
      --surface-hover: #171c2b;
      --border: rgba(255, 255, 255, 0.08);
      --border-strong: rgba(255, 255, 255, 0.16);
      --text: #f3f5f9;
      --muted: #94a3b8;
      --accent: #6366f1;
      --accent-soft: rgba(99, 102, 241, 0.15);
      --green: #10b981;
      --green-soft: rgba(16, 185, 129, 0.14);
      --amber: #f59e0b;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    body {{
      font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
      background:
        radial-gradient(900px 480px at 15% -10%, rgba(99, 102, 241, 0.22), transparent 60%),
        radial-gradient(700px 420px at 85% 0%, rgba(16, 185, 129, 0.12), transparent 55%),
        var(--bg);
      color: var(--text);
      min-height: 100vh;
      line-height: 1.6;
      -webkit-font-smoothing: antialiased;
    }}
    .container {{
      max-width: 1040px;
      margin: 0 auto;
      padding: 40px 24px 72px;
    }}
    header {{
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 16px;
      padding-bottom: 36px;
      border-bottom: 1px solid var(--border);
      flex-wrap: wrap;
    }}
    .brand {{
      display: flex;
      align-items: center;
      gap: 12px;
    }}
    .logo {{
      width: 38px;
      height: 38px;
      border-radius: 10px;
      background: linear-gradient(135deg, #6366f1, #10b981);
      display: grid;
      place-items: center;
      font-family: "JetBrains Mono", monospace;
      font-weight: 700;
      font-size: 15px;
      color: #fff;
      box-shadow: 0 8px 24px rgba(99, 102, 241, 0.35);
    }}
    .brand-name {{
      font-size: 18px;
      font-weight: 700;
      letter-spacing: -0.02em;
    }}
    .version-pill {{
      font-family: "JetBrains Mono", monospace;
      font-size: 12px;
      padding: 3px 9px;
      border-radius: 999px;
      background: var(--accent-soft);
      color: #a5b4fc;
      border: 1px solid rgba(99, 102, 241, 0.3);
    }}
    .status-badge {{
      display: inline-flex;
      align-items: center;
      gap: 8px;
      font-size: 13px;
      font-weight: 500;
      padding: 7px 14px;
      border-radius: 999px;
      background: var(--green-soft);
      color: #6ee7b7;
      border: 1px solid rgba(16, 185, 129, 0.28);
    }}
    .dot {{
      width: 8px;
      height: 8px;
      border-radius: 50%;
      background: var(--green);
      box-shadow: 0 0 10px var(--green);
    }}
    .hero {{
      padding: 52px 0 40px;
    }}
    .eyebrow {{
      font-family: "JetBrains Mono", monospace;
      font-size: 12px;
      text-transform: uppercase;
      letter-spacing: 0.12em;
      color: #a5b4fc;
      margin-bottom: 14px;
    }}
    h1 {{
      font-size: clamp(32px, 5vw, 48px);
      font-weight: 700;
      letter-spacing: -0.035em;
      line-height: 1.12;
      max-width: 780px;
      margin-bottom: 18px;
    }}
    .subtitle {{
      font-size: 17px;
      color: var(--muted);
      max-width: 680px;
      margin-bottom: 30px;
    }}
    .cta-row {{
      display: flex;
      flex-wrap: wrap;
      gap: 12px;
    }}
    .btn {{
      display: inline-flex;
      align-items: center;
      gap: 8px;
      padding: 12px 20px;
      border-radius: 10px;
      font-size: 14px;
      font-weight: 600;
      text-decoration: none;
      transition: transform 0.15s ease, background 0.15s ease, border-color 0.15s ease;
    }}
    .btn-primary {{
      background: var(--accent);
      color: #fff;
      box-shadow: 0 10px 28px rgba(99, 102, 241, 0.35);
    }}
    .btn-primary:hover {{ background: #4f46e5; transform: translateY(-1px); }}
    .btn-secondary {{
      background: var(--surface);
      color: var(--text);
      border: 1px solid var(--border-strong);
    }}
    .btn-secondary:hover {{ background: var(--surface-hover); transform: translateY(-1px); }}
    .grid {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
      gap: 16px;
      margin-top: 40px;
    }}
    .card {{
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 20px;
    }}
    .card h3 {{
      font-size: 15px;
      font-weight: 600;
      margin-bottom: 6px;
    }}
    .card p {{
      font-size: 13.5px;
      color: var(--muted);
    }}
    .quickstart {{
      margin-top: 28px;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 14px;
      padding: 22px 24px;
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(280px, 1fr));
      gap: 20px;
    }}
    .qs-title {{
      font-size: 13px;
      font-weight: 600;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: #a5b4fc;
      margin-bottom: 10px;
      font-family: "JetBrains Mono", monospace;
    }}
    code {{
      font-family: "JetBrains Mono", monospace;
      font-size: 12.5px;
      background: rgba(255, 255, 255, 0.06);
      padding: 2px 6px;
      border-radius: 6px;
      color: #e2e8f0;
    }}
    .cred-list {{
      list-style: none;
      display: flex;
      flex-direction: column;
      gap: 8px;
      font-size: 13.5px;
      color: var(--muted);
    }}
    footer {{
      margin-top: 52px;
      padding-top: 24px;
      border-top: 1px solid var(--border);
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 12px;
      font-size: 13px;
      color: var(--muted);
    }}
  </style>
</head>
<body>
  <div class="container">
    <header>
      <div class="brand">
        <div class="logo">SC</div>
        <span class="brand-name">{settings.app_name}</span>
        <span class="version-pill">v{settings.app_version}</span>
      </div>
      <div class="status-badge" id="status-badge">
        <span class="dot" id="status-dot"></span>
        <span id="status-text">Verificando estado en vivo...</span>
      </div>
    </header>

    <section class="hero">
      <div class="eyebrow">Python 3.12 · FastAPI · PostgreSQL · SQLAlchemy 2.0</div>
      <h1>API REST multi-negocio para gestión de turnos diseñada para producción.</h1>
      <p class="subtitle">
        Cálculo dinámico de horarios en UTC, prevención de doble reserva bajo concurrencia,
        autenticación Argon2id + JWT con roles y control de tráfico por rate limiting.
      </p>
      <div class="cta-row">
        <a class="btn btn-primary" href="/reference">Abrir Documentación Interactiva (Scalar) →</a>
        <a class="btn btn-secondary" href="/docs">Swagger UI</a>
        <a class="btn btn-secondary" href="/redoc">ReDoc</a>
        <a class="btn btn-secondary" href="/openapi.json">OpenAPI 3.1 JSON</a>
      </div>
    </section>

    <section class="grid">
      <div class="card">
        <h3>Zonas Horarias UTC e IANA</h3>
        <p>
          Cada negocio define su agenda en horario local mientras los turnos se persisten
          estrictamente en UTC y se devuelven en hora local y UTC.
        </p>
      </div>
      <div class="card">
        <h3>Cero Doble Reserva</h3>
        <p>
          Bloqueo a nivel de fila en PostgreSQL (<code>FOR UPDATE</code>) y detección de
          solapamientos totales o parciales ante reservas concurrentes.
        </p>
      </div>
      <div class="card">
        <h3>Seguridad Argon2id + JWT</h3>
        <p>
          Control de acceso por roles (<code>owner</code>, <code>client</code>, <code>admin</code>)
          con aislamiento entre negocios y políticas de cancelación anticipada.
        </p>
      </div>
      <div class="card">
        <h3>Estándar de Producción</h3>
        <p>
          Respuestas de error uniformes, trazabilidad con <code>X-Request-ID</code>, medición de
          latencia, rate limiting por ventana deslizante y migraciones con Alembic.
        </p>
      </div>
    </section>

    <section class="quickstart">
      <div>
        <div class="qs-title">Cuentas Demo (Precargadas)</div>
        <ul class="cred-list">
          <li>Dueño: <code>carlos@barberia.com</code> / <code>BarberPass123!</code></li>
          <li>Cliente: <code>cliente@slotcraft.dev</code> / <code>ClientPass123!</code></li>
        </ul>
      </div>
      <div>
        <div class="qs-title">Endpoint Base y Estado</div>
        <ul class="cred-list">
          <li>Prefijo REST: <code>{settings.api_v1_prefix}</code></li>
          <li>Health Check: <code>GET {settings.api_v1_prefix}/health</code></li>
        </ul>
      </div>
    </section>

    <footer>
      <span>SlotCraft API · Motor de Turnos Multi-Negocio</span>
      <span>Entorno: <code>{settings.environment}</code></span>
    </footer>
  </div>

  <script>
    (async () => {{
      const text = document.getElementById("status-text");
      const dot = document.getElementById("status-dot");
      const badge = document.getElementById("status-badge");
      try {{
        const res = await fetch("{settings.api_v1_prefix}/health");
        const data = await res.json();
        const ms = res.headers.get("X-Process-Time-Ms");
        if (res.ok && data.status === "ok") {{
          const latency = ms ? ` · ${{ms}}ms` : "";
          text.textContent = `Operativo · DB ${{data.database.toUpperCase()}}${{latency}}`;
        }} else {{
          throw new Error("Degradado");
        }}
      }} catch (_err) {{
        text.textContent = "Servicio Degradado";
        dot.style.background = "#f59e0b";
        dot.style.boxShadow = "0 0 10px #f59e0b";
        badge.style.color = "#fcd34d";
      }}
    }})();
  </script>
</body>
</html>
"""


def _render_scalar_html(settings: Settings) -> str:
    return f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{settings.app_name} — Referencia Interactiva de API</title>
  <link rel="icon" type="image/svg+xml" href="/favicon.svg" />
  <style>
    body {{ margin: 0; padding: 0; background: #090b10; }}
  </style>
</head>
<body>
  <script
    id="api-reference"
    data-url="/openapi.json"
    data-configuration='{{"theme":"deepSpace","layout":"modern","darkMode":true,"defaultHttpClient":{{"targetKey":"js","clientKey":"fetch"}}}}'
  ></script>
  <script src="https://cdn.jsdelivr.net/npm/@scalar/api-reference"></script>
</body>
</html>
"""


@router.get("/favicon.svg")
def favicon() -> Response:
    return Response(content=FAVICON_SVG, media_type="image/svg+xml")


@router.get("/docs", response_class=HTMLResponse)
def custom_swagger_ui(
    settings: Annotated[Settings, Depends(get_settings)],
) -> HTMLResponse:
    return get_swagger_ui_html(
        openapi_url="/openapi.json",
        title=f"{settings.app_name} — Swagger UI",
        swagger_favicon_url="/favicon.svg",
    )


@router.get("/redoc", response_class=HTMLResponse)
def custom_redoc_ui(
    settings: Annotated[Settings, Depends(get_settings)],
) -> HTMLResponse:
    return get_redoc_html(
        openapi_url="/openapi.json",
        title=f"{settings.app_name} — ReDoc",
        redoc_favicon_url="/favicon.svg",
    )


@router.get("/", response_class=HTMLResponse)
def developer_portal(
    settings: Annotated[Settings, Depends(get_settings)],
) -> HTMLResponse:
    return HTMLResponse(content=_render_portal_html(settings))


@router.get("/reference", response_class=HTMLResponse)
def scalar_api_reference(
    settings: Annotated[Settings, Depends(get_settings)],
) -> HTMLResponse:
    return HTMLResponse(content=_render_scalar_html(settings))
