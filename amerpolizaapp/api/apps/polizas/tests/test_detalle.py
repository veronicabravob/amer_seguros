"""HU-013: detalle de la póliza (services y endpoints)."""

from datetime import timedelta
from decimal import Decimal

import pytest

from apps.catalogos.tests.lineas import Linea, linea
from apps.clientes.models import Cliente
from apps.core.excepciones import AccesoNegado
from apps.core.models import Bitacora
from apps.core.services import registrar_evento
from apps.polizas import services
from apps.usuarios.models import Usuario

pytestmark = pytest.mark.usefixtures("hoy_fijo")

URL = "/api/polizas"


@pytest.fixture
def admin(crear_usuario, crear_sede):
    return crear_usuario(sede=crear_sede("Duitama"))


@pytest.fixture
def asesor(crear_usuario, crear_sede):
    return crear_usuario(
        correo="asesor.tunja@amerseguros.com",
        nombre="Asesor Tunja",
        rol=Usuario.Rol.ASESOR,
        sede=crear_sede("Tunja"),
    )


@pytest.fixture
def cobros(crear_usuario, crear_sede):
    return crear_usuario(
        correo="cobros@amerseguros.com", nombre="Cobros", rol=Usuario.Rol.COBROS, sede=None
    )


@pytest.fixture
def persona(db):
    return Cliente.objects.create(
        tipo="Persona",
        tipo_documento="C.C.",
        documento="79.512.334",
        nombres="Alberto",
        apellidos="Asegurado",
        telefono="+57 310 000 0001",
        estado="Cliente",
    )


# --- armado del detalle (CA-1, CA-2, CA-3) --------------------------------------------------


def test_hu013_ca1_resumen_con_todos_los_datos(admin, crear_poliza):
    poliza = crear_poliza(
        numero="994-0024-14",
        riesgo="Contrato 024-2024",
        inicio=-10,
        fin=355,
        asesor=admin,
        sede=admin.sede,
        renovable=False,
        forma_pago="Financiado",
    )
    d = services.detalle(admin, poliza.pk)
    assert d["numero"] == "994-0024-14"
    assert d["cliente"] == poliza.cliente.nombre
    assert d["documento"] == poliza.cliente.documento
    assert d["riesgo"] == "Contrato 024-2024"
    assert d["fecha_expedicion"] == poliza.fecha_inicio - timedelta(days=8)
    assert (d["renovable"], d["forma_pago"], d["asesor"]) == (False, "Financiado", "Laura Gómez")
    assert d["sede"] == "Duitama"
    assert d["estado_vigencia"] == "Vigente"


def test_hu013_ca2_liquidacion_guardada_con_comision_para_el_admin(admin, crear_poliza):
    poliza = crear_poliza(
        prima_neta=Decimal("12504202"),
        gastos_expedicion=Decimal("45000"),
        valor_iva=Decimal("2384348"),
        prima_total=Decimal("14880000"),
        total_pagar=Decimal("14933550"),
        valor_asegurado=Decimal("595200000"),
        pct_comision=Decimal("20"),
        valor_comision=Decimal("2500840"),
    )
    liq = services.detalle(admin, poliza.pk)["liquidacion"]
    assert liq["prima_total"] == Decimal("14880000")
    assert liq["total_pagar"] == liq["prima_neta"] + liq["gastos_expedicion"] + liq["valor_iva"]
    assert (liq["pct_comision"], liq["valor_comision"]) == (Decimal("20"), Decimal("2500840"))


def test_hu020_rn2_sin_comisiones_ver_la_comision_es_null(cobros, crear_poliza):
    liq = services.detalle(cobros, crear_poliza().pk)["liquidacion"]
    assert liq["pct_comision"] is None and liq["valor_comision"] is None
    assert liq["prima_neta"] == Decimal("1000000")


def test_hu013_ca3_tomador_asegurado_y_relacion(admin, crear_poliza, persona):
    poliza = crear_poliza(asegurado=persona, relacion_asegurado="Laboral")
    d = services.detalle(admin, poliza.pk)
    assert d["tomador"] == {
        "id": poliza.cliente_id,
        "nombre": poliza.cliente.nombre,
        "tipo_documento": "NIT",
        "documento": poliza.cliente.documento,
        "tipo_persona": "Jurídica",
    }
    assert d["asegurado"]["nombre"] == "Alberto Asegurado"
    assert d["asegurado"]["tipo_persona"] == "Natural"
    assert d["relacion"] == "Laboral"


def test_hu013_ca3_sin_asegurado_es_el_mismo_tomador(admin, crear_poliza):
    d = services.detalle(admin, crear_poliza().pk)
    assert d["asegurado"] == d["tomador"]
    assert d["relacion"] == "Tomador y asegurado"


def test_hu013_ca3_beneficiario_oneroso_cuando_el_ramo_lo_exige(admin, crear_poliza, crear_ramo):
    poliza = crear_poliza(
        ramo=crear_ramo(Linea.AUTOS, "Pesados"),
        beneficiario_oneroso_nombre="Banco de los Andes S.A.",
        beneficiario_oneroso_documento="890.900.150-4",
        beneficiario_en_remision=True,
    )
    assert services.detalle(admin, poliza.pk)["beneficiario"] == {
        "aplica": True,
        "nombre": "Banco de los Andes S.A.",
        "documento": "890.900.150-4",
        "en_remision": True,
    }


@pytest.mark.parametrize(
    ("principal", "aplica"),
    [
        (Linea.AUTOS, True),
        (Linea.CUMPLIMIENTO, True),
        (Linea.VIDA, False),
        (Linea.RESPONSABILIDAD_CIVIL, False),
        (Linea.TODO_RIESGO, False),
    ],
)
def test_hu013_ca4_beneficiario_aplica_segun_el_ramo(crear_ramo, principal, aplica):
    assert services.beneficiario_aplica(crear_ramo(principal, "Sub")) is aplica


def test_hu005_d13_la_marca_del_ramo_principal_decide_el_beneficiario_oneroso(
    admin, crear_poliza, crear_ramo
):
    """La regla dejó de ser una lista fija: el administrador la configura por línea."""
    hogar = linea("Hogar")
    poliza = crear_poliza(ramo=crear_ramo(hogar, "Vivienda"))
    assert services.detalle(admin, poliza.pk)["beneficiario"]["aplica"] is False

    hogar.admite_beneficiario_oneroso = True
    hogar.save()
    autos = linea(Linea.AUTOS)
    autos.admite_beneficiario_oneroso = False
    autos.save()

    assert services.detalle(admin, poliza.pk)["beneficiario"]["aplica"] is True
    assert services.beneficiario_aplica(crear_ramo(Linea.AUTOS, "Motos")) is False


def test_hu013_rn3_contadores_reales(admin, crear_poliza):
    assert services.detalle(admin, crear_poliza().pk)["contadores"] == {
        "anexos": 0,
        "archivos": 0,
        "siniestros": 0,
        "riesgos": 0,  # HU-050
    }


# --- alcance y edición (D1, D4) -------------------------------------------------------------


def test_hu013_ca7_inexistente_no_se_encuentra(admin, asesor):
    from apps.polizas.models import Poliza

    for usuario in (admin, asesor):
        with pytest.raises(Poliza.DoesNotExist):
            services.detalle(usuario, 999999)


def test_hu013_el_asesor_abre_pero_no_edita_la_poliza_de_otra_sede(asesor, admin, crear_poliza):
    otra_sede = crear_poliza(sede=admin.sede, asesor=admin)
    detalle = services.detalle(asesor, otra_sede.pk)
    assert detalle["id"] == otra_sede.pk
    assert detalle["puede_editar"] is False


def test_hu020_ca2_el_asesor_edita_solo_las_suyas(asesor, admin, crear_poliza, asesor_con_propias):
    """El alcance «Propias», con la matriz previa a HU-049 (hoy el asesor no edita)."""
    propia = crear_poliza(sede=asesor.sede, asesor=asesor)
    ajena = crear_poliza(sede=asesor.sede, asesor=admin)
    sin_asesor = crear_poliza(sede=asesor.sede)
    assert services.detalle(asesor, propia.pk)["puede_editar"] is True
    assert services.detalle(asesor, ajena.pk)["puede_editar"] is False
    assert services.detalle(asesor, sin_asesor.pk)["puede_editar"] is False
    assert services.detalle(admin, ajena.pk)["puede_editar"] is True


def test_hu049_el_asesor_no_edita_ni_sus_polizas(asesor, crear_poliza):
    assert services.detalle(asesor, crear_poliza(asesor=asesor).pk)["puede_editar"] is False


def test_hu049_cobros_edita_cualquier_poliza(cobros, admin, crear_poliza):
    assert services.detalle(cobros, crear_poliza(asesor=admin).pk)["puede_editar"] is True


def test_hu020_exigir_edicion_deniega_y_audita(asesor, admin, crear_poliza, asesor_con_propias):
    propia = crear_poliza(sede=asesor.sede, asesor=asesor)
    ajena = crear_poliza(sede=asesor.sede, asesor=admin)
    services.exigir_edicion(asesor, propia)
    with pytest.raises(AccesoNegado):
        services.exigir_edicion(asesor, ajena)
    assert Bitacora.objects.filter(
        accion=Bitacora.Accion.ACCESO_DENEGADO, usuario=asesor, entidad_id="polizas.editar"
    ).exists()


# --- actividad (D8) -------------------------------------------------------------------------


def test_hu013_actividad_del_mas_reciente_al_mas_antiguo_con_limite(admin, crear_poliza):
    poliza = crear_poliza()
    otra = crear_poliza()
    for n in range(25):
        registrar_evento(admin, Bitacora.Accion.EDITAR, poliza, resumen=f"Cambio {n}")
    registrar_evento(admin, Bitacora.Accion.EDITAR, otra, resumen="De otra póliza")
    eventos = services.actividad(admin, poliza.pk)
    assert len(eventos) == 20
    assert eventos[0].resumen == "Cambio 24"
    assert all(e.entidad_id == str(poliza.pk) for e in eventos)


# --- endpoints ------------------------------------------------------------------------------


def test_detalle_200_con_su_contrato(cliente_admin, crear_poliza):
    poliza = crear_poliza(numero="DET-1")
    r = cliente_admin.get(f"{URL}/{poliza.pk}")
    assert r.status_code == 200
    cuerpo = r.json()
    assert cuerpo["numero"] == "DET-1"
    assert cuerpo["liquidacion"]["valor_comision"] == "150000.00"
    assert cuerpo["beneficiario"]["aplica"] is True
    assert cuerpo["contadores"] == {"anexos": 0, "archivos": 0, "siniestros": 0, "riesgos": 0}
    assert cuerpo["puede_editar"] is True


def test_detalle_para_el_asesor_sin_comision(cliente_asesor, crear_poliza):
    cuerpo = cliente_asesor.get(f"{URL}/{crear_poliza().pk}").json()
    assert cuerpo["liquidacion"]["pct_comision"] is None
    assert cuerpo["liquidacion"]["valor_comision"] is None


def test_detalle_404_401(cliente_admin, cliente_api, crear_poliza):
    r = cliente_admin.get(f"{URL}/999999")
    assert r.status_code == 404
    assert r.json()["codigo"] == "no_encontrado"
    assert cliente_api.get(f"{URL}/{crear_poliza().pk}").status_code == 401


def test_actividad_200_y_404(cliente_admin, usuario, crear_poliza):
    poliza = crear_poliza()
    registrar_evento(usuario, Bitacora.Accion.CREAR, poliza, resumen="Registró la póliza X")
    r = cliente_admin.get(f"{URL}/{poliza.pk}/actividad")
    assert r.status_code == 200
    assert r.json()[0]["resumen"] == "Registró la póliza X"
    assert r.json()[0]["usuario"] == "Laura Gómez"
    assert cliente_admin.get(f"{URL}/999999/actividad").status_code == 404
