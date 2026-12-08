# -*- coding: utf-8 -*-
"""
====================================================================
 backups_web.py  -  Expone los backups por HTTPS (protegido por clave)
====================================================================
Modulo autonomo. Se registra en el Flask del cliente con:

    from backups_web import registrar_backups_web
    registrar_backups_web(app, carpeta=r"C:\\CORRALON\\backups\\_local",
                          clave="UNA_CLAVE_LARGA_Y_SECRETA")

Deja disponibles (todas requieren ?clave=... o header X-Backup-Key):
    GET  /_backups/ping               -> {"ok": true}         (para probar)
    GET  /_backups/listar             -> lista de archivos {nombre, tamano, fecha}
    GET  /_backups/descargar/<nombre> -> descarga ese backup

Seguridad: compara la clave con hmac (tiempo constante). Sirve cualquier
archivo de la carpeta indicada (no permite salir de ahi).
====================================================================
"""
import os
import hmac
import datetime
from flask import Blueprint, request, jsonify, send_file, abort

_backups_bp = Blueprint("_backups_web", __name__)
_CARPETA = None
_CLAVE = None


def _clave_ok():
    entregada = request.args.get("clave") or request.headers.get("X-Backup-Key") or ""
    if not _CLAVE:
        return False
    return hmac.compare_digest(str(entregada), str(_CLAVE))


def _seguro(nombre):
    """Evita path traversal: solo el nombre de archivo, sin barras ni '..'."""
    base = os.path.basename(nombre)
    if base != nombre or ".." in nombre or "/" in nombre or "\\" in nombre:
        return None
    # Se permite cualquier archivo de la carpeta (backups .gz/.sql y tambien
    # documentos_*.zip). La seguridad la da el chequeo anti path-traversal de arriba.
    ruta = os.path.join(_CARPETA, base)
    if not os.path.isfile(ruta):
        return None
    return ruta


@_backups_bp.route("/_backups/ping")
def ping():
    if not _clave_ok():
        abort(403)
    return jsonify({"ok": True, "carpeta_existe": bool(_CARPETA and os.path.isdir(_CARPETA))})


@_backups_bp.route("/_backups/listar")
def listar():
    if not _clave_ok():
        abort(403)
    archivos = []
    if _CARPETA and os.path.isdir(_CARPETA):
        for n in os.listdir(_CARPETA):
            if os.path.isfile(os.path.join(_CARPETA, n)):
                r = os.path.join(_CARPETA, n)
                try:
                    st = os.stat(r)
                    archivos.append({
                        "nombre": n,
                        "tamano": st.st_size,
                        "fecha": datetime.datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds"),
                    })
                except OSError:
                    pass
    archivos.sort(key=lambda x: x["fecha"], reverse=True)
    return jsonify({"ok": True, "archivos": archivos})


@_backups_bp.route("/_backups/descargar/<path:nombre>")
def descargar(nombre):
    if not _clave_ok():
        abort(403)
    ruta = _seguro(nombre)
    if not ruta:
        abort(404)
    return send_file(ruta, as_attachment=True, download_name=os.path.basename(ruta))


def registrar_backups_web(app, carpeta, clave):
    """Registra el blueprint en el Flask del cliente."""
    global _CARPETA, _CLAVE
    _CARPETA = carpeta
    _CLAVE = clave
    if "_backups_web" not in app.blueprints:
        app.register_blueprint(_backups_bp)
    return True
