"""Panel Admin FactuFacil - app.py
Backend con MariaDB (SQLAlchemy) + endpoint publico con token API.

Reemplaza al sistema viejo basado en GitHub Gists.
"""

import os
from datetime import datetime, date, timedelta
from functools import wraps

from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify

import config
from models import db, Cliente, LogCambio


# ─── App Flask + SQLAlchemy ─────────────────────────────────
app = Flask(__name__)
app.secret_key = config.SECRET_KEY
app.config['SQLALCHEMY_DATABASE_URI'] = config.DATABASE_URL
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db.init_app(app)

# ─── Backups remotos (Recolector de Backups) ───────────────
# Expone /_backups/ping, /_backups/listar y /_backups/descargar/<nombre>
# (protegidos por clave). La carpeta es la que usa el Gestor de Backup.
from backups_web import registrar_backups_web
registrar_backups_web(
    app,
    carpeta=r"C:\panel-licencias\backups\_local",
    clave=getattr(config, 'BACKUP_CLAVE', None) or "mwPw7Dckj0mjZfcUr95T0noqVOjN-0vfH_NVnDQmf8w",
)


# ─── Constantes de reglas de negocio ────────────────────────
DIAS_TOLERANCIA_MORA = 10
DIAS_BLOQUEO_AUTOMATICO = 55


# ════════════════════════════════════════════════════════════
# DECORADORES
# ════════════════════════════════════════════════════════════

def login_requerido(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get('logueado'):
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return wrapper


# ════════════════════════════════════════════════════════════
# HELPERS DE NEGOCIO
# ════════════════════════════════════════════════════════════

def _agregar_log(cuit, razon_social, accion, detalle="", valor_anterior=None, valor_nuevo=None, usuario="admin"):
    """Crea una entrada en log_cambio. NO hace commit (lo hace el caller)."""
    log = LogCambio(
        cuit=cuit or None,
        razon_social=razon_social or "(sin razon social)",
        fecha=datetime.now(),
        accion=accion,
        detalle=detalle or None,
        valor_anterior=valor_anterior,
        valor_nuevo=valor_nuevo,
        usuario=usuario or "admin",
    )
    db.session.add(log)
    return log


def _calcular_estado_dinamico(fecha_vencimiento):
    """Devuelve (activo, mora) segun la fecha de vencimiento.

    Reglas:
      - Sin fecha             -> (True, False)
      - dias_vencido < 10     -> (True, False)
      - 10 <= dias < 55       -> (True, True)
      - dias_vencido >= 55    -> (False, False)
    """
    if not fecha_vencimiento:
        return (True, False)
    dias_vencido = (date.today() - fecha_vencimiento).days
    if dias_vencido >= DIAS_BLOQUEO_AUTOMATICO:
        return (False, False)
    elif dias_vencido >= DIAS_TOLERANCIA_MORA:
        return (True, True)
    else:
        return (True, False)


def _recalcular_estado_cliente(cliente, usuario="sistema"):
    """Actualiza activo/mora del cliente segun fecha_vencimiento. Loguea el
    cambio si hubo. NO desbloquea clientes (si activo=False, los respeta).
    Si override_manual=True, RESPETA el estado seteado a mano y no recalcula.
    NO hace commit (caller decide cuando).

    Returns:
        True si hubo cambios, False si no.
    """
    if not cliente.activo:
        return False
    # NUEVO: si esta seteado a mano, no recalcular automaticamente
    if cliente.override_manual:
        return False

    activo_actual = cliente.activo
    mora_actual = cliente.mora
    activo_nuevo, mora_nuevo = _calcular_estado_dinamico(cliente.fecha_vencimiento)

    if activo_actual == activo_nuevo and mora_actual == mora_nuevo:
        return False

    if not activo_nuevo:
        accion = "Bloqueo automatico"
        detalle = f"Bloqueo automatico (>= {DIAS_BLOQUEO_AUTOMATICO} dias vencido)"
    elif mora_nuevo and not mora_actual:
        accion = "Mora automatica"
        detalle = f"Marcado en mora (>= {DIAS_TOLERANCIA_MORA} dias vencido)"
    else:
        accion = "Mora automatica"
        detalle = "Salio de mora"

    _agregar_log(
        cuit=cliente.cuit,
        razon_social=cliente.razon_social,
        accion=accion,
        detalle=detalle,
        valor_anterior=f"activo={activo_actual}, mora={mora_actual}",
        valor_nuevo=f"activo={activo_nuevo}, mora={mora_nuevo}",
        usuario=usuario,
    )
    cliente.activo = activo_nuevo
    cliente.mora = mora_nuevo
    return True


def _recalcular_estado_todos(usuario="sistema"):
    """Recalcula el estado de TODOS los clientes activos. Hace commit al final.
    Returns: cantidad de cambios."""
    cambios = 0
    for cliente in Cliente.query.filter_by(activo=True).all():
        if _recalcular_estado_cliente(cliente, usuario=usuario):
            cambios += 1
    if cambios > 0:
        db.session.commit()
    return cambios


def _estado_visual(cliente):
    """Devuelve string legible del estado: 'activa' / 'mora' / 'bloqueada'."""
    if not cliente.activo:
        return 'bloqueada'
    if cliente.mora:
        return 'mora'
    return 'activa'


# ════════════════════════════════════════════════════════════
# RUTAS - LOGIN
# ════════════════════════════════════════════════════════════

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        usuario = request.form.get('usuario', '').strip()
        password = request.form.get('password', '')

        if usuario == config.ADMIN_USERNAME and password == config.ADMIN_PASSWORD:
            session['logueado'] = True
            session['usuario'] = usuario
            return redirect(url_for('dashboard'))

        flash('Usuario o contraseña incorrectos', 'danger')

    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


# ════════════════════════════════════════════════════════════
# RUTAS - PANEL
# ════════════════════════════════════════════════════════════

@app.route('/')
@login_requerido
def dashboard():
    """Dashboard: stats + alertas. Recalcula estado al entrar."""
    cant_cambios = _recalcular_estado_todos(usuario=session.get('usuario', 'admin'))
    if cant_cambios > 0:
        flash(f'🔄 Estado actualizado: {cant_cambios} cliente(s) cambiado(s)', 'info')

    total = Cliente.query.count()
    bloqueadas = Cliente.query.filter_by(activo=False).count()
    activas = Cliente.query.filter_by(activo=True, mora=False).count()
    mora = Cliente.query.filter_by(activo=True, mora=True).count()

    en_mora = []
    for c in Cliente.query.filter_by(activo=True, mora=True).all():
        en_mora.append({
            'cuit': c.cuit,
            'razon_social': c.razon_social,
            'fecha_vencimiento': c.fecha_vencimiento.strftime('%Y-%m-%d') if c.fecha_vencimiento else '',
        })

    return render_template('dashboard.html',
                           total=total, activas=activas, mora=mora, bloqueadas=bloqueadas,
                           en_mora=en_mora, error_lectura=False)


@app.route('/clientes')
@login_requerido
def clientes_lista():
    filtro_buscar = request.args.get('q', '').strip()
    filtro_estado = request.args.get('estado', 'todos')

    query = Cliente.query

    if filtro_buscar:
        like = f"%{filtro_buscar}%"
        query = query.filter(
            db.or_(Cliente.cuit.ilike(like), Cliente.razon_social.ilike(like))
        )

    if filtro_estado == 'activa':
        query = query.filter_by(activo=True, mora=False)
    elif filtro_estado == 'mora':
        query = query.filter_by(activo=True, mora=True)
    elif filtro_estado == 'bloqueada':
        query = query.filter_by(activo=False)

    clientes_db = query.order_by(Cliente.razon_social).all()

    clientes = []
    for c in clientes_db:
        clientes.append({
            'cuit': c.cuit,
            'razon_social': c.razon_social,
            'estado': _estado_visual(c),
            'activo': c.activo,
            'mora': c.mora,
            'fecha_vencimiento': c.fecha_vencimiento.strftime('%Y-%m-%d') if c.fecha_vencimiento else '',
            'telefono': c.telefono or '',
            'email': c.email or '',
            'observaciones': c.observaciones or '',
        })

    return render_template('clientes_lista.html',
                           clientes=clientes, total=len(clientes),
                           filtro_buscar=filtro_buscar, filtro_estado=filtro_estado)


@app.route('/cliente/<cuit>')
@login_requerido
def cliente_detalle(cuit):
    c = db.session.get(Cliente, cuit)
    if not c:
        flash(f'Cliente {cuit} no encontrado', 'danger')
        return redirect(url_for('clientes_lista'))

    cliente = {
        'cuit': c.cuit,
        'razon_social': c.razon_social,
        'estado': _estado_visual(c),
        'activo': c.activo,
        'mora': c.mora,
        'fecha_vencimiento': c.fecha_vencimiento.strftime('%Y-%m-%d') if c.fecha_vencimiento else '',
        'telefono': c.telefono or '',
        'email': c.email or '',
        'observaciones': c.observaciones or '',
        'notas_privadas': c.notas_privadas or '',
    }

    log_db = LogCambio.query.filter_by(cuit=cuit).order_by(LogCambio.fecha.desc()).limit(50).all()
    log_cliente = []
    for l in log_db:
        log_cliente.append({
            'id': l.id,
            'fecha': l.fecha.isoformat(),
            'accion': l.accion,
            'detalle': l.detalle or '',
            'valor_anterior': l.valor_anterior,
            'valor_nuevo': l.valor_nuevo,
            'usuario': l.usuario,
        })

    return render_template('clientes_detalle.html', cliente=cliente, log_cliente=log_cliente)


@app.route('/cliente-nuevo', methods=['GET', 'POST'])
@login_requerido
def cliente_nuevo():
    if request.method == 'POST':
        cuit = request.form.get('cuit', '').strip()
        razon_social = request.form.get('razon_social', '').strip()
        fecha_vencimiento_str = request.form.get('fecha_vencimiento', '').strip()
        telefono = request.form.get('telefono', '').strip()
        email = request.form.get('email', '').strip()
        observaciones = request.form.get('observaciones', '').strip()

        if not cuit or len(cuit) != 11 or not cuit.isdigit():
            flash('CUIT invalido (debe tener 11 digitos numericos)', 'danger')
            return render_template('cliente_nuevo.html')
        if not razon_social:
            flash('La razon social es obligatoria', 'danger')
            return render_template('cliente_nuevo.html')

        if db.session.get(Cliente, cuit):
            flash(f'Ya existe un cliente con CUIT {cuit}', 'warning')
            return redirect(url_for('cliente_detalle', cuit=cuit))

        fecha_vto = None
        if fecha_vencimiento_str:
            try:
                fecha_vto = datetime.strptime(fecha_vencimiento_str, '%Y-%m-%d').date()
            except ValueError:
                flash('Fecha de vencimiento invalida', 'danger')
                return render_template('cliente_nuevo.html')

        nuevo = Cliente(
            cuit=cuit,
            razon_social=razon_social,
            activo=True,
            mora=False,
            email=email or None,
            telefono=telefono or None,
            fecha_vencimiento=fecha_vto,
            observaciones=observaciones or "Cliente al dia",
        )
        db.session.add(nuevo)
        _agregar_log(
            cuit=cuit, razon_social=razon_social,
            accion="Alta cliente",
            detalle=f"Vencimiento: {fecha_vencimiento_str or 'sin fecha'}",
            usuario=session.get('usuario', 'admin'),
        )
        db.session.commit()

        flash(f'✅ Cliente {razon_social} creado correctamente', 'success')
        return redirect(url_for('cliente_detalle', cuit=cuit))

    return render_template('cliente_nuevo.html')


@app.route('/cliente/<cuit>/editar', methods=['POST'])
@login_requerido
def cliente_editar(cuit):
    c = db.session.get(Cliente, cuit)
    if not c:
        flash(f'Cliente {cuit} no encontrado', 'danger')
        return redirect(url_for('clientes_lista'))

    nueva_razon = request.form.get('razon_social', '').strip()
    nueva_fecha_str = request.form.get('fecha_vencimiento', '').strip()
    nuevo_telefono = request.form.get('telefono', '').strip()
    nuevo_email = request.form.get('email', '').strip()
    nuevas_obs = request.form.get('observaciones', '').strip()
    nuevas_notas = request.form.get('notas_privadas', '').strip()

    if not nueva_razon:
        flash('La razon social es obligatoria', 'danger')
        return redirect(url_for('cliente_detalle', cuit=cuit))

    nueva_fecha = None
    if nueva_fecha_str:
        try:
            nueva_fecha = datetime.strptime(nueva_fecha_str, '%Y-%m-%d').date()
        except ValueError:
            flash('Fecha invalida', 'danger')
            return redirect(url_for('cliente_detalle', cuit=cuit))

    cambios = []
    pares = [
        ('razon_social', c.razon_social, nueva_razon),
        ('fecha_vencimiento', c.fecha_vencimiento.strftime('%Y-%m-%d') if c.fecha_vencimiento else '', nueva_fecha_str),
        ('telefono', c.telefono or '', nuevo_telefono),
        ('email', c.email or '', nuevo_email),
        ('observaciones', c.observaciones or '', nuevas_obs),
        ('notas_privadas', c.notas_privadas or '', nuevas_notas),
    ]
    for campo, anterior, nuevo in pares:
        if anterior != nuevo:
            cambios.append(f"{campo}: '{anterior}' -> '{nuevo}'")

    c.razon_social = nueva_razon
    c.fecha_vencimiento = nueva_fecha
    c.telefono = nuevo_telefono or None
    c.email = nuevo_email or None
    c.observaciones = nuevas_obs or None
    c.notas_privadas = nuevas_notas or None

    if cambios:
        _agregar_log(
            cuit=cuit, razon_social=nueva_razon,
            accion="Edicion datos",
            detalle="; ".join(cambios),
            usuario=session.get('usuario', 'admin'),
        )

    db.session.commit()
    flash('✅ Datos actualizados', 'success')
    return redirect(url_for('cliente_detalle', cuit=cuit))


@app.route('/cliente/<cuit>/cambiar-estado', methods=['POST'])
@login_requerido
def cliente_cambiar_estado(cuit):
    """Cambia activo/mora manualmente. Estados validos: activa, mora, bloqueada."""
    c = db.session.get(Cliente, cuit)
    if not c:
        flash(f'Cliente {cuit} no encontrado', 'danger')
        return redirect(url_for('clientes_lista'))

    nuevo_estado = request.form.get('estado', '').strip()
    nuevas_obs = request.form.get('observaciones', '').strip()

    estado_anterior = _estado_visual(c)
    if nuevo_estado == 'activa':
        c.activo = True
        c.mora = False
    elif nuevo_estado == 'mora':
        c.activo = True
        c.mora = True
    elif nuevo_estado == 'bloqueada':
        c.activo = False
        c.mora = False
    else:
        flash(f'Estado invalido: {nuevo_estado}', 'danger')
        return redirect(url_for('cliente_detalle', cuit=cuit))

    # NUEVO: cambio manual desde el panel → tiene prioridad sobre la regla automatica
    c.override_manual = True

    if nuevas_obs:
        c.observaciones = nuevas_obs

    _agregar_log(
        cuit=cuit, razon_social=c.razon_social,
        accion="Cambio estado",
        valor_anterior=estado_anterior, valor_nuevo=nuevo_estado,
        usuario=session.get('usuario', 'admin'),
    )
    db.session.commit()
    flash(f'✅ Estado cambiado a: {nuevo_estado}', 'success')
    return redirect(url_for('cliente_detalle', cuit=cuit))


@app.route('/cliente/<cuit>/renovar', methods=['POST'])
@login_requerido
def cliente_renovar(cuit):
    """Renueva la licencia sumando N meses (cada mes vale 1 ciclo del dia 10)."""
    c = db.session.get(Cliente, cuit)
    if not c:
        flash(f'Cliente {cuit} no encontrado', 'danger')
        return redirect(url_for('clientes_lista'))

    try:
        meses = int(request.form.get('meses', 1))
        if meses < 1 or meses > 24:
            raise ValueError()
    except ValueError:
        flash('Cantidad de meses invalida', 'danger')
        return redirect(url_for('cliente_detalle', cuit=cuit))

    fecha_anterior_str = c.fecha_vencimiento.strftime('%Y-%m-%d') if c.fecha_vencimiento else '(sin fecha)'
    base = c.fecha_vencimiento or date.today()

    nuevo_anio = base.year
    nuevo_mes = base.month + meses
    while nuevo_mes > 12:
        nuevo_mes -= 12
        nuevo_anio += 1
    nueva_fecha = date(nuevo_anio, nuevo_mes, 10)

    c.fecha_vencimiento = nueva_fecha
    c.activo = True
    c.mora = False
    # NUEVO: fecha nueva → vuelve a logica automatica
    c.override_manual = False
    c.observaciones = "Cliente al dia"

    _agregar_log(
        cuit=cuit, razon_social=c.razon_social,
        accion="Renovacion",
        detalle=f"+{meses} mes(es)",
        valor_anterior=fecha_anterior_str, valor_nuevo=nueva_fecha.strftime('%Y-%m-%d'),
        usuario=session.get('usuario', 'admin'),
    )
    db.session.commit()
    flash(f'✅ Licencia renovada hasta {nueva_fecha.strftime("%Y-%m-%d")}', 'success')
    return redirect(url_for('cliente_detalle', cuit=cuit))


@app.route('/cliente/<cuit>/pagar', methods=['POST'])
@login_requerido
def cliente_pagar(cuit):
    """Registra un pago: nueva fecha = dia 10 del mes siguiente al de la fecha
    de vencimiento actual (o de hoy si no hay fecha)."""
    c = db.session.get(Cliente, cuit)
    if not c:
        flash(f'Cliente {cuit} no encontrado', 'danger')
        return redirect(url_for('clientes_lista'))

    fecha_anterior_str = c.fecha_vencimiento.strftime('%Y-%m-%d') if c.fecha_vencimiento else '(sin fecha)'
    base = c.fecha_vencimiento or date.today()

    if base.month == 12:
        nueva_fecha = date(base.year + 1, 1, 10)
    else:
        nueva_fecha = date(base.year, base.month + 1, 10)

    c.fecha_vencimiento = nueva_fecha
    c.activo = True
    c.mora = False
    # NUEVO: fecha nueva → vuelve a logica automatica
    c.override_manual = False
    c.observaciones = "Cliente al dia"

    _agregar_log(
        cuit=cuit, razon_social=c.razon_social,
        accion="Pago registrado",
        detalle=f"Vencimiento -> {nueva_fecha.strftime('%Y-%m-%d')}",
        valor_anterior=fecha_anterior_str, valor_nuevo=nueva_fecha.strftime('%Y-%m-%d'),
        usuario=session.get('usuario', 'admin'),
    )
    db.session.commit()
    flash(f'✅ Pago registrado. Nuevo vencimiento: {nueva_fecha.strftime("%Y-%m-%d")}', 'success')
    return redirect(url_for('cliente_detalle', cuit=cuit))


@app.route('/cliente/<cuit>/borrar-historial', methods=['POST'])
@login_requerido
def cliente_borrar_historial(cuit):
    cant = LogCambio.query.filter_by(cuit=cuit).delete()
    db.session.commit()
    if cant > 0:
        flash(f'✅ Se borraron {cant} entrada(s) del historial', 'success')
    else:
        flash('No habia entradas para borrar', 'info')
    return redirect(url_for('cliente_detalle', cuit=cuit))


@app.route('/cliente/<cuit>/borrar-entrada-log', methods=['POST'])
@login_requerido
def cliente_borrar_entrada_log(cuit):
    log_id = request.form.get('log_id', '').strip()
    if not log_id or not log_id.isdigit():
        flash('ID de entrada invalido', 'danger')
        return redirect(url_for('cliente_detalle', cuit=cuit))

    log = db.session.get(LogCambio, int(log_id))
    if not log or log.cuit != cuit:
        flash('Entrada no encontrada', 'danger')
        return redirect(url_for('cliente_detalle', cuit=cuit))

    db.session.delete(log)
    db.session.commit()
    flash('✅ Entrada del historial borrada', 'success')
    return redirect(url_for('cliente_detalle', cuit=cuit))


@app.route('/log-cambios')
@login_requerido
def log_cambios():
    log_db = LogCambio.query.order_by(LogCambio.fecha.desc()).limit(500).all()
    log = []
    for l in log_db:
        log.append({
            'fecha': l.fecha.isoformat(),
            'cuit': l.cuit or '',
            'razon_social': l.razon_social,
            'accion': l.accion,
            'detalle': l.detalle or '',
            'valor_anterior': l.valor_anterior,
            'valor_nuevo': l.valor_nuevo,
            'usuario': l.usuario,
        })
    return render_template('log_cambios.html', log=log)


@app.route('/setup')
@login_requerido
def setup():
    """Diagnostico de configuracion: BD y token API."""
    errores = config.validar_config()
    ok_bd = False
    cant_clientes = 0
    cant_logs = 0
    msg_bd = "Sin probar"
    try:
        cant_clientes = Cliente.query.count()
        cant_logs = LogCambio.query.count()
        ok_bd = True
        msg_bd = f"Conectado: {cant_clientes} clientes, {cant_logs} entradas de log"
    except Exception as e:
        msg_bd = f"Error: {e}"

    ok_token = bool(config.API_TOKEN_LICENCIAS) and len(config.API_TOKEN_LICENCIAS) >= 20
    msg_token = "OK" if ok_token else "Falta o demasiado corto (debe tener al menos 20 chars)"
    token_preview = (config.API_TOKEN_LICENCIAS[:10] + "..." + config.API_TOKEN_LICENCIAS[-4:]) if ok_token else ""

    endpoint_url = request.url_root.rstrip('/') + '/api/licencia/<cuit>'

    return render_template('setup.html',
                           errores_config=errores,
                           ok_bd=ok_bd, msg_bd=msg_bd,
                           cant_clientes=cant_clientes, cant_logs=cant_logs,
                           ok_token=ok_token, msg_token=msg_token,
                           token_preview=token_preview,
                           endpoint_url=endpoint_url)


# ════════════════════════════════════════════════════════════
# ENDPOINT PUBLICO PARA CLIENTES FACTUFACIL
# ════════════════════════════════════════════════════════════

@app.route('/api/licencia/<cuit>', methods=['GET'])
def api_licencia(cuit):
    """Endpoint publico que consultan los clientes FactuFacil instalados.
    Requiere header X-API-Token. Devuelve datos minimos de la licencia.
    """
    token = request.headers.get('X-API-Token', '').strip()
    if not config.API_TOKEN_LICENCIAS:
        return jsonify({'error': 'Servidor mal configurado: falta API_TOKEN_LICENCIAS'}), 500
    if not token or token != config.API_TOKEN_LICENCIAS:
        return jsonify({'error': 'Token invalido o ausente'}), 401

    if not cuit or not cuit.isdigit() or len(cuit) != 11:
        return jsonify({'error': 'CUIT invalido'}), 400

    cliente = db.session.get(Cliente, cuit)
    if not cliente:
        return jsonify({'error': 'Licencia no encontrada'}), 404

    # Recalcular estado dinamicamente y persistir si hubo cambios.
    if _recalcular_estado_cliente(cliente, usuario='api_consulta'):
        db.session.commit()

    return jsonify(cliente.to_dict_publico()), 200


# ════════════════════════════════════════════════════════════
# MAIN
# ════════════════════════════════════════════════════════════

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(host='0.0.0.0', port=config.FLASK_PORT, debug=config.FLASK_DEBUG)