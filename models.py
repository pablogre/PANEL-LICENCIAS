"""Modelos SQLAlchemy del Panel Admin FactuFacil.

Tablas:
  - cliente:    datos de licencia (espejo del Gist publico + notas_privadas)
  - log_cambio: historial de cambios (espejo del array log_cambios del Gist privado)
"""

from datetime import datetime
from flask_sqlalchemy import SQLAlchemy

# Instancia global, se inicializa con la app desde app.py
db = SQLAlchemy()


class Cliente(db.Model):
    """Cliente / licencia FactuFacil."""
    __tablename__ = 'cliente'

    cuit = db.Column(db.String(11), primary_key=True)
    razon_social = db.Column(db.String(200), nullable=False)
    activo = db.Column(db.Boolean, nullable=False, default=True)
    mora = db.Column(db.Boolean, nullable=False, default=False)
    # NUEVO: si esta en True, el estado fue seteado manualmente desde el panel
    # y NO se debe recalcular automaticamente segun fecha_vencimiento.
    # Se resetea a False cuando se hace pagar/renovar (fecha nueva → vuelve a auto).
    override_manual = db.Column(db.Boolean, nullable=False, default=False)
    email = db.Column(db.String(100), nullable=True)
    telefono = db.Column(db.String(30), nullable=True)
    fecha_vencimiento = db.Column(db.Date, nullable=True)
    observaciones = db.Column(db.Text, nullable=True)
    # NUEVO: notas privadas que NO se exponen en el endpoint publico.
    # Aca van credenciales sensibles, datos internos, etc.
    notas_privadas = db.Column(db.Text, nullable=True)

    creado_en = db.Column(db.DateTime, nullable=False, default=datetime.now)
    actualizado_en = db.Column(db.DateTime, nullable=False,
                               default=datetime.now, onupdate=datetime.now)

    def __repr__(self):
        return f'<Cliente {self.cuit} - {self.razon_social}>'

    def to_dict_publico(self):
        """Serializa el cliente SIN notas privadas. Esta es la respuesta del
        endpoint publico /api/licencia/<cuit> que consultan los clientes
        FactuFacil instalados."""
        return {
            'cuit': self.cuit,
            'razon_social': self.razon_social,
            'activo': self.activo,
            'mora': self.mora,
            'fecha_vencimiento': self.fecha_vencimiento.strftime('%Y-%m-%d') if self.fecha_vencimiento else '',
            'observaciones': self.observaciones or '',
        }

    def to_dict_completo(self):
        """Serializa el cliente CON notas privadas. Solo para uso interno
        del panel admin (nunca exponer en endpoints publicos)."""
        d = self.to_dict_publico()
        d['email'] = self.email or ''
        d['telefono'] = self.telefono or ''
        d['notas_privadas'] = self.notas_privadas or ''
        d['override_manual'] = self.override_manual
        d['creado_en'] = self.creado_en.isoformat() if self.creado_en else ''
        d['actualizado_en'] = self.actualizado_en.isoformat() if self.actualizado_en else ''
        return d


class LogCambio(db.Model):
    """Historial de cambios sobre clientes."""
    __tablename__ = 'log_cambio'

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    # cuit es nullable y NO es FK estricta: si se borra un cliente, queremos
    # conservar los logs historicos.
    cuit = db.Column(db.String(11), nullable=True, index=True)
    razon_social = db.Column(db.String(200), nullable=False)
    fecha = db.Column(db.DateTime, nullable=False, default=datetime.now, index=True)
    accion = db.Column(db.String(50), nullable=False)
    detalle = db.Column(db.Text, nullable=True)
    valor_anterior = db.Column(db.Text, nullable=True)
    valor_nuevo = db.Column(db.Text, nullable=True)
    usuario = db.Column(db.String(50), nullable=False, default='admin')

    def __repr__(self):
        return f'<LogCambio #{self.id} {self.cuit} {self.accion}>'

    def to_dict(self):
        return {
            'id': self.id,
            'cuit': self.cuit or '',
            'razon_social': self.razon_social,
            'fecha': self.fecha.isoformat() if self.fecha else '',
            'accion': self.accion,
            'detalle': self.detalle or '',
            'valor_anterior': self.valor_anterior,
            'valor_nuevo': self.valor_nuevo,
            'usuario': self.usuario,
        }