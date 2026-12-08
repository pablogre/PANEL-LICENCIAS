# 🔐 Panel Admin FactuFacil

Panel administrativo para gestionar licencias de clientes FactuFácil sin tener que editar manualmente el JSON en GitHub.

## 🎯 ¿Qué hace?

- Lee el Gist actual de licencias (el que leen los clientes)
- Permite ver el estado de todas las licencias en una pantalla
- Filtros por estado (activa/mora/bloqueada)
- En próximas sesiones: editar estados, registrar pagos, contactos, etc.

## 🏗️ Arquitectura

```
🌐 GitHub
   ├─ Gist público (existente):   licencias.json
   │  → Lo leen los clientes FactuFácil instalados
   │  → Estructura: {clientes: {cuit: {...}}}
   │
   └─ Gist privado (nuevo):       panel_data.json
      → Solo lo lee/escribe este panel
      → Tiene datos privados: pagos, notas, contactos, montos

🖥️ Panel Flask:
   - Sin DB local (todo en GitHub)
   - Lee y escribe ambos Gists vía API GitHub
   - Login simple (1 admin)
```

## 📋 Instalación

### 1. Clonar / copiar la carpeta

```bash
cd C:\
git clone https://github.com/pablogre/admin-factufacil.git panel-licencias
# o copiar manualmente la carpeta
```

### 2. Instalar dependencias

```bash
cd C:\panel-licencias
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Crear Personal Access Token de GitHub

1. Ir a https://github.com/settings/tokens
2. "Generate new token (classic)"
3. Note: `panel-admin-factufacil`
4. Expiration: `No expiration` (o lo que prefieras)
5. Scopes: marcar **solo `gist`**
6. Generate → COPIAR el token (solo se ve una vez)

### 4. Configurar .env

```bash
# Copiar la plantilla
copy .env.example .env

# Editar .env con un editor
notepad .env
```

Llenar los valores, principalmente:
- `GITHUB_TOKEN=ghp_...` (el token que creaste)
- `ADMIN_PASSWORD=...` (cambiar por una password tuya)
- `SECRET_KEY=...` (cualquier string random largo)

### 5. Correr el panel

```bash
python app.py
```

Abrir en el browser: http://localhost:5095

### 6. Crear el Gist privado (primera vez)

1. Login con admin / [tu pass]
2. Ir a "Setup" en el sidebar
3. Apretar "Crear Gist privado del panel"
4. Copiar el ID que aparece
5. Pegarlo en `.env` como `GIST_PANEL_ID=...`
6. Reiniciar Flask (Ctrl+C y `python app.py`)

## 🛡️ Seguridad

- El archivo `.env` NUNCA se sube a Git (está en `.gitignore`)
- El token tiene scope solo `gist` (no puede tocar tus repos)
- El Gist privado del panel es secret (no aparece en búsquedas)
- Login obligatorio para acceder al panel

## 🚧 Roadmap

- ✅ Sesión 1: Setup + lectura de licencias
- 🚧 Sesión 2: Edición de estados (activa/mora/bloqueada) + escritura en Gist
- 🚧 Sesión 3: Registro de pagos, vencimientos, alertas
- 🚧 Sesión 4: Botón WhatsApp, recordatorios, exports

## 🐛 Troubleshooting

### "No se pudo leer el Gist"
- Verificar que `GITHUB_TOKEN` en `.env` sea correcto
- Verificar que `GIST_LICENCIAS_ID` apunte al Gist correcto

### "Token inválido o sin permisos"
- El token debe tener scope `gist`
- Si vence, generar uno nuevo

### "Gist privado no se puede crear"
- El token debe tener scope `gist` (no solo `repo`)
- Verificar conexión a internet
