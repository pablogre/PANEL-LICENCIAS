"""migrar_desde_gist.py
Script ONE-TIME para migrar datos del Gist a la BD MariaDB.

Uso:
    python migrar_desde_gist.py

Lee:
- licencias.json  (Gist publico)  -> tabla cliente
- panel_data.json (Gist privado)  -> tabla log_cambio

Es IDEMPOTENTE: podes ejecutarlo varias veces. Si un cliente ya existe en la BD,
lo actualiza. Si una entrada de log ya existe (mismo cuit + fecha), la saltea.
"""

import sys
from datetime import datetime
from flask import Flask

import config
from gist_manager import GistManager
from models import db, Cliente, LogCambio


def migrar_clientes(gm):
    """Migra clientes del Gist publico a la tabla cliente."""
    print("\n" + "─" * 60)
    print("  CLIENTES")
    print("─" * 60)

    licencias = gm.leer_licencias()
    if licencias is None:
        print("[ERROR] No se pudo leer el Gist de licencias")
        return 0

    clientes_dict = licencias.get('clientes', {})
    print(f"[*] Encontrados {len(clientes_dict)} clientes en el Gist")

    insertados = 0
    actualizados = 0

    for cuit, datos in clientes_dict.items():
        # Parsear fecha de vencimiento
        fecha_vto = None
        fv_str = datos.get('fecha_vencimiento', '')
        if fv_str:
            try:
                fecha_vto = datetime.strptime(fv_str, '%Y-%m-%d').date()
            except ValueError:
                print(f"   [!] fecha_vencimiento invalida en {cuit}: '{fv_str}', se deja en NULL")

        cliente = Cliente.query.get(cuit)

        if cliente is None:
            cliente = Cliente(
                cuit=cuit,
                razon_social=datos.get('razon_social', '') or '(sin razon social)',
                activo=bool(datos.get('activo', True)),
                mora=bool(datos.get('mora', False)),
                email=(datos.get('email') or '').strip() or None,
                telefono=(datos.get('telefono') or '').strip() or None,
                fecha_vencimiento=fecha_vto,
                observaciones=(datos.get('observaciones') or '').strip() or None,
            )
            db.session.add(cliente)
            insertados += 1
            print(f"   + INSERT {cuit} - {cliente.razon_social}")
        else:
            cliente.razon_social = datos.get('razon_social', cliente.razon_social) or cliente.razon_social
            cliente.activo = bool(datos.get('activo', cliente.activo))
            cliente.mora = bool(datos.get('mora', cliente.mora))
            cliente.email = (datos.get('email') or '').strip() or None
            cliente.telefono = (datos.get('telefono') or '').strip() or None
            cliente.fecha_vencimiento = fecha_vto
            cliente.observaciones = (datos.get('observaciones') or '').strip() or None
            actualizados += 1
            print(f"   ~ UPDATE {cuit} - {cliente.razon_social}")

    db.session.commit()
    print(f"\n[OK] Clientes: {insertados} insertados, {actualizados} actualizados")
    return insertados + actualizados


def migrar_log(gm):
    """Migra log_cambios del Gist privado a la tabla log_cambio."""
    print("\n" + "─" * 60)
    print("  LOG DE CAMBIOS")
    print("─" * 60)

    panel_data = gm.leer_panel_data()
    if panel_data is None:
        print("[!] No se pudo leer panel_data.json (Gist privado).")
        print("    Si todavia no lo configuraste, no hay log para migrar. Salteando.")
        return 0

    entradas = panel_data.get('log_cambios', [])
    print(f"[*] Encontradas {len(entradas)} entradas en el log")

    insertados = 0
    saltados = 0
    invalidos = 0

    for entrada in entradas:
        cuit = (entrada.get('cuit') or '').strip()
        fecha_str = entrada.get('fecha', '')

        try:
            fecha = datetime.fromisoformat(fecha_str)
        except (ValueError, TypeError):
            print(f"   [!] fecha invalida, salteando: '{fecha_str}'")
            invalidos += 1
            continue

        # Detectar duplicados por (cuit, fecha) ya que la fecha tiene microsegundos.
        existe = LogCambio.query.filter_by(cuit=cuit or None, fecha=fecha).first()
        if existe:
            saltados += 1
            continue

        log = LogCambio(
            cuit=cuit or None,
            razon_social=entrada.get('razon_social', '') or '(sin razon social)',
            fecha=fecha,
            accion=entrada.get('accion', 'desconocida'),
            detalle=(entrada.get('detalle') or '').strip() or None,
            valor_anterior=entrada.get('valor_anterior'),
            valor_nuevo=entrada.get('valor_nuevo'),
            usuario=entrada.get('usuario', 'admin') or 'admin',
        )
        db.session.add(log)
        insertados += 1

    db.session.commit()
    print(f"\n[OK] Log: {insertados} insertados, {saltados} ya existentes, {invalidos} invalidos")
    return insertados


def main():
    print("=" * 60)
    print("  MIGRACION GIST -> MariaDB (panel_factufacil)")
    print("=" * 60)

    # Validar config
    errores = config.validar_config()
    errores_criticos = [e for e in errores if 'API_TOKEN_LICENCIAS' not in e]
    # Para migrar no necesitamos API_TOKEN_LICENCIAS, pero si DATABASE_URL valido
    if errores_criticos:
        print("\n[ERROR] Hay problemas de configuracion:")
        for e in errores_criticos:
            print(f"   - {e}")
        sys.exit(1)

    # Configurar Flask + SQLAlchemy
    app = Flask(__name__)
    app.config['SQLALCHEMY_DATABASE_URI'] = config.DATABASE_URL
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
    db.init_app(app)

    with app.app_context():
        # Crear tablas si no existen
        print("\n[*] Creando tablas si no existen...")
        try:
            db.create_all()
            print("[OK] Tablas verificadas/creadas")
        except Exception as e:
            print(f"[ERROR] No se pudieron crear las tablas: {e}")
            print("        Verifica que la BD 'panel_factufacil' exista y la DATABASE_URL sea correcta.")
            sys.exit(1)

        # Probar conexion al Gist
        gm = GistManager()
        ok, msg = gm.test_conexion()
        if not ok:
            print(f"\n[ERROR] No se pudo conectar al Gist: {msg}")
            sys.exit(1)
        print(f"[OK] Conexion Gist: {msg}")

        # Migrar
        n_clientes = migrar_clientes(gm)
        n_log = migrar_log(gm)

        # Resumen final
        total_clientes = Cliente.query.count()
        total_log = LogCambio.query.count()

        print("\n" + "=" * 60)
        print(f"  RESUMEN")
        print("=" * 60)
        print(f"  Clientes en BD: {total_clientes}")
        print(f"  Entradas log:   {total_log}")
        print("=" * 60)
        print("\nProximo paso: configurar API_TOKEN_LICENCIAS en .env y reiniciar el panel.")


if __name__ == '__main__':
    main()
