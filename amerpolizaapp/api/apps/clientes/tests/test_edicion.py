"""Edición, ciclo de estado y auditoría del cliente (HU-011)."""

import pytest
from django.core.exceptions import ValidationError

from apps.clientes import services
from apps.clientes.models import Cliente
from apps.core.excepciones import ReglaDeNegocio
from apps.core.models import Bitacora
from apps.usuarios.models import Usuario

URL = "/api/clientes"


def _datos(cliente: Cliente, **cambios) -> dict:
    """Lo que enviaría el formulario: todos los campos editables, con algunos cambiados."""
    datos = {campo: getattr(cliente, campo) for campo in services.CAMPOS_EDITABLES}
    datos.update(cambios)
    return datos


@pytest.fixture
def persona(crear_cliente):
    return crear_cliente(
        nombres="Ana",
        documento="52.111.222",
        telefono="+57 310 000 0001",
        correo="ana@correo.co",
        estado="Cliente",
    )


@pytest.fixture
def cliente_recepcion(cliente_de, crear_usuario):
    return cliente_de(
        crear_usuario(
            correo="recepcion@amerseguros.com", nombre="Recepción", rol=Usuario.Rol.RECEPCION
        )
    )


@pytest.fixture
def cliente_cobros(cliente_de, crear_usuario):
    return cliente_de(
        crear_usuario(correo="cobros@amerseguros.com", nombre="Cobros", rol=Usuario.Rol.COBROS)
    )


# --- CA-1 y CA-5 ----------------------------------------------------------------------------


def test_hu011_ca1_cambia_telefono_y_correo(persona, usuario_asesor):
    ficha = services.editar_cliente(
        usuario_asesor,
        persona.pk,
        _datos(persona, telefono="+57 320 999 0000", correo="NUEVO@x.co"),
    )

    assert ficha.telefono == "+57 320 999 0000"
    assert ficha.correo == "nuevo@x.co"
    persona.refresh_from_db()
    assert persona.actualizado_por == usuario_asesor


def test_hu011_ca5_rn2_auditoria_con_autor_fecha_y_valores(persona, usuario_asesor):
    services.editar_cliente(
        usuario_asesor, persona.pk, _datos(persona, telefono="+57 320 999 0000", correo="n@x.co")
    )

    evento = Bitacora.objects.get(entidad_id=str(persona.pk))
    assert evento.accion == Bitacora.Accion.EDITAR
    assert evento.usuario == usuario_asesor
    assert evento.fecha is not None
    assert evento.resumen == "Editó correo, teléfono"
    assert evento.datos == {
        "cambios": {
            "correo": {"antes": "ana@correo.co", "despues": "n@x.co"},
            "telefono": {"antes": "+57 310 000 0001", "despues": "+57 320 999 0000"},
        }
    }


def test_hu011_sin_cambios_no_escribe_en_la_bitacora(persona, usuario_asesor):
    services.editar_cliente(usuario_asesor, persona.pk, _datos(persona))

    assert not Bitacora.objects.exists()


def test_hu011_edicion_aplica_las_reglas_del_alta(persona, usuario_asesor, crear_cliente):
    crear_cliente(documento="79.000.111")

    with pytest.raises(ValidationError):
        services.editar_cliente(usuario_asesor, persona.pk, _datos(persona, telefono=""))
    with pytest.raises(ValidationError):
        services.editar_cliente(usuario_asesor, persona.pk, _datos(persona, correo="malo"))
    with pytest.raises(ReglaDeNegocio) as error:
        services.editar_cliente(usuario_asesor, persona.pk, _datos(persona, documento="79000111"))
    assert error.value.codigo == "documento_duplicado"


def test_hu011_cambiar_el_documento_sin_polizas_se_permite(persona, usuario_asesor):
    ficha = services.editar_cliente(
        usuario_asesor, persona.pk, _datos(persona, documento="52111223")
    )

    assert ficha.documento == "52.111.223"


# --- CA-2 -----------------------------------------------------------------------------------


def test_hu011_ca2_documento_no_editable_con_polizas_emitidas(persona, usuario_asesor, monkeypatch):
    monkeypatch.setattr(services, "contar_polizas_emitidas", lambda cliente: 2)

    with pytest.raises(ReglaDeNegocio) as error:
        services.editar_cliente(usuario_asesor, persona.pk, _datos(persona, documento="52111223"))

    assert error.value.codigo == "documento_con_polizas"
    assert error.value.campo == "documento"
    assert "2 pólizas emitidas" in error.value.mensaje
    assert "corrección administrativa" in error.value.mensaje
    persona.refresh_from_db()
    assert persona.documento == "52.111.222"


def test_hu011_ca2_con_polizas_se_editan_los_demas_datos(persona, usuario_asesor, monkeypatch):
    monkeypatch.setattr(services, "contar_polizas_emitidas", lambda cliente: 1)

    ficha = services.editar_cliente(
        usuario_asesor, persona.pk, _datos(persona, documento="52111222", telefono="311")
    )

    assert ficha.telefono == "311"


# --- RN-1, CA-3 y CA-4 ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("antes", "despues"),
    [("Prospecto", "Cliente"), ("Cliente", "Inactivo"), ("Inactivo", "Cliente")],
)
def test_hu011_rn1_transiciones_permitidas(crear_cliente, usuario_asesor, antes, despues):
    cliente = crear_cliente(estado=antes)

    ficha = services.cambiar_estado_cliente(usuario_asesor, cliente.pk, despues)

    assert ficha.estado == despues
    evento = Bitacora.objects.get(accion=Bitacora.Accion.CAMBIAR_ESTADO)
    assert evento.datos == {"cambios": {"estado": {"antes": antes, "despues": despues}}}


@pytest.mark.parametrize(
    ("antes", "despues"),
    [
        ("Prospecto", "Inactivo"),
        ("Cliente", "Prospecto"),
        ("Inactivo", "Prospecto"),
        ("Cliente", "Cliente"),
    ],
)
def test_hu011_rn1_transiciones_rechazadas(crear_cliente, usuario_asesor, antes, despues):
    cliente = crear_cliente(estado=antes)

    with pytest.raises(ReglaDeNegocio) as error:
        services.cambiar_estado_cliente(usuario_asesor, cliente.pk, despues)

    assert error.value.codigo == "transicion_no_permitida"
    cliente.refresh_from_db()
    assert cliente.estado == antes


def test_hu011_ca3_inactivo_sale_de_los_seleccionables_y_sigue_en_el_historico(
    crear_cliente, usuario_asesor
):
    cliente = crear_cliente(estado="Cliente")

    services.cambiar_estado_cliente(usuario_asesor, cliente.pk, "Inactivo")

    assert cliente not in services.clientes_seleccionables()
    assert services.listar_clientes(services.Filtros(estado="Inactivo")).total == 1
    assert services.obtener_cliente(cliente.pk).estado == "Inactivo"


@pytest.mark.parametrize(
    ("vigentes", "texto"), [(1, "1 póliza vigente"), (3, "3 pólizas vigentes")]
)
def test_hu011_ca4_no_inactiva_con_polizas_vigentes(
    crear_cliente, usuario_asesor, monkeypatch, vigentes, texto
):
    cliente = crear_cliente(estado="Cliente")
    monkeypatch.setattr(services, "contar_polizas_vigentes", lambda c: vigentes)

    with pytest.raises(ReglaDeNegocio) as error:
        services.cambiar_estado_cliente(usuario_asesor, cliente.pk, "Inactivo")

    assert error.value.codigo == "cliente_con_polizas_vigentes"
    assert error.value.mensaje == f"No se puede inactivar el cliente: tiene {texto}"
    cliente.refresh_from_db()
    assert cliente.estado == "Cliente"


def test_extension_de_polizas_hoy_en_cero(crear_cliente):
    cliente = crear_cliente()

    assert services.contar_polizas_emitidas(cliente) == 0
    assert services.contar_polizas_vigentes(cliente) == 0


# --- contrato HTTP --------------------------------------------------------------------------


def test_put_200_y_la_ficha_lo_muestra(cliente_asesor, persona):
    r = cliente_asesor.put(
        f"{URL}/{persona.pk}", _datos(persona, telefono="+57 320 1", fecha_nacimiento=None)
    )

    assert r.status_code == 200
    assert r.json()["telefono"] == "+57 320 1"
    assert cliente_asesor.get(f"{URL}/{persona.pk}").json()["telefono"] == "+57 320 1"
    actividad = cliente_asesor.get(f"{URL}/{persona.pk}/actividad").json()
    assert actividad[0]["cambios"] == [
        {"campo": "telefono", "antes": "+57 310 000 0001", "despues": "+57 320 1"}
    ]
    assert actividad[0]["usuario"] == "Carlos Rincón"


def _denegaciones(accion: str) -> list[Bitacora]:
    return list(Bitacora.objects.filter(accion=Bitacora.Accion.ACCESO_DENEGADO, entidad_id=accion))


def test_put_ni_recepcion_ni_cobros_editan_y_queda_en_bitacora(
    cliente_recepcion, cliente_cobros, persona
):
    """HU-020 CA-4: Recepción crea y consulta clientes, pero no los edita (`clientes.editar`)."""
    datos = _datos(persona, telefono="311", fecha_nacimiento=None)

    r = cliente_recepcion.put(f"{URL}/{persona.pk}", datos)
    assert r.status_code == 403
    assert r.json()["codigo"] == "sin_permiso"
    assert cliente_cobros.put(f"{URL}/{persona.pk}", datos).status_code == 403

    persona.refresh_from_db()
    assert persona.telefono == "+57 310 000 0001"
    denegaciones = _denegaciones("clientes.editar")
    assert {d.usuario.rol for d in denegaciones} == {Usuario.Rol.RECEPCION, Usuario.Rol.COBROS}
    assert all(d.datos["ruta"] == f"{URL}/{persona.pk}" for d in denegaciones)


def test_put_inexistente_404_y_correo_invalido_422(cliente_asesor, persona):
    datos = _datos(persona, fecha_nacimiento=None)

    assert cliente_asesor.put(f"{URL}/999999", datos).status_code == 404
    r = cliente_asesor.put(f"{URL}/{persona.pk}", {**datos, "correo": "malo"})
    assert r.status_code == 422
    assert r.json()["campo"] == "correo"


def test_put_documento_con_polizas_409(cliente_asesor, persona, monkeypatch):
    monkeypatch.setattr(services, "contar_polizas_emitidas", lambda cliente: 1)

    r = cliente_asesor.put(
        f"{URL}/{persona.pk}", _datos(persona, documento="52111223", fecha_nacimiento=None)
    )

    assert r.status_code == 409
    assert r.json()["codigo"] == "documento_con_polizas"
    assert "1 póliza emitida" in r.json()["mensaje"]


def test_patch_estado_200_409_y_403(cliente_asesor, cliente_recepcion, crear_cliente, monkeypatch):
    cliente = crear_cliente(estado="Cliente")

    assert (
        cliente_recepcion.patch(f"{URL}/{cliente.pk}/estado", {"estado": "Inactivo"}).status_code
        == 403
    )
    r = cliente_asesor.patch(f"{URL}/{cliente.pk}/estado", {"estado": "Prospecto"})
    assert r.status_code == 409
    assert r.json()["codigo"] == "transicion_no_permitida"

    monkeypatch.setattr(services, "contar_polizas_vigentes", lambda c: 2)
    r = cliente_asesor.patch(f"{URL}/{cliente.pk}/estado", {"estado": "Inactivo"})
    assert r.status_code == 409
    assert r.json()["mensaje"] == "No se puede inactivar el cliente: tiene 2 pólizas vigentes"

    monkeypatch.setattr(services, "contar_polizas_vigentes", lambda c: 0)
    r = cliente_asesor.patch(f"{URL}/{cliente.pk}/estado", {"estado": "Inactivo"})
    assert r.status_code == 200
    assert r.json()["estado"] == "Inactivo"


def test_patch_estado_desconocido_422(cliente_asesor, crear_cliente):
    cliente = crear_cliente()

    r = cliente_asesor.patch(f"{URL}/{cliente.pk}/estado", {"estado": "Borrado"})

    assert r.status_code == 422
