"""HU-020 — tabla endpoint × rol (RN-1: los permisos se validan en el backend).

1. Cada operación del API (salvo `/auth`) declara su acción con `requiere_permiso`, y es la
   esperada según esta tabla escrita a mano.
2. Contra el API real, cada rol recibe `403 sin_permiso` exactamente en los endpoints cuya acción
   no tiene en la matriz.
"""

import re

import pytest

from apps.usuarios.models import Usuario
from apps.usuarios.permisos import alcance
from config.api import api

CATALOGOS = ("coberturas", "motivos", "estados-siniestro")

ESPERADA: dict[tuple[str, str], str] = {
    ("GET", "/aseguradoras"): "aseguradoras.ver",
    ("POST", "/aseguradoras"): "aseguradoras.gestionar",
    ("GET", "/aseguradoras/{aseguradora_id}"): "aseguradoras.ver",
    ("PUT", "/aseguradoras/{aseguradora_id}"): "aseguradoras.gestionar",
    ("PATCH", "/aseguradoras/{aseguradora_id}/estado"): "aseguradoras.gestionar",
    ("GET", "/ramos"): "ramos.ver",
    ("POST", "/ramos"): "ramos.gestionar",
    ("GET", "/ramos/{ramo_id}"): "ramos.ver",
    ("PUT", "/ramos/{ramo_id}"): "ramos.gestionar",
    ("PATCH", "/ramos/{ramo_id}/estado"): "ramos.gestionar",
    ("DELETE", "/ramos/{ramo_id}"): "ramos.gestionar",
    ("GET", "/sedes"): "sedes.ver",
    ("POST", "/sedes"): "sedes.gestionar",
    ("PUT", "/sedes/{sede_id}"): "sedes.gestionar",
    ("PATCH", "/sedes/{sede_id}/principal"): "sedes.gestionar",
    ("DELETE", "/sedes/{sede_id}"): "sedes.gestionar",
    ("GET", "/usuarios"): "usuarios.ver",
    ("POST", "/usuarios"): "usuarios.gestionar",
    ("GET", "/usuarios/{usuario_id}"): "usuarios.ver",
    ("PUT", "/usuarios/{usuario_id}"): "usuarios.gestionar",
    ("PATCH", "/usuarios/{usuario_id}/estado"): "usuarios.gestionar",
    ("GET", "/vendedores"): "vendedores.ver",
    ("POST", "/vendedores"): "vendedores.gestionar",
    ("GET", "/vendedores/{vendedor_id}"): "vendedores.ver",
    ("PUT", "/vendedores/{vendedor_id}"): "vendedores.gestionar",
    ("PATCH", "/vendedores/{vendedor_id}/estado"): "vendedores.gestionar",
    ("GET", "/clientes"): "clientes.ver",
    ("POST", "/clientes"): "clientes.crear",
    ("GET", "/clientes/validar-documento"): "clientes.crear",
    ("GET", "/clientes/posibles-duplicados"): "clientes.crear",
    ("GET", "/clientes/borradores"): "clientes.crear",
    ("GET", "/clientes/borradores/{borrador_id}"): "clientes.crear",
    ("PUT", "/clientes/borradores/{borrador_id}"): "clientes.crear",
    ("DELETE", "/clientes/borradores/{borrador_id}"): "clientes.crear",
    ("GET", "/clientes/{cliente_id}"): "clientes.ver",
    ("GET", "/clientes/{cliente_id}/polizas"): "clientes.ver",
    ("GET", "/clientes/{cliente_id}/actividad"): "clientes.ver",
    ("PATCH", "/clientes/{cliente_id}/notificaciones"): "clientes.editar",
    ("PUT", "/clientes/{cliente_id}"): "clientes.editar",
    ("PATCH", "/clientes/{cliente_id}/estado"): "clientes.editar",
    # HU-031: archivos del cliente (HU-049: el asesor comercial sólo consulta).
    ("GET", "/clientes/{cliente_id}/archivos"): "clientes.ver",
    ("POST", "/clientes/{cliente_id}/archivos"): "clientes.editar",
    ("GET", "/clientes/{cliente_id}/archivos/{archivo_id}/descarga"): "clientes.ver",
    ("DELETE", "/clientes/{cliente_id}/archivos/{archivo_id}"): "clientes.editar",
    # HU-024: el permiso propio de cada acción lo verifica `apps.core.lotes`.
    ("POST", "/clientes/acciones-masivas"): "clientes.ver",
    ("GET", "/polizas"): "polizas.ver",
    ("GET", "/polizas/resumen"): "polizas.ver",
    ("POST", "/polizas/liquidar"): "polizas.crear",
    ("POST", "/polizas"): "polizas.crear",
    ("POST", "/polizas/con-documentos"): "polizas.crear",
    ("GET", "/polizas/documentos-requeridos"): "polizas.ver",
    ("GET", "/polizas/validar-numero"): "polizas.crear",
    ("GET", "/polizas/vendedores"): "polizas.crear",
    ("GET", "/polizas/{poliza_id}/comision"): "comisiones.ver",
    ("GET", "/polizas/{poliza_id}/renovacion"): "polizas.editar",
    ("POST", "/polizas/{poliza_id}/renovar"): "polizas.editar",
    ("POST", "/polizas/{poliza_id}/renovar/con-documentos"): "polizas.editar",
    # HU-056: editar una póliza emitida.
    ("GET", "/polizas/{poliza_id}/edicion"): "polizas.editar",
    ("PATCH", "/polizas/{poliza_id}"): "polizas.editar",
    ("GET", "/comisiones"): "comisiones.ver",
    ("GET", "/polizas/borrador"): "polizas.crear",
    ("POST", "/polizas/borrador"): "polizas.crear",
    ("DELETE", "/polizas/borrador"): "polizas.crear",
    ("POST", "/polizas/acciones-masivas"): "polizas.ver",
    ("GET", "/polizas/{poliza_id}"): "polizas.ver",
    ("GET", "/polizas/{poliza_id}/actividad"): "polizas.ver",
    # HU-044 D4: las observaciones las edita quien edita la póliza (el Asesor, sólo las suyas).
    ("PATCH", "/polizas/{poliza_id}/observaciones"): "polizas.editar",
    # HU-045 D3: cancelar, sólo el Administrador.
    ("POST", "/polizas/{poliza_id}/cancelar"): "polizas.cancelar",
    ("GET", "/polizas/{poliza_id}/cancelacion/propuesta"): "polizas.cancelar",
    ("POST", "/polizas/{poliza_id}/reactivar"): "polizas.cancelar",
    # Tablero (HU-038): el alcance de la cartera y de cada bloque lo decide `tablero.services`.
    ("GET", "/dashboard/resumen"): "dashboard.ver",
    # HU-047: opciones de los filtros del tablero, de la cartera visible.
    ("GET", "/dashboard/opciones"): "dashboard.ver",
    # Exportaciones (HU-025): las columnas de comisión las decide `comisiones.ver`.
    ("POST", "/exportar/polizas"): "polizas.ver",
    ("POST", "/exportar/clientes"): "clientes.ver",
    # Notificaciones (HU-026).
    ("GET", "/notificaciones"): "clientes.ver",
    ("POST", "/notificaciones/procesar"): "notificaciones.procesar",
    # E9: expediente de la póliza.
    ("GET", "/polizas/{poliza_id}/anexos"): "polizas.ver",
    ("POST", "/polizas/{poliza_id}/anexos"): "polizas.editar",
    ("GET", "/polizas/{poliza_id}/archivos"): "polizas.ver",
    ("POST", "/polizas/{poliza_id}/archivos"): "polizas.editar",
    ("GET", "/archivos/{archivo_id}/descarga"): "polizas.ver",
    ("DELETE", "/archivos/{archivo_id}"): "polizas.editar",
    ("PATCH", "/archivos/{archivo_id}"): "polizas.editar",  # HU-052
    ("GET", "/polizas/{poliza_id}/cobros"): "cobros.ver",
    ("POST", "/polizas/{poliza_id}/cobros"): "cobros.registrar",
    ("POST", "/polizas/{poliza_id}/pagos"): "cobros.registrar",
    # HU-033: cartera y módulo Cobros.
    ("PUT", "/polizas/{poliza_id}/periodicidad"): "polizas.editar",
    # HU-059: cobros.registrar o editar la póliza (se verifica en el servicio).
    ("POST", "/polizas/{poliza_id}/plan-de-pago/vista-previa"): "cobros.ver",
    ("PUT", "/polizas/{poliza_id}/plan-de-pago"): "cobros.ver",
    ("GET", "/cobros/por-cobrar"): "cobros.ver",
    # HU-060: plantillas, recordatorios y recibo de la aseguradora.
    ("GET", "/cobros/plantillas"): "cobros.ver",
    ("PUT", "/cobros/plantillas/{clave}"): "cobros.registrar",
    ("DELETE", "/cobros/plantillas/{clave}"): "cobros.registrar",
    ("GET", "/cobros/cuotas/{cuota_id}/recordatorio"): "cobros.ver",
    ("GET", "/cobros/clientes/{cliente_id}/recordatorio"): "cobros.ver",
    ("POST", "/cobros/recordatorios"): "cobros.registrar",
    ("PATCH", "/cobros/cuotas/{cuota_id}/recibo"): "cobros.registrar",
    # HU-034: recibos de caja y cuadre.
    ("GET", "/cobros/recibos"): "cobros.ver",
    ("GET", "/cobros/recibos/{recibo_id}"): "cobros.ver",
    ("POST", "/cobros/recibos/{recibo_id}/anular"): "caja.anular",
    ("GET", "/cobros/caja"): "caja.cuadrar",
    ("POST", "/cobros/caja/cerrar"): "caja.cuadrar",
    ("GET", "/cobros/cuadres"): "caja.cuadrar",
    ("GET", "/cobros/cuadres/{cuadre_id}"): "caja.cuadrar",
    # HU-035: por pagar a aseguradoras y giros.
    ("GET", "/cobros/por-pagar"): "giros.registrar",
    ("GET", "/cobros/por-pagar/{aseguradora_id}"): "giros.registrar",
    ("POST", "/cobros/giros"): "giros.registrar",
    ("GET", "/cobros/giros"): "giros.registrar",
    ("GET", "/cobros/giros/{giro_id}"): "giros.registrar",
    ("POST", "/cobros/giros/{giro_id}/anular"): "giros.anular",
    # HU-036: comisiones por cobrar y pagos de comisiones.
    ("GET", "/cobros/comisiones-por-cobrar"): "comisiones.cobrar",
    ("GET", "/cobros/comisiones-por-cobrar/{aseguradora_id}"): "comisiones.cobrar",
    ("POST", "/cobros/pagos-comision"): "comisiones.cobrar",
    ("GET", "/cobros/pagos-comision"): "comisiones.cobrar",
    ("GET", "/cobros/pagos-comision/{pago_id}"): "comisiones.cobrar",
    ("POST", "/cobros/pagos-comision/{pago_id}/anular"): "comisiones.anular",
    ("GET", "/polizas/{poliza_id}/siniestros"): "polizas.ver",
    ("POST", "/polizas/{poliza_id}/siniestros"): "polizas.editar",
    ("PATCH", "/siniestros/{siniestro_id}/estado"): "polizas.editar",
    ("PATCH", "/siniestros/{siniestro_id}"): "polizas.editar",  # HU-053
    ("GET", "/polizas/{poliza_id}/historial"): "polizas.ver",
    # HU-050: riesgos de la póliza colectiva (moverlos, quien edita esa póliza).
    ("GET", "/polizas/{poliza_id}/riesgos"): "polizas.ver",
    ("GET", "/polizas/{poliza_id}/riesgos/exportar"): "polizas.ver",
    ("POST", "/polizas/{poliza_id}/riesgos"): "polizas.editar",
    ("POST", "/riesgos/{riesgo_id}/retirar"): "polizas.editar",
    ("POST", "/riesgos/{riesgo_id}/tarjeta"): "polizas.editar",
}
# HU-005 D13: los ramos principales usan el contrato de los catálogos simples con los permisos
# de los ramos. HU-049 RN-7: los tipos de afiliación, los suyos propios.
for _c, _permiso in (
    *((c, "parametros") for c in CATALOGOS),
    ("ramos-principales", "ramos"),
    ("tipos-afiliacion", "afiliacion"),
):
    ESPERADA |= {
        ("GET", f"/parametros/{_c}"): f"{_permiso}.ver",
        ("POST", f"/parametros/{_c}"): f"{_permiso}.gestionar",
        ("PUT", f"/parametros/{_c}/{{elemento_id}}"): f"{_permiso}.gestionar",
        ("PATCH", f"/parametros/{_c}/{{elemento_id}}/estado"): f"{_permiso}.gestionar",
        ("DELETE", f"/parametros/{_c}/{{elemento_id}}"): f"{_permiso}.gestionar",
    }


def _operaciones():
    """(método, ruta) → vista de cada operación montada en el API principal."""
    resultado = {}
    for prefijo, router in api._routers:
        for ruta, vista_ruta in router.path_operations.items():
            completa = "/" + "/".join(p.strip("/") for p in (prefijo, ruta) if p.strip("/"))
            for operacion in vista_ruta.operations:
                for metodo in operacion.methods:
                    resultado[(metodo, completa)] = operacion.view_func
    return resultado


def test_hu020_rn1_cada_endpoint_fuera_de_auth_declara_su_permiso():
    operaciones = {
        clave: vista for clave, vista in _operaciones().items() if not clave[1].startswith("/auth")
    }

    declaradas = {
        clave: getattr(vista, "accion_requerida", None) for clave, vista in operaciones.items()
    }

    assert declaradas == ESPERADA


# --- contra el API real ---------------------------------------------------------------

CUERPOS_PATCH = {
    "/aseguradoras/{aseguradora_id}/estado": {"activa": True},
    "/usuarios/{usuario_id}/estado": {"activo": True},
    "/vendedores/{vendedor_id}/estado": {"activo": True},
    "/clientes/{cliente_id}/notificaciones": {"notif_cumpleanos": True},
    "/clientes/{cliente_id}/estado": {"estado": "Cliente"},
    "/siniestros/{siniestro_id}/estado": {"estado_id": 1},
    "/archivos/{archivo_id}": {"descripcion": "Pagaré"},  # HU-052
    "/siniestros/{siniestro_id}": {"observacion": "Nota"},  # HU-053
}

# Parámetros obligatorios de algunos GET: sin ellos responderían 422 antes del permiso.
CONSULTAS = {
    "/clientes/validar-documento": "?tipo_documento=C.C.&doc=1234567",
    "/comisiones": "?vendedor=1&desde=2026-01-01&hasta=2026-12-31",
}

ROLES = [
    Usuario.Rol.ADMINISTRADOR,
    Usuario.Rol.ASESOR,
    Usuario.Rol.COBROS,
    Usuario.Rol.TECNICO,
]

# Los POST y PUT se cubren con la tabla de arriba: un cuerpo inválido se rechaza (422) antes de
# llegar al permiso. Los demás se llaman con un id que no existe: 404 si hay permiso, 403 si no.
SIN_CUERPO = [
    (metodo, ruta, accion)
    for (metodo, ruta), accion in ESPERADA.items()
    if metodo in ("GET", "DELETE") or (metodo == "PATCH")
]


@pytest.fixture
def clientes_por_rol(crear_usuario, cliente_de):
    clientes = {}
    for n, rol in enumerate(ROLES):
        usuario = crear_usuario(correo=f"rol{n}@amerseguros.com", rol=rol)
        clientes[rol] = cliente_de(usuario)
    return clientes


def _llamar(cliente, metodo, ruta):
    url = "/api" + re.sub(r"\{[^}]+\}", "999999", ruta)
    if metodo == "GET":
        return cliente.get(url + CONSULTAS.get(ruta, ""))
    if metodo == "DELETE":
        return cliente.delete(url)
    cuerpo = CUERPOS_PATCH.get(ruta, {"activo": True})
    if ruta.endswith("/principal"):
        cuerpo = None
    return cliente.patch(url, cuerpo)


@pytest.mark.parametrize(("metodo", "ruta", "accion"), SIN_CUERPO)
def test_hu020_ca5_tabla_endpoint_por_rol(clientes_por_rol, metodo, ruta, accion):
    for rol, cliente in clientes_por_rol.items():
        respuesta = _llamar(cliente, metodo, ruta)

        if alcance(rol, accion) is None:
            assert respuesta.status_code == 403, (rol, respuesta.content)
            assert respuesta.json()["codigo"] == "sin_permiso"
        else:
            assert respuesta.status_code != 403, (rol, respuesta.content)
