"""GistManager: lee y escribe Gists vía API GitHub.

Maneja los 2 Gists del panel:
  1. licencias.json (público, leído por clientes FactuFacil)
  2. panel_data.json (privado, solo el panel admin lo edita)

Para escribir requiere un Personal Access Token con scope "gist".
"""

import json
import requests
from datetime import datetime
import config


class GistManager:
    """Maneja interacciones con la API de GitHub Gists."""

    def __init__(self):
        self.token = config.GITHUB_TOKEN
        self.gist_licencias_id = config.GIST_LICENCIAS_ID
        self.gist_panel_id = config.GIST_PANEL_ID
        self.headers = {
            'Authorization': f'token {self.token}',
            'Accept': 'application/vnd.github+json',
            'X-GitHub-Api-Version': '2022-11-28'
        }

    # ─────────────────────────────────────────────────────────
    # LECTURA
    # ─────────────────────────────────────────────────────────

    def leer_licencias(self):
        """Lee el Gist público de licencias. Sin token requerido,
        pero igual usamos token por las dudas (rate limit más alto).
        
        Returns:
            dict con la estructura {clientes: {...}} o None si falla.
        """
        try:
            url = f"{config.GITHUB_API_BASE}/gists/{self.gist_licencias_id}"
            resp = requests.get(url, headers=self.headers, timeout=15)

            if resp.status_code != 200:
                print(f"❌ Error leyendo licencias.json: HTTP {resp.status_code}")
                return None

            gist_data = resp.json()
            archivo = gist_data['files'].get(config.GIST_LICENCIAS_FILENAME)
            if not archivo:
                print(f"❌ No se encontró el archivo {config.GIST_LICENCIAS_FILENAME} en el Gist")
                return None

            return json.loads(archivo['content'])
        except Exception as e:
            print(f"❌ Excepción al leer licencias: {e}")
            return None

    def leer_panel_data(self):
        """Lee el Gist privado con datos del panel.
        Si el GIST_PANEL_ID está vacío, intenta crearlo.
        
        Returns:
            dict con datos del panel, o None si falla.
        """
        if not self.gist_panel_id:
            print("⚠️ GIST_PANEL_ID vacío. Hay que crear el Gist privado primero.")
            return None

        try:
            url = f"{config.GITHUB_API_BASE}/gists/{self.gist_panel_id}"
            resp = requests.get(url, headers=self.headers, timeout=15)

            if resp.status_code != 200:
                print(f"❌ Error leyendo panel_data.json: HTTP {resp.status_code}")
                return None

            gist_data = resp.json()
            archivo = gist_data['files'].get(config.GIST_PANEL_FILENAME)
            if not archivo:
                # El Gist existe pero no tiene el archivo aún → estructura vacía
                return {"clientes": {}, "log_cambios": [], "config": {}}

            return json.loads(archivo['content'])
        except Exception as e:
            print(f"❌ Excepción al leer panel_data: {e}")
            return None

    # ─────────────────────────────────────────────────────────
    # ESCRITURA
    # ─────────────────────────────────────────────────────────

    def actualizar_licencias(self, datos_nuevos, descripcion="Update via panel admin"):
        """Actualiza el contenido del Gist licencias.json.
        
        Args:
            datos_nuevos: dict con la estructura {clientes: {...}}
            descripcion: descripción del commit en el Gist
            
        Returns:
            True si OK, False si falló.
        """
        return self._actualizar_gist(
            self.gist_licencias_id,
            config.GIST_LICENCIAS_FILENAME,
            datos_nuevos,
            descripcion
        )

    def actualizar_panel_data(self, datos_nuevos, descripcion="Update panel data"):
        """Actualiza el Gist privado con datos del panel."""
        if not self.gist_panel_id:
            print("❌ No se puede actualizar panel_data: GIST_PANEL_ID vacío")
            return False
        return self._actualizar_gist(
            self.gist_panel_id,
            config.GIST_PANEL_FILENAME,
            datos_nuevos,
            descripcion
        )

    def _actualizar_gist(self, gist_id, filename, datos, descripcion):
        """Helper: actualiza un Gist con datos en formato JSON."""
        try:
            url = f"{config.GITHUB_API_BASE}/gists/{gist_id}"
            payload = {
                "description": descripcion,
                "files": {
                    filename: {
                        "content": json.dumps(datos, ensure_ascii=False, indent=2)
                    }
                }
            }
            resp = requests.patch(url, headers=self.headers, json=payload, timeout=20)

            if resp.status_code == 200:
                print(f"✅ Gist {filename} actualizado correctamente")
                return True
            else:
                print(f"❌ Error actualizando Gist: HTTP {resp.status_code}")
                print(f"   Respuesta: {resp.text[:200]}")
                return False
        except Exception as e:
            print(f"❌ Excepción al actualizar Gist: {e}")
            return False

    # ─────────────────────────────────────────────────────────
    # CREACIÓN INICIAL DEL GIST PRIVADO
    # ─────────────────────────────────────────────────────────

    def crear_gist_licencias_secret(self):
        """Crea un Gist NUEVO secret con el contenido actual del Gist público.
        Esto es para migrar de público a secret sin tocar los clientes
        durante la transición.
        
        Returns:
            (gist_id_nuevo, mensaje) si OK, (None, error) si falla.
        """
        try:
            # 1. Leer contenido actual del Gist viejo (público)
            contenido_actual = self.leer_licencias()
            if contenido_actual is None:
                return None, "No se pudo leer el Gist actual"

            # 2. Crear Gist nuevo SECRET con el mismo contenido
            url = f"{config.GITHUB_API_BASE}/gists"
            payload = {
                "description": "Sistema de licencias FactuFacil (Secret - Migrado)",
                "public": False,  # ← SECRET
                "files": {
                    config.GIST_LICENCIAS_FILENAME: {
                        "content": json.dumps(contenido_actual, ensure_ascii=False, indent=2)
                    }
                }
            }
            resp = requests.post(url, headers=self.headers, json=payload, timeout=20)

            if resp.status_code == 201:
                gist_id = resp.json()['id']
                return gist_id, f"Gist secret creado con ID: {gist_id}"
            else:
                return None, f"Error HTTP {resp.status_code}: {resp.text[:200]}"

        except Exception as e:
            return None, f"Excepción: {e}"

    def crear_gist_panel_data(self):
        """Crea el Gist privado para datos del panel (primera vez).
        Devuelve el ID del Gist creado, o None si falla.
        
        IMPORTANTE: el ID hay que copiarlo manualmente al .env como GIST_PANEL_ID.
        """
        try:
            url = f"{config.GITHUB_API_BASE}/gists"
            estructura_inicial = {
                "clientes": {},
                "log_cambios": [],
                "config": {
                    "creado_en": datetime.now().isoformat(),
                    "version": "1.0"
                }
            }
            payload = {
                "description": "Panel admin FactuFacil - datos privados (NO compartir)",
                "public": False,  # ← privado/secret
                "files": {
                    config.GIST_PANEL_FILENAME: {
                        "content": json.dumps(estructura_inicial, ensure_ascii=False, indent=2)
                    }
                }
            }
            resp = requests.post(url, headers=self.headers, json=payload, timeout=20)

            if resp.status_code == 201:
                gist_id = resp.json()['id']
                print(f"✅ Gist privado creado con ID: {gist_id}")
                print(f"   ⚠️ Copialo a tu .env como GIST_PANEL_ID={gist_id}")
                return gist_id
            else:
                print(f"❌ Error creando Gist: HTTP {resp.status_code}")
                print(f"   {resp.text[:200]}")
                return None
        except Exception as e:
            print(f"❌ Excepción al crear Gist privado: {e}")
            return None

    # ─────────────────────────────────────────────────────────
    # UTILIDADES
    # ─────────────────────────────────────────────────────────

    def test_conexion(self):
        """Verifica que el token funcione y se pueda leer el Gist público."""
        try:
            url = f"{config.GITHUB_API_BASE}/user"
            resp = requests.get(url, headers=self.headers, timeout=10)
            if resp.status_code == 200:
                user = resp.json()
                return True, f"Conectado como: {user.get('login')}"
            else:
                return False, f"Token inválido o sin permisos (HTTP {resp.status_code})"
        except Exception as e:
            return False, f"Error de conexión: {e}"

    # ─────────────────────────────────────────────────────────
    # ESTADO AUTOMATICO (mora + bloqueo)
    # ─────────────────────────────────────────────────────────

    DIAS_TOLERANCIA_MORA = 10
    DIAS_BLOQUEO_AUTOMATICO = 55

    @staticmethod
    def _calcular_estado_dinamico(cliente):
        """Devuelve (activo, mora) que deberia tener el cliente segun fecha_vencimiento.

        Reglas (sobre dias_vencido = hoy - fecha_vencimiento):
          - Sin fecha_vencimiento valida -> (True, False)  (no se puede determinar)
          - dias_vencido < 10  -> (True, False)  (al dia)
          - 10 <= dias < 55    -> (True, True)   (en mora)
          - dias_vencido >= 55 -> (False, False) (bloqueo automatico)

        Esta funcion NO desbloquea clientes; el desbloqueo solo ocurre via
        registrar_pago() o accion manual desde el panel.
        """
        from datetime import datetime
        fecha_vto_str = cliente.get('fecha_vencimiento', '')
        if not fecha_vto_str:
            return (True, False)
        try:
            fecha_vto = datetime.strptime(fecha_vto_str, '%Y-%m-%d').date()
        except ValueError:
            return (True, False)

        dias_vencido = (datetime.now().date() - fecha_vto).days

        if dias_vencido >= GistManager.DIAS_BLOQUEO_AUTOMATICO:
            return (False, False)
        elif dias_vencido >= GistManager.DIAS_TOLERANCIA_MORA:
            return (True, True)
        else:
            return (True, False)

    def recalcular_estado_todos(self, usuario="sistema"):
        """Recorre todos los clientes activos y actualiza flags 'activo' y 'mora'
        segun las reglas de _calcular_estado_dinamico.
        Solo escribe al Gist si hubo cambios reales.

        NO toca clientes ya bloqueados (activo=False); para reactivarlos hay que
        registrar pago o usar accion manual.

        Returns:
            (cant_cambios, mensaje)
        """
        licencias = self.leer_licencias()
        if licencias is None:
            return 0, "No se pudo leer el Gist"

        clientes = licencias.get('clientes', {})
        cambios = []  # lista de (cuit, razon_social, act_ant, mora_ant, act_nue, mora_nue)

        for cuit, cliente in clientes.items():
            if not cliente.get('activo'):
                continue  # bloqueados: no se tocan

            activo_actual = bool(cliente.get('activo', True))
            mora_actual = bool(cliente.get('mora', False))
            activo_nuevo, mora_nuevo = self._calcular_estado_dinamico(cliente)

            if activo_actual != activo_nuevo or mora_actual != mora_nuevo:
                cliente['activo'] = activo_nuevo
                cliente['mora'] = mora_nuevo
                cambios.append((cuit, cliente.get('razon_social', ''),
                                activo_actual, mora_actual,
                                activo_nuevo, mora_nuevo))

        if not cambios:
            return 0, "Sin cambios"

        from datetime import datetime
        licencias['ultima_actualizacion'] = datetime.now().strftime('%Y-%m-%d')

        ok = self.actualizar_licencias(
            licencias,
            descripcion=f"Recalculo automatico de estado ({len(cambios)} cambios)"
        )
        if not ok:
            return 0, "Error al actualizar Gist"

        panel_data = self.leer_panel_data() or {"clientes": {}, "log_cambios": [], "config": {}}
        for cuit, razon_social, act_ant, mora_ant, act_nue, mora_nue in cambios:
            if not act_nue:
                detalle = f"Bloqueo automatico (>= {self.DIAS_BLOQUEO_AUTOMATICO} dias vencido)"
                accion = "Bloqueo automatico"
            elif mora_nue and not mora_ant:
                detalle = f"Marcado en mora (>= {self.DIAS_TOLERANCIA_MORA} dias vencido)"
                accion = "Mora automatica"
            else:
                detalle = "Salio de mora"
                accion = "Mora automatica"
            self._agregar_log(
                panel_data, cuit, razon_social,
                accion=accion, detalle=detalle,
                valor_anterior=f"activo={act_ant}, mora={mora_ant}",
                valor_nuevo=f"activo={act_nue}, mora={mora_nue}",
                usuario=usuario
            )
        self.actualizar_panel_data(panel_data, descripcion="Log: recalculo estado automatico")

        return len(cambios), f"{len(cambios)} cliente(s) actualizado(s)"

    # ─────────────────────────────────────────────────────────
    # OPERACIONES DE ALTO NIVEL (CRUD de clientes + log)
    # ─────────────────────────────────────────────────────────

    def _agregar_log(self, panel_data, cuit, razon_social, accion, detalle="", valor_anterior=None, valor_nuevo=None, usuario="admin"):
        """Agrega una entrada al log_cambios del panel_data.json.
        Modifica panel_data in-place. NO escribe al Gist (eso lo hace el caller)."""
        from datetime import datetime
        if 'log_cambios' not in panel_data:
            panel_data['log_cambios'] = []
        entrada = {
            'fecha': datetime.now().isoformat(),
            'cuit': cuit,
            'razon_social': razon_social,
            'accion': accion,
            'detalle': detalle,
            'usuario': usuario
        }
        if valor_anterior is not None:
            entrada['valor_anterior'] = str(valor_anterior)
        if valor_nuevo is not None:
            entrada['valor_nuevo'] = str(valor_nuevo)
        panel_data['log_cambios'].insert(0, entrada)
        panel_data['log_cambios'] = panel_data['log_cambios'][:500]

    def cambiar_estado_cliente(self, cuit, nuevo_estado, observaciones=None, usuario="admin"):
        """Cambia el estado de un cliente (activa/mora/bloqueada)."""
        licencias = self.leer_licencias()
        if licencias is None:
            return False, "No se pudo leer el Gist de licencias"

        clientes = licencias.get('clientes', {})
        if cuit not in clientes:
            return False, f"Cliente con CUIT {cuit} no encontrado"

        cliente = clientes[cuit]
        razon_social = cliente.get('razon_social', '')

        if not cliente.get('activo'):
            estado_anterior = 'bloqueada'
        elif cliente.get('mora'):
            estado_anterior = 'mora'
        else:
            estado_anterior = 'activa'

        if nuevo_estado == 'activa':
            cliente['activo'] = True
            cliente['mora'] = False
        elif nuevo_estado == 'mora':
            cliente['activo'] = True
            cliente['mora'] = True
        elif nuevo_estado == 'bloqueada':
            cliente['activo'] = False
            cliente['mora'] = False
        else:
            return False, f"Estado inválido: {nuevo_estado}"

        if observaciones is not None:
            cliente['observaciones'] = observaciones

        from datetime import datetime
        licencias['ultima_actualizacion'] = datetime.now().strftime('%Y-%m-%d')

        ok = self.actualizar_licencias(
            licencias,
            descripcion=f"Cambio estado {cuit}: {estado_anterior} -> {nuevo_estado}"
        )
        if not ok:
            return False, "Error al actualizar Gist licencias"

        panel_data = self.leer_panel_data() or {"clientes": {}, "log_cambios": [], "config": {}}
        self._agregar_log(
            panel_data, cuit, razon_social,
            accion="Cambio estado",
            valor_anterior=estado_anterior,
            valor_nuevo=nuevo_estado,
            usuario=usuario
        )
        self.actualizar_panel_data(panel_data, descripcion=f"Log: cambio estado {cuit}")

        return True, f"Estado actualizado: {estado_anterior} -> {nuevo_estado}"

    def actualizar_datos_cliente(self, cuit, datos_nuevos, usuario="admin"):
        """Actualiza datos del cliente (razon_social, fecha_vencimiento, observaciones)."""
        licencias = self.leer_licencias()
        if licencias is None:
            return False, "No se pudo leer el Gist de licencias"

        clientes = licencias.get('clientes', {})
        if cuit not in clientes:
            return False, f"Cliente con CUIT {cuit} no encontrado"

        cliente = clientes[cuit]
        razon_social = cliente.get('razon_social', '')

        cambios = []
        for campo in ['razon_social', 'fecha_vencimiento', 'observaciones', 'telefono', 'email']:
            if campo in datos_nuevos:
                valor_anterior = cliente.get(campo, '')
                valor_nuevo = datos_nuevos[campo]
                if valor_anterior != valor_nuevo:
                    cliente[campo] = valor_nuevo
                    cambios.append(f"{campo}: '{valor_anterior}' -> '{valor_nuevo}'")

        if not cambios:
            return True, "Sin cambios"

        from datetime import datetime
        licencias['ultima_actualizacion'] = datetime.now().strftime('%Y-%m-%d')

        ok = self.actualizar_licencias(licencias, descripcion=f"Actualizar {cuit}")
        if not ok:
            return False, "Error al actualizar Gist licencias"

        panel_data = self.leer_panel_data() or {"clientes": {}, "log_cambios": [], "config": {}}
        self._agregar_log(
            panel_data, cuit, razon_social or datos_nuevos.get('razon_social', ''),
            accion="Edicion datos",
            detalle="; ".join(cambios),
            usuario=usuario
        )
        self.actualizar_panel_data(panel_data, descripcion=f"Log: edicion {cuit}")

        return True, f"Datos actualizados ({len(cambios)} campos)"

    def crear_cliente(self, cuit, razon_social, fecha_vencimiento="", observaciones="", telefono="", email="", usuario="admin"):
        """Crea un cliente nuevo."""
        if not cuit or len(cuit) < 11:
            return False, "CUIT invalido (debe tener 11 digitos)"
        if not razon_social.strip():
            return False, "La razon social es obligatoria"

        licencias = self.leer_licencias()
        if licencias is None:
            return False, "No se pudo leer el Gist de licencias"

        clientes = licencias.setdefault('clientes', {})
        if cuit in clientes:
            return False, f"Ya existe un cliente con CUIT {cuit}"

        clientes[cuit] = {
            'razon_social': razon_social.strip(),
            'activo': True,
            'mora': False,
            'fecha_vencimiento': fecha_vencimiento or "",
            'telefono': telefono or "",
            'email': email or "",
            'observaciones': observaciones or "Cliente al dia"
        }

        from datetime import datetime
        licencias['ultima_actualizacion'] = datetime.now().strftime('%Y-%m-%d')

        ok = self.actualizar_licencias(licencias, descripcion=f"Alta cliente {cuit}")
        if not ok:
            return False, "Error al crear cliente en Gist"

        panel_data = self.leer_panel_data() or {"clientes": {}, "log_cambios": [], "config": {}}
        self._agregar_log(
            panel_data, cuit, razon_social,
            accion="Alta cliente",
            detalle=f"Vencimiento: {fecha_vencimiento or 'sin fecha'}",
            usuario=usuario
        )
        self.actualizar_panel_data(panel_data, descripcion=f"Log: alta {cuit}")

        return True, f"Cliente {razon_social} creado correctamente"

    def renovar_licencia(self, cuit, meses=1, usuario="admin"):
        """Extiende la fecha_vencimiento N meses."""
        from datetime import datetime, timedelta

        licencias = self.leer_licencias()
        if licencias is None:
            return False, "No se pudo leer el Gist", None

        clientes = licencias.get('clientes', {})
        if cuit not in clientes:
            return False, f"Cliente {cuit} no encontrado", None

        cliente = clientes[cuit]
        razon_social = cliente.get('razon_social', '')
        fecha_vto_str = cliente.get('fecha_vencimiento', '')

        try:
            if fecha_vto_str:
                fecha_actual_vto = datetime.strptime(fecha_vto_str, '%Y-%m-%d').date()
                hoy = datetime.now().date()
                base = fecha_actual_vto if fecha_actual_vto > hoy else hoy
            else:
                base = datetime.now().date()
        except ValueError:
            base = datetime.now().date()

        nueva_fecha = base + timedelta(days=30 * meses)
        nueva_fecha_str = nueva_fecha.strftime('%Y-%m-%d')

        cliente['fecha_vencimiento'] = nueva_fecha_str
        cliente['activo'] = True
        cliente['mora'] = False
        cliente['observaciones'] = "Cliente al dia"

        licencias['ultima_actualizacion'] = datetime.now().strftime('%Y-%m-%d')

        ok = self.actualizar_licencias(licencias, descripcion=f"Renovar {cuit} +{meses} mes(es)")
        if not ok:
            return False, "Error al actualizar Gist", None

        panel_data = self.leer_panel_data() or {"clientes": {}, "log_cambios": [], "config": {}}
        self._agregar_log(
            panel_data, cuit, razon_social,
            accion="Renovacion",
            detalle=f"+{meses} mes(es) -> {nueva_fecha_str}",
            valor_anterior=fecha_vto_str,
            valor_nuevo=nueva_fecha_str,
            usuario=usuario
        )
        self.actualizar_panel_data(panel_data, descripcion=f"Log: renovacion {cuit}")

        return True, f"Renovado hasta {nueva_fecha_str}", nueva_fecha_str

    def registrar_pago(self, cuit, usuario="admin"):
        """Registra un pago. Regla:
          - Cada pago vale UN mes calendario (no se perdonan meses atrasados).
          - La nueva fecha_vencimiento es el dia 10 del mes siguiente al de la
            fecha de vencimiento actual.
          - Si no hay fecha_vencimiento, base = hoy.
          - Reactiva al cliente si estaba bloqueado y limpia la mora.
          - Si el cliente esta atrasado N meses, hay que registrar N pagos.

        Returns:
            (ok, mensaje, nueva_fecha_str)
        """
        from datetime import datetime

        licencias = self.leer_licencias()
        if licencias is None:
            return False, "No se pudo leer el Gist", None

        clientes = licencias.get('clientes', {})
        if cuit not in clientes:
            return False, f"Cliente {cuit} no encontrado", None

        cliente = clientes[cuit]
        razon_social = cliente.get('razon_social', '')
        fecha_vto_str_anterior = cliente.get('fecha_vencimiento', '')

        hoy = datetime.now().date()
        fecha_vto_actual = None
        if fecha_vto_str_anterior:
            try:
                fecha_vto_actual = datetime.strptime(fecha_vto_str_anterior, '%Y-%m-%d').date()
            except ValueError:
                fecha_vto_actual = None

        # Base = fecha de vencimiento actual (o hoy si no existe).
        # NO se hace max(fecha_vto, hoy): si el cliente esta atrasado, debe
        # pagar tantas veces como meses adeudados.
        base = fecha_vto_actual if fecha_vto_actual else hoy

        # Dia 10 del mes siguiente al de "base"
        if base.month == 12:
            nueva_fecha = base.replace(year=base.year + 1, month=1, day=10)
        else:
            nueva_fecha = base.replace(month=base.month + 1, day=10)
        nueva_fecha_str = nueva_fecha.strftime('%Y-%m-%d')

        cliente['fecha_vencimiento'] = nueva_fecha_str
        cliente['activo'] = True
        cliente['mora'] = False
        cliente['observaciones'] = "Cliente al dia"

        licencias['ultima_actualizacion'] = hoy.strftime('%Y-%m-%d')

        ok = self.actualizar_licencias(licencias, descripcion=f"Pago {cuit} -> {nueva_fecha_str}")
        if not ok:
            return False, "Error al actualizar Gist", None

        panel_data = self.leer_panel_data() or {"clientes": {}, "log_cambios": [], "config": {}}
        self._agregar_log(
            panel_data, cuit, razon_social,
            accion="Pago registrado",
            detalle=f"Vencimiento -> {nueva_fecha_str}",
            valor_anterior=fecha_vto_str_anterior or "(sin fecha)",
            valor_nuevo=nueva_fecha_str,
            usuario=usuario
        )
        self.actualizar_panel_data(panel_data, descripcion=f"Log: pago {cuit}")

        return True, f"Pago registrado. Nuevo vencimiento: {nueva_fecha_str}", nueva_fecha_str

    def borrar_historial_cliente(self, cuit, usuario="admin"):
        """Borra TODAS las entradas del log_cambios correspondientes a un cliente.

        Returns:
            (ok, mensaje, cant_borradas)
        """
        panel_data = self.leer_panel_data()
        if panel_data is None:
            return False, "No se pudo leer panel_data", 0

        log = panel_data.get('log_cambios', [])
        log_filtrado = [e for e in log if e.get('cuit') != cuit]
        cant_borradas = len(log) - len(log_filtrado)

        if cant_borradas == 0:
            return True, "No habia entradas para borrar", 0

        panel_data['log_cambios'] = log_filtrado
        ok = self.actualizar_panel_data(panel_data, descripcion=f"Borrar historial cliente {cuit}")
        if not ok:
            return False, "Error al actualizar panel_data", 0

        return True, f"Se borraron {cant_borradas} entrada(s) del historial", cant_borradas

    def borrar_entrada_log(self, cuit, fecha, usuario="admin"):
        """Borra una entrada puntual del log identificada por cuit + fecha
        (la fecha del isoformat es unica por entrada al tener microsegundos).

        Returns:
            (ok, mensaje)
        """
        panel_data = self.leer_panel_data()
        if panel_data is None:
            return False, "No se pudo leer panel_data"

        log = panel_data.get('log_cambios', [])
        log_filtrado = [e for e in log if not (e.get('cuit') == cuit and e.get('fecha') == fecha)]
        cant_borradas = len(log) - len(log_filtrado)

        if cant_borradas == 0:
            return False, "No se encontro la entrada a borrar"

        panel_data['log_cambios'] = log_filtrado
        ok = self.actualizar_panel_data(panel_data, descripcion=f"Borrar entrada log {cuit} {fecha[:16]}")
        if not ok:
            return False, "Error al actualizar panel_data"

        return True, "Entrada del historial borrada"

    def obtener_log_cambios(self, cuit=None, limite=20):
        """Devuelve las ultimas N entradas del log."""
        panel_data = self.leer_panel_data()
        if not panel_data:
            return []
        log = panel_data.get('log_cambios', [])
        if cuit:
            log = [e for e in log if e.get('cuit') == cuit]
        return log[:limite]
