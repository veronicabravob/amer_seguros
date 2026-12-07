"""HU-054 CA-9 — la migración 0020 pasa los anexos de reemplazo a prima adicional sin cambiar los
totales de las pólizas, y la reversa los deja como estaban."""

from datetime import date
from decimal import Decimal

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

D = Decimal
ANTES = [("polizas", "0018_tipo_contenido_mas_largo")]
DESPUES = [("polizas", "0020_anexos_a_prima_adicional")]


def _migrar(destino):
    """Lleva `polizas` a `destino` y las demás apps a su última migración."""
    executor = MigrationExecutor(connection)
    executor.loader.build_graph()
    apps_destino = {app for app, _ in destino}
    destino = destino + [n for n in executor.loader.graph.leaf_nodes() if n[0] not in apps_destino]
    executor.migrate(destino)
    return executor.loader.project_state(destino).apps


@pytest.fixture
def sin_documentos_obligatorios():
    """Anula la fixture automática de `conftest` (la base cambia de migración)."""


@pytest.fixture
def restaurar(transactional_db):
    """Empieza y termina con la base en la última migración, pase lo que pase."""
    _migrar(MigrationExecutor(connection).loader.graph.leaf_nodes())
    yield
    _migrar(MigrationExecutor(connection).loader.graph.leaf_nodes())


def _liquidacion(prima_neta, iva, comision, retencion, neta, valor_asegurado="0"):
    return {
        "prima_neta": str(prima_neta),
        "gastos_expedicion": "0",
        "pct_iva": "19",
        "valor_iva": str(iva),
        "prima_total": str(D(prima_neta) + D(iva)),
        "total_pagar": str(D(prima_neta) + D(iva)),
        "valor_asegurado": valor_asegurado,
        "pct_comision": "10",
        "valor_comision": str(comision),
        "pct_retencion": "11",
        "valor_retencion": str(retencion),
        "pct_retencion_iva": "0",
        "valor_retencion_iva": "0",
        "pct_retencion_ica": "0",
        "valor_retencion_ica": "0",
        "comision_neta": str(neta),
    }


def _datos(apps):
    """Una póliza sintética con tres anexos de reemplazo: sube la prima (100 → 150), sólo cambia
    el valor asegurado y baja la prima (150 → 120). La póliza quedó con la última liquidación."""
    Aseguradora = apps.get_model("catalogos", "Aseguradora")
    Ramo = apps.get_model("catalogos", "Ramo")
    Cliente = apps.get_model("clientes", "Cliente")
    Motivo = apps.get_model("parametros", "MotivoPoliza")
    Poliza = apps.get_model("polizas", "Poliza")
    Anexo = apps.get_model("polizas", "Anexo")
    principal = apps.get_model("catalogos", "RamoPrincipal").objects.create(
        nombre="Línea migración", nombre_normalizado="linea migracion"
    )
    ramo = Ramo.objects.create(
        ramo_principal=principal,
        subramo="Subramo migración",
        calcular_iva_gastos=False,
        aplica_iva=True,
        mostrar_mapa_oportunidad=True,
        activo=True,
    )
    poliza = Poliza.objects.create(
        numero="MIG-ANX-1",
        numero_normalizado="mig-anx-1",
        aseguradora=Aseguradora.objects.create(
            nombre="Aseguradora Migración", nit="900111222-3", gira_neto=False
        ),
        ramo=ramo,
        cliente=Cliente.objects.create(
            tipo="Persona", nombre="Cliente Migración", nombre_normalizado="cliente migracion"
        ),
        fecha_inicio=date(2026, 1, 1),
        fecha_fin=date(2027, 1, 1),
        fecha_expedicion=date(2025, 12, 24),
        prima_neta=D("120"),
        valor_iva=D("22.80"),
        prima_total=D("142.80"),
        total_pagar=D("142.80"),
        valor_asegurado=D("900"),
        pct_comision=D("10"),
        valor_comision=D("12"),
        valor_retencion=D("1.32"),
        comision_neta=D("10.68"),
    )
    motivo = Motivo.objects.create(nombre="Motivo anexo", nombre_normalizado="motivo anexo")
    v100 = _liquidacion("100", "19", "10", "1.10", "8.90", "500")
    v150 = _liquidacion("150", "28.50", "15", "1.65", "13.35", "500")
    v150b = _liquidacion("150", "28.50", "15", "1.65", "13.35", "900")
    v120 = _liquidacion("120", "22.80", "12", "1.32", "10.68", "900")
    comun = {"poliza": poliza, "motivo": motivo, "descripcion": "Anexo sintético"}
    Anexo.objects.create(
        numero=1,
        fecha=date(2026, 3, 1),
        prima_neta=D("150"),
        liquidacion_anterior=v100,
        liquidacion_nueva=v150,
        **comun,
    )
    Anexo.objects.create(
        numero=2,
        fecha=date(2026, 4, 1),
        valor_asegurado=D("900"),
        liquidacion_anterior=v150,
        liquidacion_nueva=v150b,
        **comun,
    )
    Anexo.objects.create(
        numero=3,
        fecha=date(2026, 5, 1),
        prima_neta=D("120"),
        liquidacion_anterior=v150b,
        liquidacion_nueva=v120,
        **comun,
    )
    Anexo.objects.create(numero=4, fecha=date(2026, 6, 1), **comun)
    return poliza.pk


MONTOS = (
    "prima_neta",
    "valor_iva",
    "prima_total",
    "total_pagar",
    "valor_comision",
    "valor_retencion",
    "comision_neta",
)


@pytest.mark.django_db(transaction=True)
def test_hu054_ca9_los_anexos_pasan_a_la_diferencia_sin_tocar_la_poliza(restaurar):
    apps = _migrar(ANTES)
    poliza_id = _datos(apps)
    Poliza = apps.get_model("polizas", "Poliza")
    antes = Poliza.objects.filter(pk=poliza_id).values(*MONTOS, "valor_asegurado").get()

    apps = _migrar(DESPUES)
    Poliza = apps.get_model("polizas", "Poliza")
    Anexo = apps.get_model("polizas", "Anexo")
    despues = Poliza.objects.filter(pk=poliza_id).values(*MONTOS, "valor_asegurado").get()
    assert despues == antes

    a1, a2, a3, a4 = Anexo.objects.filter(poliza_id=poliza_id).order_by("numero")
    assert (a1.prima_neta, a1.valor_iva, a1.prima_total, a1.valor_comision) == (
        D("50"),
        D("9.50"),
        D("59.50"),
        D("5"),
    )
    assert a2.prima_neta is None and a2.prima_total == 0 and a2.valor_asegurado == D("900")
    assert (a3.prima_neta, a3.total_pagar, a3.comision_neta) == (D("-30"), D("-35.70"), D("-2.67"))
    assert a4.prima_neta is None and a4.prima_total == 0
    for anexo in (a1, a2, a3, a4):
        assert anexo.fecha_expedicion == anexo.fecha_inicio
    # Prima inicial = póliza − Σ anexos: la emisión de 100.
    for campo, inicial in (("prima_neta", "100"), ("prima_total", "119"), ("valor_comision", "10")):
        suma = sum((getattr(a, campo) or 0 for a in (a1, a2, a3, a4)), D(0))
        assert despues[campo] - suma == D(inicial)


@pytest.mark.django_db(transaction=True)
def test_hu054_ca9_la_reversa_vuelve_al_reemplazo(restaurar):
    apps = _migrar(ANTES)
    poliza_id = _datos(apps)

    _migrar(DESPUES)
    apps = _migrar(ANTES)
    Anexo = apps.get_model("polizas", "Anexo")
    primas = list(
        Anexo.objects.filter(poliza_id=poliza_id).order_by("numero").values_list("prima_neta")
    )
    assert primas == [(D("150"),), (None,), (D("120"),), (None,)]
