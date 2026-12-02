"""HU-024 — motor de acciones masivas (`apps.core.lotes`) y `POST /api/polizas/acciones-masivas`.

Las acciones reales llegan con HU-025 y HU-026; aquí se registra una acción de prueba que marca
la póliza como no renovable y falla en las pólizas canceladas.
"""

import pytest
from django.core.exceptions import ValidationError

from apps.core import lotes
from apps.core.excepciones import ReglaDeNegocio
from apps.core.models import Bitacora
from apps.core.services import registrar_evento
from apps.polizas import services
from apps.polizas.models import Poliza
from apps.usuarios.models import Usuario

pytestmark = pytest.mark.django_db

URL = "/api/polizas/acciones-masivas"


def _marcar(usuario, poliza, lote):
    if poliza.estado == Poliza.Estado.CANCELADA:
        raise ReglaDeNegocio("poliza_cancelada", "La póliza está cancelada")
    if poliza.numero.endswith("VAL"):
        raise ValidationError({"numero": "Número no válido para la prueba"})
    if poliza.numero.endswith("BUG"):
        raise RuntimeError("fallo inesperado")
    poliza.renovable = False
    poliza.save(update_fields=["renovable"])
    registrar_evento(usuario, Bitacora.Accion.EDITAR, poliza, datos={"lote": lote})
    if poliza.numero.endswith("TARDE"):
        # Falla después de escribir: lo escrito debe revertirse (punto de guardado por registro).
        raise ReglaDeNegocio("tarde", "Falló después de guardar")


@pytest.fixture
def accion_de_prueba():
    accion = lotes.registrar(
        lotes.AccionMasiva(
            modulo="polizas",
            clave="marcar",
            etiqueta="Marcar no renovable",
            permiso="polizas.editar",
            consulta=services.polizas_visibles,
            ejecutar=_marcar,
        )
    )
    yield accion
    lotes.quitar("polizas", "marcar")


# --- motor ------------------------------------------------------------------------------


def test_hu024_ca5_resultado_parcial_con_motivo_por_registro(
    accion_de_prueba, usuario_admin, crear_poliza
):
    buena = crear_poliza()
    cancelada = crear_poliza(estado=Poliza.Estado.CANCELADA)
    otra = crear_poliza()

    resultado = lotes.ejecutar_lote(
        usuario_admin, "polizas", "marcar", [buena.pk, cancelada.pk, otra.pk]
    )

    assert resultado["total"] == 3
    assert resultado["procesados"] == 2
    assert resultado["fallidos"] == 1
    assert resultado["resultados"] == [
        {"id": buena.pk, "ok": True, "motivo": None},
        {"id": cancelada.pk, "ok": False, "motivo": "La póliza está cancelada"},
        {"id": otra.pk, "ok": True, "motivo": None},
    ]
    buena.refresh_from_db()
    otra.refresh_from_db()
    assert not buena.renovable and not otra.renovable


def test_hu024_ca5_lo_escrito_por_un_registro_que_falla_se_revierte(
    accion_de_prueba, usuario_admin, crear_poliza
):
    tarde = crear_poliza(numero="POL-TARDE")

    resultado = lotes.ejecutar_lote(usuario_admin, "polizas", "marcar", [tarde.pk])

    assert resultado["resultados"][0] == {
        "id": tarde.pk,
        "ok": False,
        "motivo": "Falló después de guardar",
    }
    tarde.refresh_from_db()
    assert tarde.renovable is True
    assert not Bitacora.objects.filter(
        entidad="polizas.Poliza", entidad_id=str(tarde.pk), accion="editar"
    ).exists()


def test_validacion_y_error_inesperado_dan_motivo_y_no_tumban_el_lote(
    accion_de_prueba, usuario_admin, crear_poliza
):
    invalida = crear_poliza(numero="POL-VAL")
    con_error = crear_poliza(numero="POL-BUG")
    buena = crear_poliza()

    resultado = lotes.ejecutar_lote(
        usuario_admin, "polizas", "marcar", [invalida.pk, con_error.pk, buena.pk]
    )

    motivos = [r["motivo"] for r in resultado["resultados"]]
    assert motivos == ["Número no válido para la prueba", lotes.MOTIVO_INESPERADO, None]


def test_un_id_inexistente_falla_como_no_disponible(accion_de_prueba, usuario_admin, crear_poliza):
    poliza = crear_poliza()

    resultado = lotes.ejecutar_lote(usuario_admin, "polizas", "marcar", [999999, poliza.pk])

    assert resultado["resultados"][0] == {
        "id": 999999,
        "ok": False,
        "motivo": lotes.MOTIVO_NO_DISPONIBLE,
    }
    assert resultado["procesados"] == 1


def test_ids_repetidos_se_procesan_una_vez_en_el_orden_recibido(
    accion_de_prueba, usuario_admin, crear_poliza
):
    a, b = crear_poliza(), crear_poliza()

    resultado = lotes.ejecutar_lote(usuario_admin, "polizas", "marcar", [b.pk, a.pk, b.pk])

    assert [r["id"] for r in resultado["resultados"]] == [b.pk, a.pk]
    assert resultado["total"] == 2


@pytest.mark.parametrize("ids", [[], list(range(1, lotes.LIMITE_LOTE + 2))])
def test_lote_vacio_o_mayor_al_limite_es_invalido(accion_de_prueba, usuario_admin, ids):
    with pytest.raises(ValidationError) as error:
        lotes.ejecutar_lote(usuario_admin, "polizas", "marcar", ids)
    assert "ids" in error.value.message_dict


def test_el_limite_exacto_es_valido():
    assert len(lotes.normalizar_ids(range(1, lotes.LIMITE_LOTE + 1))) == lotes.LIMITE_LOTE


def test_accion_desconocida_es_invalida(usuario_admin):
    with pytest.raises(ValidationError) as error:
        lotes.ejecutar_lote(usuario_admin, "polizas", "no_existe", [1])
    assert "accion" in error.value.message_dict


def test_registrar_rechaza_un_permiso_que_no_esta_en_la_matriz():
    with pytest.raises(ValueError):
        lotes.registrar(
            lotes.AccionMasiva("polizas", "x", "X", "polizas.borrar", Poliza.objects.all, _marcar)
        )


def test_acciones_de_un_modulo(accion_de_prueba):
    assert accion_de_prueba in lotes.acciones_de("polizas")
    assert accion_de_prueba not in lotes.acciones_de("clientes")


def test_hu024_rn3_el_lote_queda_auditado(accion_de_prueba, usuario_admin, crear_poliza):
    buena = crear_poliza()
    cancelada = crear_poliza(estado=Poliza.Estado.CANCELADA)

    resultado = lotes.ejecutar_lote(usuario_admin, "polizas", "marcar", [buena.pk, cancelada.pk])

    evento = Bitacora.objects.get(accion=Bitacora.Accion.ACCION_MASIVA)
    assert evento.usuario == usuario_admin
    assert evento.entidad == "lote"
    assert evento.entidad_id == resultado["lote"]
    assert (
        evento.resumen == "Acción masiva «Marcar no renovable» sobre 2 pólizas: 1 procesados, 1 no"
    )
    assert evento.datos == {
        "modulo": "polizas",
        "accion": "marcar",
        "ids": [buena.pk, cancelada.pk],
        "procesados": [buena.pk],
        "fallidos": [{"id": cancelada.pk, "motivo": "La póliza está cancelada"}],
    }
    # Los eventos de cada registro llevan el lote.
    assert (
        Bitacora.objects.get(entidad_id=str(buena.pk), accion="editar").datos["lote"]
        == resultado["lote"]
    )


def test_hu024_rn2_sin_el_permiso_de_la_accion_no_procesa_nada(
    accion_de_prueba, crear_usuario, crear_poliza
):
    from apps.core.excepciones import AccesoNegado

    # HU-049: el asesor comercial no edita pólizas.
    asesor = crear_usuario(correo="asesor@amerseguros.com", rol=Usuario.Rol.ASESOR)
    poliza = crear_poliza()

    with pytest.raises(AccesoNegado):
        lotes.ejecutar_lote(asesor, "polizas", "marcar", [poliza.pk])

    poliza.refresh_from_db()
    assert poliza.renovable is True
    assert Bitacora.objects.filter(accion=Bitacora.Accion.ACCESO_DENEGADO).count() == 1
    assert not Bitacora.objects.filter(accion=Bitacora.Accion.ACCION_MASIVA).exists()


def test_hu024_rn2_el_alcance_propias_falla_solo_el_registro_ajeno(
    crear_usuario, crear_poliza, asesor_con_propias
):
    """Una acción que verifica `polizas.editar` por póliza: con alcance «Propias» (matriz previa a
    HU-049) el asesor sólo procesa las suyas."""
    asesor = crear_usuario(correo="asesor@amerseguros.com", rol=Usuario.Rol.ASESOR)
    otro = crear_usuario(correo="otro@amerseguros.com", rol=Usuario.Rol.ASESOR)
    propia, ajena = crear_poliza(asesor=asesor), crear_poliza(asesor=otro)

    def ejecutar(usuario, poliza, lote):
        services.exigir_edicion(usuario, poliza)

    lotes.registrar(
        lotes.AccionMasiva(
            "polizas", "editar", "Editar", "polizas.editar", services.polizas_visibles, ejecutar
        )
    )
    try:
        resultado = lotes.ejecutar_lote(asesor, "polizas", "editar", [propia.pk, ajena.pk])
    finally:
        lotes.quitar("polizas", "editar")

    assert [r["ok"] for r in resultado["resultados"]] == [True, False]
    assert resultado["resultados"][1]["motivo"] == "Tu rol no tiene permiso para esta operación"


# --- endpoint ---------------------------------------------------------------------------


def test_endpoint_devuelve_el_resultado_por_id(accion_de_prueba, cliente_admin, crear_poliza):
    buena = crear_poliza()
    cancelada = crear_poliza(estado=Poliza.Estado.CANCELADA)

    r = cliente_admin.post(URL, {"accion": "marcar", "ids": [buena.pk, cancelada.pk]})

    assert r.status_code == 200, r.content
    cuerpo = r.json()
    assert set(cuerpo) == {
        "lote",
        "accion",
        "etiqueta",
        "total",
        "procesados",
        "fallidos",
        "resultados",
    }
    assert cuerpo["etiqueta"] == "Marcar no renovable"
    assert (cuerpo["procesados"], cuerpo["fallidos"]) == (1, 1)


def test_endpoint_sin_permiso_de_la_accion_responde_403(
    accion_de_prueba, crear_usuario, cliente_de, crear_poliza
):
    asesor = crear_usuario(correo="asesor@amerseguros.com", rol=Usuario.Rol.ASESOR)

    r = cliente_de(asesor).post(URL, {"accion": "marcar", "ids": [crear_poliza().pk]})

    assert r.status_code == 403
    assert r.json()["codigo"] == "sin_permiso"


def test_endpoint_accion_desconocida_responde_422(cliente_admin):
    r = cliente_admin.post(URL, {"accion": "no_existe", "ids": [1]})
    assert r.status_code == 422
    assert r.json()["campo"] == "accion"


def test_endpoint_sin_ids_responde_422(accion_de_prueba, cliente_admin):
    r = cliente_admin.post(URL, {"accion": "marcar", "ids": []})
    assert r.status_code == 422
    assert r.json()["campo"] == "ids"


def test_endpoint_sin_sesion_responde_401(cliente_api):
    assert cliente_api.post(URL, {"accion": "marcar", "ids": [1]}).status_code == 401
