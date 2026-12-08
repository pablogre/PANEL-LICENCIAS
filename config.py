"""Configuración del Panel Admin FactuFacil.
Lee variables del archivo .env."""

import os
from dotenv import load_dotenv

# Cargar .env del directorio actual
load_dotenv()

# ── GitHub ──────────────────────────────────────────────
GITHUB_TOKEN = os.environ.get('GITHUB_TOKEN', '')

# Gist con licencias (que leen los clientes)
GIST_LICENCIAS_ID = os.environ.get('GIST_LICENCIAS_ID', '77854e5d55d01018af8a4cab8ab5cc30')
GIST_LICENCIAS_FILENAME = os.environ.get('GIST_LICENCIAS_FILENAME', 'licencias.json')

# Gist privado con datos del panel
GIST_PANEL_ID = os.environ.get('GIST_PANEL_ID', '')
GIST_PANEL_FILENAME = os.environ.get('GIST_PANEL_FILENAME', 'panel_data.json')

# ── Login ───────────────────────────────────────────────
ADMIN_USERNAME = os.environ.get('ADMIN_USERNAME', 'admin')
ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', 'FactuFacil2026Admin')

# ── Flask ───────────────────────────────────────────────
SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-key-cambiame-en-produccion')
FLASK_PORT = int(os.environ.get('FLASK_PORT', 5095))
FLASK_DEBUG = os.environ.get('FLASK_DEBUG', 'true').lower() == 'true'

# ── Base de datos MariaDB ──────────────────────────────
# Formato: mysql+pymysql://USER:PASS@HOST:PORT/DBNAME?charset=utf8mb4
DATABASE_URL = os.environ.get(
    'DATABASE_URL',
    'mysql+pymysql://panel_user:CAMBIAR_PASSWORD@localhost:3306/panel_factufacil?charset=utf8mb4'
)

# ── Token API (lo usan los clientes FactuFacil para consultar /api/licencia) ──
# Generar con: python -c "import secrets; print('tk_' + secrets.token_urlsafe(32))"
API_TOKEN_LICENCIAS = os.environ.get('API_TOKEN_LICENCIAS', '')

# ── URLs útiles ──────────────────────────────────────────
GIST_LICENCIAS_RAW_URL = f"https://gist.githubusercontent.com/pablogre/{GIST_LICENCIAS_ID}/raw/{GIST_LICENCIAS_FILENAME}"
GITHUB_API_BASE = "https://api.github.com"


def validar_config():
    """Valida que la configuración esté completa.
    Devuelve lista de errores."""
    errores = []
    if not GITHUB_TOKEN or GITHUB_TOKEN == 'ghp_REEMPLAZAR_CON_TU_TOKEN_AQUI':
        errores.append("Falta configurar GITHUB_TOKEN en .env")
    if not GIST_LICENCIAS_ID:
        errores.append("Falta GIST_LICENCIAS_ID en .env")
    if 'CAMBIAR_PASSWORD' in DATABASE_URL:
        errores.append("Falta configurar DATABASE_URL en .env (todavia tiene CAMBIAR_PASSWORD)")
    if not API_TOKEN_LICENCIAS:
        errores.append("Falta configurar API_TOKEN_LICENCIAS en .env (generar con secrets.token_urlsafe)")
    return errores
