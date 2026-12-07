"""HU-016: renovación de pólizas (apps.polizas.renovacion, design D1–D7)."""

from datetime import date, timedelta
from decimal import Decimal

import pytest

from apps.catalogos.models import ComisionRamo
from apps.core.excepciones import AccesoNegado, ReglaDeNegocio
from apps.core.models import Bitacora
from apps.parametros.models import MotivoPoliza
from apps.polizas import renovacion, services
from apps.polizas.models import Poliza
from apps.usuarios.models import Usuario

from .conftest import HOY

pytestmark = pytest.mark.usefixtures("hoy_fijo")

D = Decimal


# --- D5: vigencia siguiente -----------------------------------------------------------------


@pytest.mark.parametrize(
    ("dia", "meses", "esperado"),
    [
        (date(2026, 1, 31), 1, date(2026, 2, 28)),
        (date(2024, 2, 29), 12, date(2025, 2, 28)),
        (date(2027, 2, 28), 12, date(2028, 2, 28)),
        (date(2026, 11, 15), 3, date(2027, 2, 15)),
        (date(2026, 12, 1), 12, date(2027, 12, 1)),
    ],
)
def test_hu016_rn1_sumar_meses_con_fin_de_mes_y_bisiestos(dia, meses, esperado):
    assert renovacion.sumar_meses(dia, meses) == esperado


@pytest.mark.parametrize(
    ("inicio", "fin", "meses"),
    [
        (date(2026, 1, 10), date(2027, 1, 10), 12),
        (date(2026, 1, 10), date(2026, 7, 10), 6),
        (date(2026, 1, 10), date(2026, 1, 25), 1),
    ],
)
def test_hu016_rn1_meses_de_vigencia(inicio, fin, meses):
    assert renovacion.meses_de_vigencia(inicio, fin) == meses


def test_hu016_rn1_desde_el_dia_siguiente_con_la_misma_duracion(crear_poliza):
    poliza = crear_poliza(inicio=-355, fin=10)  # anual
    inicio, fin = renovacion.vigencia_siguiente(poliza)

    assert inicio == poliza.fecha_fin + timedelta(days=1)
    assert fin == renovacion.sumar_meses(inicio, 12)


# --- D4: disponibilidad (CA-4, RN-3) --------------------------------------------------------


@pytest.fixture
def motivo(db):
    return MotivoPoliza.objects.create(nombre="Cliente no renueva", no_renovacion=True)


def test_hu016_rn3_vigente_por_vencer_y_vencida_reciente_se_renuevan(crear_poliza):
    for fin in (200, 10, -30):
        assert renovacion.disponibilidad(crear_poliza(inicio=fin - 365, fin=fin)).disponible


def test_hu016_ca4_motivos_en_orden(crear_poliza, motivo):
    casos = [
        (crear_poliza(renovable=False), renovacion.MENSAJE_NO_RENOVABLE),
        (crear_poliza(motivo_no_renovacion=motivo), "motivo de no renovación: Cliente no renueva"),
        (crear_poliza(estado=Poliza.Estado.CANCELADA), "esta está cancelada"),
        (crear_poliza(inicio=-400, fin=-31), renovacion.MENSAJE_VENCIDA),
    ]
    for poliza, mensaje in casos:
        estado = renovacion.disponibilidad(poliza)
        assert estado.disponible is False
        assert mensaje in estado.motivo


def test_hu016_ca3_una_renovada_no_se_vuelve_a_renovar(crear_poliza):
    origen = crear_poliza()
    crear_poliza(numero="REN-1", poliza_origen=origen, es_renovacion=True)

    estado = renovacion.disponibilidad(origen)

    assert estado.disponible is False
    assert "ya fue renovada por la REN-1" in estado.motivo


# --- D6: propuesta y renovación --------------------------------------------------------------


@pytest.fixture
def escenario(escenario_base, asesor_con_propias):
    """El escenario con el asesor renovando sus pólizas (alcance «Propias»).

    HU-049 dejó al asesor comercial sin `polizas.editar`; estas pruebas de la renovación usan la
    matriz previa (`asesor_con_propias`) porque prueban también el alcance sobre la póliza.
    """
    return escenario_base


@pytest.fixture
def escenario_base(
    crear_usuario, crear_sede, crear_vendedor, crear_ramo, crear_aseguradora, crear_poliza
):
    """Un asesor con su vendedor, dueño de una póliza Por vencer de un ramo con 20 % de comisión."""
    asesor = crear_usuario(
        correo="asesor@amerseguros.com",
        nombre="Asesor",
        rol=Usuario.Rol.ASESOR,
        sede=crear_sede("Tunja"),
    )
    vendedor = crear_vendedor(usuario=asesor, pct_comision=D("10"), base_comision="prima_neta")
    ramo, aseguradora = crear_ramo(), crear_aseguradora(pct_iva=D("19"))
    comision = ComisionRamo.objects.create(ramo=ramo, aseguradora=aseguradora, pct=D("20"))
    origen = crear_poliza(
        inicio=-355,
        fin=10,
        ramo=ramo,
        aseguradora=aseguradora,
        asesor=asesor,
        vendedor=vendedor,
        sede=asesor.sede,
        riesgo="Placa ABC-123",
        valor_asegurado=D("40000000"),
    )
    return asesor, vendedor, comision, origen


def _datos(propuesta, **extra):
    datos = {k: v for k, v in propuesta["datos"].items() if k != "cliente_nombre"}
    expedicion = min(HOY, datos["fecha_inicio"])  # HU-051: obligatoria
    return {**datos, "numero": "REN-2027", "fecha_expedicion": expedicion, **extra}


def test_hu016_ca1_propuesta_con_datos_heredados(escenario):
    asesor, vendedor, _, origen = escenario

    propuesta = renovacion.propuesta(asesor, origen.pk)

    assert propuesta["disponible"] is True
    datos = propuesta["datos"]
    assert (datos["cliente_id"], datos["aseguradora_id"], datos["ramo_id"]) == (
        origen.cliente_id,
        origen.aseguradora_id,
        origen.ramo_id,
    )
    assert datos["riesgo"] == "Placa ABC-123"
    assert datos["vendedor_id"] == vendedor.pk
    assert datos["fecha_inicio"] == origen.fecha_fin + timedelta(days=1)


def test_hu016_ca1_vendedor_inactivo_no_se_hereda(escenario):
    asesor, vendedor, _, origen = escenario
    vendedor.activo = False
    vendedor.save()

    assert renovacion.propuesta(asesor, origen.pk)["datos"]["vendedor_id"] is None


def test_hu016_ca2_ca3_renueva_enlaza_y_cierra_la_anterior(escenario):
    asesor, vendedor, _, origen = escenario
    datos = _datos(renovacion.propuesta(asesor, origen.pk))

    nueva = renovacion.renovar(asesor, origen.pk, datos)

    origen.refresh_from_db()
    assert nueva.es_renovacion is True and nueva.poliza_origen == origen
    assert nueva.estado == Poliza.Estado.VIGENTE
    assert origen.estado == Poliza.Estado.RENOVADA
    assert not Poliza.objects.en_vigor(HOY).filter(pk=origen.pk).exists()
    assert Bitacora.objects.filter(
        entidad="polizas.Poliza", entidad_id=str(origen.pk), accion=Bitacora.Accion.CAMBIAR_ESTADO
    ).exists()
    # HU-018: la comisión del vendedor es la de su año 2.
    assert nueva.vendedor_anio == 2


def test_hu016_ca5_recalcula_con_los_porcentajes_vigentes(escenario):
    asesor, _, comision, origen = escenario
    comision.pct = D("25")
    comision.save()
    datos = _datos(renovacion.propuesta(asesor, origen.pk), prima_neta=D("2000000"))

    nueva = renovacion.renovar(asesor, origen.pk, datos)

    assert nueva.pct_comision == D("25")
    assert nueva.prima_neta == D("2000000")
    assert nueva.valor_comision == D("500000")


def test_hu016_no_renovable_responde_409(escenario):
    asesor, _, _, origen = escenario
    datos = _datos(renovacion.propuesta(asesor, origen.pk))
    Poliza.objects.filter(pk=origen.pk).update(renovable=False)

    with pytest.raises(ReglaDeNegocio) as error:
        renovacion.renovar(asesor, origen.pk, datos)

    assert error.value.codigo == "no_renovable"
    assert not Poliza.objects.filter(es_renovacion=True).exists()


def test_hu020_el_asesor_no_renueva_polizas_ajenas(escenario, crear_usuario, crear_sede):
    _, _, _, origen = escenario
    otro = crear_usuario(
        correo="otro@amerseguros.com", rol=Usuario.Rol.ASESOR, sede=crear_sede("Tunja")
    )

    with pytest.raises(AccesoNegado):
        renovacion.propuesta(otro, origen.pk)


def test_hu016_d7_detalle_con_la_cadena_y_la_disponibilidad(escenario, usuario):
    asesor, _, _, origen = escenario
    nueva = renovacion.renovar(asesor, origen.pk, _datos(renovacion.propuesta(asesor, origen.pk)))

    del_origen = services.detalle(usuario, origen.pk)
    de_la_nueva = services.detalle(usuario, nueva.pk)

    assert del_origen["renovaciones"] == [{"id": nueva.pk, "numero": nueva.numero}]
    assert del_origen["renovar"]["disponible"] is False
    assert de_la_nueva["poliza_origen"] == {"id": origen.pk, "numero": origen.numero}
    assert de_la_nueva["renovar"]["disponible"] is True
    assert de_la_nueva["renovacion"] is True


# --- contrato (D6) --------------------------------------------------------------------------


def _cuerpo(propuesta: dict, **extra) -> dict:
    datos = {k: v for k, v in propuesta["datos"].items() if k != "cliente_nombre"}
    expedicion = min(HOY.isoformat(), datos["fecha_inicio"])  # HU-051: obligatoria
    return {**datos, "numero": "REN-API-1", "fecha_expedicion": expedicion, **extra}


def test_hu016_endpoints_propuesta_y_renovar(escenario, cliente_de):
    asesor, _, _, origen = escenario
    cliente = cliente_de(asesor)

    r = cliente.get(f"/api/polizas/{origen.pk}/renovacion")
    assert r.status_code == 200, r.content
    propuesta = r.json()
    assert propuesta["disponible"] is True
    assert propuesta["datos"]["fecha_inicio"] == str(origen.fecha_fin + timedelta(days=1))

    r = cliente.post(f"/api/polizas/{origen.pk}/renovar", _cuerpo(propuesta))
    assert r.status_code == 201, r.content
    nueva = r.json()
    assert nueva["renovacion"] is True  # etiqueta RENOV
    assert nueva["renovar"]["disponible"] is True
    assert nueva["poliza_origen"] == {"id": origen.pk, "numero": origen.numero}

    # Ya renovada: 409 con el motivo.
    r = cliente.post(f"/api/polizas/{origen.pk}/renovar", _cuerpo(propuesta, numero="REN-API-2"))
    assert r.status_code == 409
    assert r.json()["codigo"] == "no_renovable"


def test_hu051_ca2_renovar_sin_expedicion_422(escenario, cliente_de):
    asesor, _, _, origen = escenario
    cliente = cliente_de(asesor)
    propuesta = cliente.get(f"/api/polizas/{origen.pk}/renovacion").json()
    assert "fecha_expedicion" not in propuesta["datos"]  # no se propone: se captura

    r = cliente.post(f"/api/polizas/{origen.pk}/renovar", _cuerpo(propuesta, fecha_expedicion=None))

    assert r.status_code == 422
    assert r.json()["campo"] == "fecha_expedicion"
    assert r.json()["mensaje"] == "La fecha de expedición es obligatoria"
    origen.refresh_from_db()
    assert origen.estado == Poliza.Estado.VIGENTE


def test_hu016_endpoint_valida_como_la_emision(escenario, cliente_de):
    asesor, _, _, origen = escenario
    cliente = cliente_de(asesor)
    propuesta = cliente.get(f"/api/polizas/{origen.pk}/renovacion").json()

    r = cliente.post(f"/api/polizas/{origen.pk}/renovar", _cuerpo(propuesta, numero=""))

    assert r.status_code == 422
    assert r.json()["campo"] == "numero"
    origen.refresh_from_db()
    assert origen.estado == Poliza.Estado.VIGENTE


def test_hu016_permisos(escenario_base, cliente_de, crear_usuario, cliente_api):
    """HU-049: el asesor comercial no renueva ni sus pólizas; Cobros y el Técnico sí."""
    asesor, _, _, origen = escenario_base
    asesor_api = cliente_de(asesor)

    assert asesor_api.get(f"/api/polizas/{origen.pk}/renovacion").status_code == 403
    assert cliente_api.get(f"/api/polizas/{origen.pk}/renovacion").status_code == 401
    assert asesor_api.get("/api/polizas/999999/renovacion").status_code == 403
    for n, rol in enumerate((Usuario.Rol.COBROS, Usuario.Rol.TECNICO)):
        operador = cliente_de(crear_usuario(correo=f"operador{n}@amerseguros.com", rol=rol))
        r = operador.get(f"/api/polizas/{origen.pk}/renovacion")
        assert r.status_code == 200, r.content
        assert r.json()["disponible"] is True
