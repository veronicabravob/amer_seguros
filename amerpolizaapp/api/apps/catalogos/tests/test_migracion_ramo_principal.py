"""HU-005 D13 — la migración convierte el texto del ramo principal en la llave al catálogo."""

import pytest
from django.db import IntegrityError, connection, transaction
from django.db.migrations.executor import MigrationExecutor

ANTES = [("catalogos", "0003_ramo_aplica_iva")]
DESPUES = [("catalogos", "0006_ramo_principal_fk")]


def _migrar(destino):
    executor = MigrationExecutor(connection)
    executor.loader.build_graph()
    executor.migrate(destino)
    return executor.loader.project_state(destino).apps


@pytest.mark.django_db(transaction=True)
def test_hu005_d13_cada_ramo_queda_enlazado_a_la_linea_de_su_texto():
    apps = _migrar(ANTES)
    Ramo = apps.get_model("catalogos", "Ramo")
    for principal, subramo in [
        ("Autos/Vehículos", "Livianos"),
        ("Autos/Vehículos", "Pesados"),
        ("Cumplimiento", "Seriedad"),
        ("Vida", "Livianos"),  # el mismo subramo en otra línea
        ("Hogar", "Vivienda"),  # fuera de la lista fija: se conserva como línea propia
        ("", "Sin línea"),
    ]:
        Ramo.objects.create(ramo_principal=principal, subramo=subramo)

    apps = _migrar(DESPUES)
    Ramo = apps.get_model("catalogos", "Ramo")
    RamoPrincipal = apps.get_model("catalogos", "RamoPrincipal")
    por_subramo = {r.subramo: r.ramo_principal for r in Ramo.objects.select_related()}

    assert por_subramo["Pesados"].nombre == "Autos/Vehículos"
    assert por_subramo["Pesados"].admite_beneficiario_oneroso is True
    assert por_subramo["Seriedad"].admite_beneficiario_oneroso is True
    assert por_subramo["Vivienda"].nombre == "Hogar"
    assert por_subramo["Vivienda"].admite_beneficiario_oneroso is False
    assert por_subramo["Sin línea"].nombre == "Sin ramo principal"
    assert RamoPrincipal.objects.count() == 10  # las ocho de la semilla + Hogar + sin línea
    assert RamoPrincipal.objects.get(nombre="Vida").nombre_normalizado == "vida"
    autos = RamoPrincipal.objects.get(nombre="Autos/Vehículos")
    with pytest.raises(IntegrityError), transaction.atomic():
        Ramo.objects.create(ramo_principal=autos, subramo="LIVIANOS")


@pytest.mark.django_db(transaction=True)
def test_hu005_d13_en_una_base_nueva_siembra_las_ocho_lineas():
    _migrar(ANTES)

    apps = _migrar(DESPUES)

    RamoPrincipal = apps.get_model("catalogos", "RamoPrincipal")
    assert sorted(RamoPrincipal.objects.values_list("nombre", flat=True)) == [
        "Autos/Vehículos",
        "Cumplimiento",
        "Manejo",
        "Responsabilidad Civil",
        "Salud",
        "Todo Riesgo",
        "Transporte",
        "Vida",
    ]


@pytest.mark.django_db(transaction=True)
def test_hu005_d13_la_migracion_se_puede_revertir():
    apps = _migrar(DESPUES)
    Ramo = apps.get_model("catalogos", "Ramo")
    RamoPrincipal = apps.get_model("catalogos", "RamoPrincipal")
    # La base de una prueba transaccional llega vacía: las líneas se crean aquí.
    for nombre in ("Vida", "Salud"):
        linea = RamoPrincipal.objects.create(nombre=nombre, nombre_normalizado=nombre.lower())
        Ramo.objects.create(ramo_principal=linea, subramo="Grupo")

    apps = _migrar(ANTES)
    Ramo = apps.get_model("catalogos", "Ramo")

    assert sorted(Ramo.objects.values_list("ramo_principal", "subramo")) == [
        ("Salud", "Grupo"),
        ("Vida", "Grupo"),
    ]
    _migrar(DESPUES)
