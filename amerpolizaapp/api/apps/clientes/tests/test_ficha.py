"""Ficha del cliente (HU-010): servicios y contrato HTTP."""

import pytest

from apps.clientes import services
from apps.clientes.models import Cliente
from apps.core.models import Bitacora
from apps.core.services import registrar_evento
from apps.usuarios.models import Usuario

URL = "/api/clientes"


@pytest.fixture
def cliente_cobros(cliente_de, crear_usuario):
    return cliente_de(
        crear_usuario(correo="cobros@amerseguros.com", nombre="Cobros", rol=Usuario.Rol.COBROS)
    )


# --- servicios ------------------------------------------------------------------------------


def test_hu010_ca1_ficha_con_conteo_de_polizas(crear_cliente):
    cliente = crear_cliente(nombres="Ana", correo="ana@correo.co")

    ficha = services.obtener_cliente(cliente.pk)

    assert ficha.nombre == "Ana Prueba"
    assert ficha.polizas == 0


def test_hu010_un_borrador_no_tiene_ficha(crear_cliente):
    borrador = crear_cliente(es_borrador=True)

    with pytest.raises(Cliente.DoesNotExist):
        services.obtener_cliente(borrador.pk)


def test_hu010_ca3_sin_polizas_la_lista_esta_vacia(crear_cliente):
    assert services.polizas_del_cliente(crear_cliente()) == []


def test_hu010_rn2_actividad_ultimos_10_del_mas_reciente_al_mas_antiguo(
    crear_cliente, usuario_tecnico
):
    cliente = crear_cliente()
    otro = crear_cliente()
    for n in range(12):
        registrar_evento(usuario_tecnico, Bitacora.Accion.EDITAR, cliente, resumen=f"evento {n}")
    registrar_evento(usuario_tecnico, Bitacora.Accion.EDITAR, otro, resumen="de otro cliente")

    eventos = services.actividad_del_cliente(cliente)

    assert [e.resumen for e in eventos] == [f"evento {n}" for n in range(11, 1, -1)]


def test_hu010_ca4_preferencias_se_guardan_y_quedan_en_la_bitacora(crear_cliente, usuario_tecnico):
    cliente = crear_cliente(notif_cumpleanos=False)

    ficha = services.cambiar_preferencias(
        usuario_tecnico, cliente.pk, {"notif_cumpleanos": True, "campo_ajeno": True}
    )

    assert ficha.notif_cumpleanos is True
    cliente.refresh_from_db()
    assert cliente.notif_cumpleanos is True
    evento = Bitacora.objects.get(entidad_id=str(cliente.pk))
    assert evento.datos == {"cambios": {"notif_cumpleanos": {"antes": False, "despues": True}}}


def test_hu010_ca4_sin_cambios_no_hay_evento(crear_cliente, usuario_tecnico):
    cliente = crear_cliente(notif_poliza_por_vencer=True)

    services.cambiar_preferencias(usuario_tecnico, cliente.pk, {"notif_poliza_por_vencer": True})

    assert not Bitacora.objects.exists()


def test_hu010_autorizar_desde_la_ficha_registra_fecha_y_usuario(crear_cliente, usuario_tecnico):
    cliente = crear_cliente(autoriza_datos=False)

    ficha = services.cambiar_preferencias(usuario_tecnico, cliente.pk, {"autoriza_datos": True})

    assert ficha.autoriza_datos_por == usuario_tecnico
    assert ficha.autoriza_datos_en is not None


# --- contrato HTTP --------------------------------------------------------------------------


def test_get_ficha_200_con_todos_los_datos(cliente_tecnico, crear_cliente):
    cliente = crear_cliente(nombres="Ana", ciudad="Tunja", estado="Cliente")

    r = cliente_tecnico.get(f"{URL}/{cliente.pk}")

    assert r.status_code == 200
    datos = r.json()
    assert datos["nombre"] == "Ana Prueba"
    assert datos["ciudad"] == "Tunja"
    assert datos["estado"] == "Cliente"
    assert datos["polizas"] == 0
    assert "notif_cumpleanos" in datos


def test_cualquier_rol_consulta_la_ficha(cliente_cobros, crear_cliente):
    assert cliente_cobros.get(f"{URL}/{crear_cliente().pk}").status_code == 200


def test_ca5_id_inexistente_responde_404(cliente_tecnico, db):
    r = cliente_tecnico.get(f"{URL}/999999")

    assert r.status_code == 404
    assert r.json()["codigo"] == "no_encontrado"


def test_sin_sesion_401(cliente_api, crear_cliente):
    assert cliente_api.get(f"{URL}/{crear_cliente().pk}").status_code == 401


def test_polizas_200_lista_vacia_y_404(cliente_tecnico, crear_cliente):
    cliente = crear_cliente()

    assert cliente_tecnico.get(f"{URL}/{cliente.pk}/polizas").json() == []
    assert cliente_tecnico.get(f"{URL}/999999/polizas").status_code == 404


def test_polizas_respeta_el_contrato(cliente_tecnico, crear_cliente, monkeypatch):
    cliente = crear_cliente()
    poliza = {
        "id": 7,
        "numero": "POL-001",
        "ramo": "Autos",
        "aseguradora": "Ficticia Seguros",
        "prima": "1200000.00",
        "estado": "Vigente",
    }
    monkeypatch.setattr(services, "polizas_del_cliente", lambda c, u=None: [poliza])

    r = cliente_tecnico.get(f"{URL}/{cliente.pk}/polizas")

    assert r.json() == [poliza]


def test_actividad_200_con_usuario_y_cambios(cliente_tecnico, crear_cliente, usuario_tecnico):
    cliente = crear_cliente(notif_cumpleanos=False)
    cliente_tecnico.patch(f"{URL}/{cliente.pk}/notificaciones", {"notif_cumpleanos": True})

    eventos = cliente_tecnico.get(f"{URL}/{cliente.pk}/actividad").json()

    assert len(eventos) == 1
    assert eventos[0]["usuario"] == "Sofía Téllez"
    assert eventos[0]["accion"] == "editar"
    assert eventos[0]["cambios"] == [{"campo": "notif_cumpleanos", "antes": False, "despues": True}]


def test_patch_notificaciones_200_y_se_refleja_al_recargar(cliente_tecnico, crear_cliente):
    cliente = crear_cliente(notif_aviso_cancelacion=False)

    r = cliente_tecnico.patch(
        f"{URL}/{cliente.pk}/notificaciones", {"notif_aviso_cancelacion": True}
    )

    assert r.status_code == 200
    assert r.json()["notif_aviso_cancelacion"] is True
    assert cliente_tecnico.get(f"{URL}/{cliente.pk}").json()["notif_aviso_cancelacion"] is True


@pytest.mark.parametrize("rol", [Usuario.Rol.ASESOR])
def test_patch_notificaciones_exige_clientes_editar(cliente_de, crear_usuario, crear_cliente, rol):
    """HU-049: cambiar preferencias modifica un cliente existente → `clientes.editar` (no el
    asesor comercial)."""
    cliente = crear_cliente()
    api = cliente_de(crear_usuario(correo="sin.editar@amerseguros.com", rol=rol))

    r = api.patch(f"{URL}/{cliente.pk}/notificaciones", {"notif_cumpleanos": True})

    assert r.status_code == 403
    cliente.refresh_from_db()
    assert cliente.notif_cumpleanos is False
    assert Bitacora.objects.filter(
        accion=Bitacora.Accion.ACCESO_DENEGADO, entidad_id="clientes.editar"
    ).exists()


def test_patch_notificaciones_valor_invalido_422(cliente_tecnico, crear_cliente):
    cliente = crear_cliente()

    r = cliente_tecnico.patch(f"{URL}/{cliente.pk}/notificaciones", {"notif_cumpleanos": "quizá"})

    assert r.status_code == 422
