# verificador_licencias_web.py - VERSION SIMPLE (mayo/2026)
# 
# Consulta el panel.factufacil.ar y devuelve el estado.
# Sin cache offline, sin fallback Gist. Una sola fuente de verdad: el panel.
#
# Si no hay internet o el panel no responde -> devuelve error y bloquea acceso.

import requests

# ============== CONFIGURACION ==============
URL_API_LICENCIA = "https://panel.factufacil.ar/api/licencia"
API_TOKEN = "tk_PEGAR_AQUI_EL_TOKEN_DE_API_TOKEN_LICENCIAS_DEL_ENV_DEL_PANEL"

CONTACTO_EMAIL = "pablogustavore@gmail.com"
CONTACTO_TELEFONO = "+54 9 336 4537093"
CONTACTO_WEB = "pablore.com.ar"

TIMEOUT = 10
# ============================================


def verificar_licencia(cuit):
    """Verifica la licencia consultando el panel.

    Returns:
        dict: {
            'valida': bool,         # True si puede usar el sistema (activa o mora)
            'activo': bool,
            'mora': bool,
            'razon_social': str,
            'mensaje': str,
            'tipo_bloqueo': str,    # 'sin_bloqueo' / 'mora' / 'bloqueado' / 'no_encontrada' / 'error'
            'fecha_vencimiento': str,
            'observaciones': str,
            'contacto': {'email', 'telefono', 'web'}
        }
    """
    resultado = {
        'valida': False,
        'activo': False,
        'mora': False,
        'razon_social': '',
        'mensaje': '',
        'tipo_bloqueo': 'error',
        'fecha_vencimiento': '',
        'observaciones': '',
        'contacto': {
            'email': CONTACTO_EMAIL,
            'telefono': CONTACTO_TELEFONO,
            'web': CONTACTO_WEB,
        }
    }

    print(f"Verificando licencia CUIT {cuit} en panel...")

    try:
        url = f"{URL_API_LICENCIA}/{cuit}"
        headers = {'X-API-Token': API_TOKEN}
        response = requests.get(url, headers=headers, timeout=TIMEOUT)

        if response.status_code == 401:
            resultado['mensaje'] = "Error de autenticacion con el servidor de licencias. Contacte con soporte."
            print("Error 401: token API invalido")
            return resultado

        if response.status_code == 404:
            resultado['tipo_bloqueo'] = 'no_encontrada'
            resultado['mensaje'] = f"No se encontro una licencia para el CUIT {cuit}."
            print(f"Error 404: CUIT {cuit} no esta registrado")
            return resultado

        if response.status_code != 200:
            resultado['mensaje'] = f"Error del servidor de licencias (HTTP {response.status_code})."
            print(f"Error HTTP {response.status_code}")
            return resultado

        cliente = response.json()
        resultado['razon_social'] = cliente.get('razon_social', '')
        resultado['activo'] = cliente.get('activo', False)
        resultado['mora'] = cliente.get('mora', False)
        resultado['fecha_vencimiento'] = cliente.get('fecha_vencimiento', '')
        resultado['observaciones'] = cliente.get('observaciones', '')

        if not resultado['activo']:
            resultado['tipo_bloqueo'] = 'bloqueado'
            resultado['mensaje'] = "El sistema se encuentra desactivado."
            print(f"Cliente {cuit}: BLOQUEADO")
        elif resultado['mora']:
            resultado['valida'] = True
            resultado['tipo_bloqueo'] = 'mora'
            resultado['mensaje'] = "Su periodo de mantenimiento se encuentra vencido."
            print(f"Cliente {cuit}: EN MORA (puede operar)")
        else:
            resultado['valida'] = True
            resultado['tipo_bloqueo'] = 'sin_bloqueo'
            resultado['mensaje'] = "Licencia valida"
            print(f"Cliente {cuit}: ACTIVA")

        return resultado

    except requests.exceptions.Timeout:
        resultado['mensaje'] = f"Timeout al conectar con el servidor de licencias (>{TIMEOUT}s). Verifique su conexion."
        print(f"Timeout >{TIMEOUT}s")
        return resultado
    except requests.exceptions.ConnectionError:
        resultado['mensaje'] = "No se pudo conectar con el servidor de licencias. Verifique su conexion a internet."
        print("Error de conexion")
        return resultado
    except Exception as e:
        resultado['mensaje'] = f"Error inesperado: {e}"
        print(f"Error inesperado: {e}")
        return resultado


# Test del modulo
if __name__ == '__main__':
    import sys
    cuit_test = sys.argv[1] if len(sys.argv) > 1 else "20203852100"
    r = verificar_licencia(cuit_test)
    print("\n" + "=" * 50)
    print(f"valida: {r['valida']}")
    print(f"activo: {r['activo']}")
    print(f"mora: {r['mora']}")
    print(f"tipo_bloqueo: {r['tipo_bloqueo']}")
    print(f"razon_social: {r['razon_social']}")
    print(f"fecha_vencimiento: {r['fecha_vencimiento']}")
    print(f"mensaje: {r['mensaje']}")
    print("=" * 50)