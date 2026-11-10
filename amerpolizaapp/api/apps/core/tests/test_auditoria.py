"""Auditoría: `guardar` rellena creado_por/actualizado_por y `registrar_evento` la bitácora."""

from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError

from apps.core.models import Bitacora
from apps.core.services import guardar, registrar_evento
from apps.core.tests.test_modelo_auditable import CosaAuditada, tabla_de_prueba  # noqa: F401


@pytest.mark.usefixtures("tabla_de_prueba")
class TestGuardar:
    def test_en_un_alta_fija_creado_por_y_actualizado_por(self, usuario_admin):
        cosa = guardar(CosaAuditada(nombre="nueva"), usuario_admin)

        cosa.refresh_from_db()
        assert cosa.pk is not None
        assert cosa.creado_por == usuario_admin
        assert cosa.actualizado_por == usuario_admin

    def test_al_editar_solo_cambia_actualizado_por(self, usuario_admin, usuario_asesor):
        cosa = guardar(CosaAuditada(nombre="nueva"), usuario_admin)

        cosa.nombre = "editada"
        guardar(cosa, usuario_asesor)

        cosa.refresh_from_db()
        assert cosa.creado_por == usuario_admin
        assert cosa.actualizado_por == usuario_asesor

    def test_valida_antes_de_guardar(self, usuario_admin):
        with pytest.raises(ValidationError) as error:
            guardar(CosaAuditada(nombre=""), usuario_admin)

        assert "nombre" in error.value.message_dict
        assert not CosaAuditada.objects.exists()

    def test_se_puede_omitir_la_validacion(self, usuario_admin):
        cosa = guardar(CosaAuditada(nombre=""), usuario_admin, validar=False)

        assert cosa.pk is not None

    def test_sin_usuario_no_toca_la_auditoria(self):
        cosa = guardar(CosaAuditada(nombre="anónima"))

        assert cosa.creado_por is None
        assert cosa.actualizado_por is None


def test_guardar_funciona_con_modelos_sin_auditoria(usuario_admin):
    evento = Bitacora(accion=Bitacora.Accion.CREAR, entidad="x")

    guardar(evento, usuario_admin)

    assert evento.pk is not None


def test_registrar_evento_con_una_instancia(usuario_admin, usuario_asesor):
    evento = registrar_evento(
        usuario_admin,
        Bitacora.Accion.EDITAR,
        usuario_asesor,
        resumen="Cambió la sede",
        datos={"antes": {"sede": "Tunja"}, "prima": Decimal("12.50")},
    )

    evento.refresh_from_db()
    assert evento.usuario == usuario_admin
    assert evento.accion == "editar"
    assert evento.entidad == "usuarios.Usuario"
    assert evento.entidad_id == str(usuario_asesor.pk)
    assert evento.resumen == "Cambió la sede"
    assert evento.datos == {"antes": {"sede": "Tunja"}, "prima": "12.50"}
    assert evento.fecha is not None


def test_registrar_evento_con_texto(db):
    evento = registrar_evento(None, "eliminar", "polizas.Poliza", 42)

    assert evento.entidad == "polizas.Poliza"
    assert evento.entidad_id == "42"
    assert evento.datos == {}
    assert str(evento) == "Eliminar polizas.Poliza#42"


def test_registrar_evento_rechaza_acciones_desconocidas(db):
    with pytest.raises(ValueError):
        registrar_evento(None, "inventada", "x")


def test_la_bitacora_se_lista_de_la_mas_reciente_a_la_mas_antigua(db):
    primero = registrar_evento(None, Bitacora.Accion.CREAR, "x", 1)
    segundo = registrar_evento(None, Bitacora.Accion.CAMBIAR_ESTADO, "x", 1)

    assert list(Bitacora.objects.all()) == [segundo, primero]


def test_el_resumen_se_recorta(db):
    evento = registrar_evento(None, Bitacora.Accion.CREAR, "x", resumen="a" * 300)

    assert len(evento.resumen) == 255
