"""HU-043 — Representante legal de la empresa (datos ficticios)."""

from datetime import date, timedelta

import pytest
from django.core.exceptions import ValidationError
from django.utils import timezone

from apps.clientes import services
from apps.clientes.models import Cliente
from apps.clientes.services import Filtros, cumple_anios
from apps.clientes.unificacion import unificar
from apps.core.models import Bitacora

URL = "/api/clientes"

EMPRESA = {
    "tipo": "Empresa",
    "documento": "900.123.456-8",
    "razon_social": "Ficticia Ingeniería SAS",
    "telefono": "+57 608 000 0001",
}

REPRESENTANTE = {
    "representante_nombre": "  Laura   Inventada Gómez ",
    "representante_documento": "52111222",
    "representante_fecha_nacimiento": date(1980, 5, 17),
}


def _errores(error) -> dict:
    return error.value.message_dict


def _hace_anios(anios: int, dias: int = 0) -> date:
    hoy = timezone.localdate()
    try:
        fecha = hoy.replace(year=hoy.year - anios)
    except ValueError:  # 29 de febrero
        fecha = hoy.replace(year=hoy.year - anios, day=28)
    return fecha + timedelta(days=dias)


# --- alta -----------------------------------------------------------------------------------


def test_hu043_empresa_guarda_su_representante_con_cedula_por_omision(usuario_tecnico):
    cliente = services.crear_cliente(usuario_tecnico, {**EMPRESA, **REPRESENTANTE})

    cliente.refresh_from_db()
    assert cliente.representante_nombre == "Laura Inventada Gómez"
    assert cliente.representante_tipo_documento == "C.C."
    assert cliente.representante_documento == "52.111.222"
    assert cliente.representante_documento_normalizado == "52111222"
    assert cliente.representante_fecha_nacimiento == date(1980, 5, 17)


def test_hu043_consorcio_tambien_tiene_representante(usuario_tecnico):
    cliente = services.crear_cliente(
        usuario_tecnico,
        {
            **EMPRESA,
            "tipo": "Consorcio",
            "representante_nombre": "Pedro Ficticio",
            "representante_tipo_documento": "Pasaporte",
            "representante_documento": "ab12345",
        },
    )

    assert cliente.representante_tipo_documento == "Pasaporte"
    assert cliente.representante_documento == "AB12345"


def test_hu043_empresa_sin_representante_queda_vacia(usuario_tecnico):
    cliente = services.crear_cliente(
        usuario_tecnico, {**EMPRESA, "representante_tipo_documento": "C.C."}
    )

    assert cliente.representante_nombre == ""
    assert cliente.representante_tipo_documento == ""
    assert cliente.representante_documento == ""
    assert cliente.representante_fecha_nacimiento is None


def test_hu043_persona_nunca_guarda_representante(usuario_tecnico):
    cliente = services.crear_cliente(
        usuario_tecnico,
        {
            "tipo": "Persona",
            "tipo_documento": "C.C.",
            "documento": "1052333444",
            "nombres": "Marina",
            "apellidos": "Ficticia",
            "telefono": "+57 311 000 0001",
            **REPRESENTANTE,
        },
    )

    cliente.refresh_from_db()
    for campo in Cliente.CAMPOS_REPRESENTANTE:
        assert getattr(cliente, campo) in ("", None), campo
    assert cliente.representante_documento_normalizado == ""


# --- validaciones ---------------------------------------------------------------------------


@pytest.mark.parametrize("documento", ["52A11222", "1234", "0123456"])
def test_hu043_documento_con_formato_de_cedula(usuario_tecnico, documento):
    with pytest.raises(ValidationError) as error:
        services.crear_cliente(
            usuario_tecnico, {**EMPRESA, **REPRESENTANTE, "representante_documento": documento}
        )

    assert "representante_documento" in _errores(error)


def test_hu043_el_representante_no_se_identifica_con_nit(usuario_tecnico):
    with pytest.raises(ValidationError) as error:
        services.crear_cliente(
            usuario_tecnico, {**EMPRESA, **REPRESENTANTE, "representante_tipo_documento": "NIT"}
        )

    assert _errores(error)["representante_tipo_documento"] == [services.MENSAJE_REPRESENTANTE_TIPO]


def test_hu043_fecha_futura(usuario_tecnico):
    manana = timezone.localdate() + timedelta(days=1)
    with pytest.raises(ValidationError) as error:
        services.crear_cliente(
            usuario_tecnico,
            {**EMPRESA, **REPRESENTANTE, "representante_fecha_nacimiento": manana},
        )

    assert _errores(error)["representante_fecha_nacimiento"] == [services.MENSAJE_FECHA_FUTURA]


def test_hu043_menor_de_edad(usuario_tecnico):
    with pytest.raises(ValidationError) as error:
        services.crear_cliente(
            usuario_tecnico,
            {**EMPRESA, **REPRESENTANTE, "representante_fecha_nacimiento": _hace_anios(18, 1)},
        )

    assert _errores(error)["representante_fecha_nacimiento"] == [services.MENSAJE_MENOR_DE_EDAD]


def test_hu043_cumple_18_hoy_es_mayor_de_edad(usuario_tecnico):
    cliente = services.crear_cliente(
        usuario_tecnico,
        {**EMPRESA, **REPRESENTANTE, "representante_fecha_nacimiento": _hace_anios(18)},
    )

    assert cliente.representante_fecha_nacimiento == _hace_anios(18)


def test_hu043_cumple_anios_29_de_febrero():
    nacimiento = date(2004, 2, 29)

    assert not cumple_anios(nacimiento, 18, date(2022, 2, 28))
    assert cumple_anios(nacimiento, 18, date(2022, 3, 1))
    assert cumple_anios(nacimiento, 18, date(2030, 1, 1))


@pytest.mark.parametrize(
    "dato",
    [
        {"representante_documento": "52111222"},
        {"representante_fecha_nacimiento": date(1980, 5, 17)},
    ],
)
def test_hu043_documento_o_fecha_sin_nombre(usuario_tecnico, dato):
    with pytest.raises(ValidationError) as error:
        services.crear_cliente(usuario_tecnico, {**EMPRESA, **dato})

    assert _errores(error)["representante_nombre"] == [services.MENSAJE_REPRESENTANTE_NOMBRE]


def test_hu043_el_borrador_no_exige_el_nombre_pero_si_el_formato(usuario_tecnico):
    borrador = services.crear_cliente(
        usuario_tecnico, {"tipo": "Empresa", "representante_documento": "52111222"}, borrador=True
    )
    assert borrador.representante_documento == "52.111.222"

    with pytest.raises(ValidationError) as error:
        services.crear_cliente(
            usuario_tecnico,
            {"tipo": "Empresa", "representante_documento": "12"},
            borrador=True,
        )
    assert "representante_documento" in _errores(error)

    with pytest.raises(ValidationError) as error:
        services.actualizar_borrador(usuario_tecnico, borrador.pk, EMPRESA, borrador=False)
    assert "representante_nombre" in _errores(error)


def test_hu043_el_documento_del_representante_no_es_unico(usuario_tecnico):
    services.crear_cliente(usuario_tecnico, {**EMPRESA, **REPRESENTANTE})
    otra = services.crear_cliente(
        usuario_tecnico,
        {**EMPRESA, "documento": "800.451.223-2", "razon_social": "Otra Ficticia SAS",
         **REPRESENTANTE},
    )  # fmt: skip

    assert otra.representante_documento == "52.111.222"


# --- edición y bitácora ---------------------------------------------------------------------


def test_hu043_cambiar_el_representante_queda_en_la_bitacora(usuario_tecnico):
    cliente = services.crear_cliente(usuario_tecnico, {**EMPRESA, **REPRESENTANTE})
    datos = {campo: getattr(cliente, campo) for campo in services.CAMPOS_EDITABLES}

    services.editar_cliente(
        usuario_tecnico, cliente.pk, {**datos, "representante_nombre": "Mario Ficticio"}
    )

    evento = Bitacora.objects.filter(
        entidad="clientes.Cliente", entidad_id=str(cliente.pk), accion=Bitacora.Accion.EDITAR
    ).get()
    assert evento.datos["cambios"] == {
        "representante_nombre": {"antes": "Laura Inventada Gómez", "despues": "Mario Ficticio"}
    }
    assert evento.resumen == "Editó nombre del representante legal"


def test_hu043_quitar_el_documento_quita_su_tipo(usuario_tecnico):
    cliente = services.crear_cliente(usuario_tecnico, {**EMPRESA, **REPRESENTANTE})
    datos = {campo: getattr(cliente, campo) for campo in services.CAMPOS_EDITABLES}

    editado = services.editar_cliente(
        usuario_tecnico, cliente.pk, {**datos, "representante_documento": ""}
    )

    assert editado.representante_tipo_documento == ""
    assert editado.representante_documento_normalizado == ""


def test_hu043_una_edicion_sin_los_campos_nuevos_los_conserva(usuario_tecnico):
    cliente = services.crear_cliente(usuario_tecnico, {**EMPRESA, **REPRESENTANTE})

    editado = services.editar_cliente(usuario_tecnico, cliente.pk, {**EMPRESA, "ciudad": "Tunja"})

    assert editado.representante_documento == "52.111.222"


# --- búsqueda -------------------------------------------------------------------------------


def test_hu043_el_listado_encuentra_la_empresa_por_la_cedula_del_representante(
    usuario_tecnico, crear_cliente
):
    empresa = services.crear_cliente(usuario_tecnico, {**EMPRESA, **REPRESENTANTE})
    crear_cliente(nombres="Laura", apellidos="Inventada Gómez")

    for q in ("52111222", "52.111.222", "111.22"):
        ids = [c.pk for c in services.listar_clientes(Filtros(q=q)).resultados]
        assert ids == [empresa.pk], q


def test_hu043_no_busca_por_el_nombre_del_representante(usuario_tecnico):
    services.crear_cliente(usuario_tecnico, {**EMPRESA, **REPRESENTANTE})

    assert services.listar_clientes(Filtros(q="Inventada")).total == 0


# --- unificación (HU-040) -------------------------------------------------------------------


def test_hu043_una_persona_no_recibe_representante_al_unificar(usuario):
    conservar = Cliente.objects.create(
        tipo=Cliente.Tipo.PERSONA, tipo_documento="C.C.", documento="52.333.444",
        nombres="ACME", apellidos="SAS", estado=Cliente.Estado.CLIENTE,
    )  # fmt: skip
    absorbido = Cliente.objects.create(
        tipo=Cliente.Tipo.EMPRESA, tipo_documento="NIT", razon_social="ACME SAS",
        representante_nombre="Laura Inventada", representante_tipo_documento="C.C.",
        representante_documento="52.111.222", estado=Cliente.Estado.CLIENTE,
    )  # fmt: skip

    unificar(conservar.pk, [absorbido.pk], usuario, aplicar=True)

    conservar.refresh_from_db()
    assert conservar.representante_nombre == ""
    assert conservar.representante_documento == ""
    assert "Representante legal: Laura Inventada" in conservar.observaciones
    assert "Documento del representante legal: 52.111.222" in conservar.observaciones


def test_hu043_una_empresa_completa_el_representante_al_unificar(usuario):
    conservar = Cliente.objects.create(
        tipo=Cliente.Tipo.EMPRESA, tipo_documento="NIT", documento="900.123.456-8",
        razon_social="ACME SAS", estado=Cliente.Estado.CLIENTE,
    )  # fmt: skip
    absorbido = Cliente.objects.create(
        tipo=Cliente.Tipo.EMPRESA, tipo_documento="NIT", razon_social="ACME SAS",
        representante_nombre="Laura Inventada", estado=Cliente.Estado.CLIENTE,
    )  # fmt: skip

    unificar(conservar.pk, [absorbido.pk], usuario, aplicar=True)

    conservar.refresh_from_db()
    assert conservar.representante_nombre == "Laura Inventada"


# --- contrato HTTP --------------------------------------------------------------------------


def test_hu043_api_crea_y_devuelve_el_representante(cliente_tecnico):
    r = cliente_tecnico.post(
        URL, {**EMPRESA, **REPRESENTANTE, "representante_fecha_nacimiento": "1980-05-17"}
    )

    assert r.status_code == 201
    datos = r.json()
    assert datos["representante_nombre"] == "Laura Inventada Gómez"
    assert datos["representante_tipo_documento"] == "C.C."
    assert datos["representante_documento"] == "52.111.222"
    assert datos["representante_fecha_nacimiento"] == "1980-05-17"

    ficha = cliente_tecnico.get(f"{URL}/{datos['id']}").json()
    assert ficha["representante_documento"] == "52.111.222"


def test_hu043_api_422_con_el_campo_del_representante(cliente_tecnico):
    r = cliente_tecnico.post(URL, {**EMPRESA, **REPRESENTANTE, "representante_documento": "12"})

    assert r.status_code == 422
    assert r.json()["campo"] == "representante_documento"
