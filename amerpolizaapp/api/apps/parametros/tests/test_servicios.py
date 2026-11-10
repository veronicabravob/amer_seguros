"""Servicio común de los catálogos simples (HU-006).

Las pruebas que usan la fixture `catalogo` corren una vez por catálogo (ver `conftest.py`).
"""

import pytest
from django.core.exceptions import ValidationError

from apps.core.excepciones import ReglaDeNegocio
from apps.core.models import Bitacora
from apps.parametros import services, usos
from apps.parametros.models import Cobertura, EstadoSiniestro, MotivoPoliza, TipoAfiliacion


@pytest.fixture
def modelo(catalogo):
    return catalogo[0]


@pytest.fixture
def crear(modelo, datos, usuario_admin):
    def _crear(nombre="Elemento de prueba", **cambios):
        return services.crear(modelo, usuario_admin, datos(nombre, **cambios))

    return _crear


# --- CA-1: creación ------------------------------------------------------------------------


def test_hu006_ca1_crea_un_elemento_activo_y_auditado(crear, modelo, usuario_admin):
    elemento = crear("Asistencia en viaje")

    assert modelo.objects.get(pk=elemento.pk).nombre == "Asistencia en viaje"
    assert elemento.activo is True
    assert elemento.creado_por == usuario_admin
    assert elemento.creado_en is not None
    evento = Bitacora.objects.get()
    assert evento.accion == Bitacora.Accion.CREAR
    assert evento.entidad == modelo._meta.label


# --- CA-2 / RN-1: nombre obligatorio y único ---------------------------------------------------


@pytest.mark.parametrize("vacio", ["", "    "])
def test_hu006_ca2_nombre_obligatorio(crear, modelo, vacio):
    with pytest.raises(ValidationError) as error:
        crear(vacio)

    assert "nombre" in error.value.message_dict
    assert not modelo.objects.exists()


@pytest.mark.parametrize(
    "repetido", ["asistencia en viaje", "  ASISTENCIA   EN VIAJE ", "Asistencia en víaje"]
)
def test_hu006_rn1_nombre_unico_ignorando_mayusculas_acentos_y_espacios(crear, modelo, repetido):
    crear("Asistencia en viaje")

    with pytest.raises(ReglaDeNegocio) as error:
        crear(repetido)

    assert error.value.codigo == "nombre_duplicado"
    assert error.value.campo == "nombre"
    assert modelo._meta.verbose_name in error.value.mensaje
    assert modelo.objects.count() == 1


def test_hu006_rn1_el_mismo_nombre_vale_en_otro_catalogo(crear, modelo, usuario_admin):
    crear("Titular")
    otro = Cobertura if modelo is not Cobertura else TipoAfiliacion

    services.crear(otro, usuario_admin, {"nombre": "Titular"})

    assert otro.objects.filter(nombre="Titular").exists()


def test_hu006_guarda_el_nombre_sin_espacios_sobrantes(crear):
    assert crear("  Muerte    accidental ").nombre == "Muerte accidental"


# --- CA-3: búsqueda --------------------------------------------------------------------------


def test_hu006_ca3_busca_sin_mayusculas_ni_acentos(crear, modelo):
    crear("Pérdida total por hurto")
    crear("Rotura de maquinaria")

    resultado = services.listar(modelo, "PERDIDA")

    assert [e.nombre for e in resultado] == ["Pérdida total por hurto"]
    assert services.listar(modelo, "").count() == 2


def test_hu006_lista_por_nombre(crear, modelo):
    crear("Zeta")
    crear("Alfa")

    assert [e.nombre for e in services.listar(modelo)] == ["Alfa", "Zeta"]


# --- edición e inactivación --------------------------------------------------------------------


def test_hu006_editar_renombra_y_deja_constancia_del_nombre_anterior(
    crear, modelo, datos, usuario_admin
):
    elemento = crear("Prorroga")

    editado = services.editar(modelo, usuario_admin, elemento.pk, datos("Prórroga"))

    assert editado.nombre == "Prórroga"
    evento = Bitacora.objects.get(accion=Bitacora.Accion.EDITAR)
    assert evento.datos["antes"]["nombre"] == "Prorroga"


def test_hu006_editar_con_el_nombre_de_otro_es_duplicado(crear, modelo, datos, usuario_admin):
    crear("Alfa")
    beta = crear("Beta")

    with pytest.raises(ReglaDeNegocio):
        services.editar(modelo, usuario_admin, beta.pk, datos("ALFA"))


def test_hu006_editar_un_elemento_que_no_existe(modelo, datos, usuario_admin):
    with pytest.raises(modelo.DoesNotExist):
        services.editar(modelo, usuario_admin, 999, datos())


def test_hu006_inactivar_lo_saca_de_los_activos(crear, modelo, usuario_admin):
    elemento = crear("Alfa")
    crear("Beta")

    services.cambiar_estado(modelo, usuario_admin, elemento.pk, False)

    assert [e.nombre for e in services.listar(modelo, activo=True)] == ["Beta"]
    assert [e.nombre for e in services.listar(modelo, activo=False)] == ["Alfa"]
    assert services.listar(modelo).count() == 2
    assert Bitacora.objects.filter(accion=Bitacora.Accion.CAMBIAR_ESTADO).count() == 1


def test_hu006_cambiar_estado_es_idempotente(crear, modelo, usuario_admin):
    elemento = crear("Alfa")

    services.cambiar_estado(modelo, usuario_admin, elemento.pk, True)

    assert not Bitacora.objects.filter(accion=Bitacora.Accion.CAMBIAR_ESTADO).exists()


def test_hu006_reactivar(crear, modelo, usuario_admin):
    elemento = crear("Alfa")
    services.cambiar_estado(modelo, usuario_admin, elemento.pk, False)

    assert services.cambiar_estado(modelo, usuario_admin, elemento.pk, True).activo is True


# --- RN-3: inactivar en lugar de borrar -----------------------------------------------------


def test_hu006_rn3_hoy_ningun_elemento_tiene_usos(crear):
    assert usos.contar_usos(crear("Alfa")) == 0


def test_hu006_rn3_elimina_un_elemento_sin_usos(crear, modelo, usuario_admin):
    elemento = crear("Alfa")

    services.eliminar(modelo, usuario_admin, elemento.pk)

    assert not modelo.objects.exists()
    assert Bitacora.objects.filter(accion=Bitacora.Accion.ELIMINAR).count() == 1


def test_hu006_rn3_no_elimina_un_elemento_en_uso(crear, modelo, usuario_admin, monkeypatch):
    elemento = crear("Alfa")
    monkeypatch.setitem(usos.CONTADORES_DE_USO, modelo, [lambda e: 2, lambda e: 1])

    with pytest.raises(ReglaDeNegocio) as error:
        services.eliminar(modelo, usuario_admin, elemento.pk)

    assert error.value.codigo == "en_uso"
    assert "3 registros" in error.value.mensaje
    assert "Inactívalo" in error.value.mensaje
    assert modelo.objects.filter(pk=elemento.pk).exists()


def test_hu006_rn3_mensaje_en_singular(crear, modelo, usuario_admin, monkeypatch):
    elemento = crear("Alfa")
    monkeypatch.setitem(usos.CONTADORES_DE_USO, modelo, [lambda e: 1])

    with pytest.raises(ReglaDeNegocio) as error:
        services.eliminar(modelo, usuario_admin, elemento.pk)

    assert "1 registro." in error.value.mensaje


def test_hu006_rn3_un_elemento_en_uso_si_se_puede_inactivar(
    crear, modelo, usuario_admin, monkeypatch
):
    elemento = crear("Alfa")
    monkeypatch.setitem(usos.CONTADORES_DE_USO, modelo, [lambda e: 5])

    assert services.cambiar_estado(modelo, usuario_admin, elemento.pk, False).activo is False


# --- punto de extensión de usos --------------------------------------------------------------


def test_registrar_contador_de_uso_es_idempotente_y_suma(monkeypatch, db):
    monkeypatch.setattr(usos, "CONTADORES_DE_USO", usos.defaultdict(list))
    contador = lambda e: 4  # noqa: E731
    usos.registrar_contador_de_uso(Cobertura, contador)
    usos.registrar_contador_de_uso(Cobertura, contador)
    usos.registrar_contador_de_uso(Cobertura, lambda e: 1)

    assert usos.contar_usos(Cobertura(nombre="x")) == 5
    assert usos.contar_usos(TipoAfiliacion(nombre="x")) == 0


# --- CA-4: marcas del motivo ---------------------------------------------------------------


def _motivo(usuario, nombre, **marcas):
    return services.crear(MotivoPoliza, usuario, {"nombre": nombre, **marcas})


def test_hu006_ca4_un_motivo_de_cancelacion_solo_aparece_en_cancelar(usuario_admin):
    _motivo(usuario_admin, "Vendió el objeto", cancelacion=True)
    _motivo(usuario_admin, "Prórroga", anexo=True)

    cancelar = services.listar(MotivoPoliza, accion="cancelacion")
    anexo = services.listar(MotivoPoliza, accion="anexo")

    assert [m.nombre for m in cancelar] == ["Vendió el objeto"]
    assert [m.nombre for m in anexo] == ["Prórroga"]
    assert not services.listar(MotivoPoliza, accion="no_renovacion").exists()


def test_hu006_d2_un_motivo_puede_tener_varias_marcas(usuario_admin):
    motivo = _motivo(usuario_admin, "Cambio de asesor", cancelacion=True, no_renovacion=True)

    assert motivo in services.listar(MotivoPoliza, accion="cancelacion")
    assert motivo in services.listar(MotivoPoliza, accion="no_renovacion")


def test_hu006_d2_un_motivo_sin_marcas_se_rechaza(usuario_admin):
    with pytest.raises(ValidationError) as error:
        _motivo(usuario_admin, "Sin acción")

    assert "cancelacion" in error.value.message_dict
    assert not MotivoPoliza.objects.exists()


def test_hu006_filtrar_por_accion_solo_aplica_a_motivos(usuario_admin):
    with pytest.raises(ReglaDeNegocio):
        services.listar(Cobertura, accion="cancelacion")
    with pytest.raises(ReglaDeNegocio):
        services.listar(MotivoPoliza, accion="otra")


# --- CA-5 / RN-2: color del estado de siniestro ------------------------------------------------


def test_hu006_ca5_guarda_el_color_en_mayusculas(usuario_admin):
    estado = services.crear(
        EstadoSiniestro, usuario_admin, {"nombre": "Pagado", "color": " #0e9f6e "}
    )

    assert estado.color == "#0E9F6E"


@pytest.mark.parametrize("color", ["", "azul", "#12345", "#1234567", "123456", "#GG0000"])
def test_hu006_rn2_color_invalido(usuario_admin, color):
    with pytest.raises(ValidationError) as error:
        services.crear(EstadoSiniestro, usuario_admin, {"nombre": "Pagado", "color": color})

    assert "color" in error.value.message_dict
    assert not EstadoSiniestro.objects.exists()


def test_str_es_el_nombre(crear):
    assert str(crear("Alfa")) == "Alfa"
