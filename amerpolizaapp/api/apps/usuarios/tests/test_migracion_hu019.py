"""HU-019 D4 — la migración de datos asigna la sede por nombre y deriva el nombre de usuario."""

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor

ANTES = [("usuarios", "0003_usuario_campos_hu019"), ("sedes", "0001_sede")]
DESPUES = [("usuarios", "0005_usuario_sede_fk")]


def _migrar(destino):
    executor = MigrationExecutor(connection)
    executor.loader.build_graph()
    executor.migrate(destino)
    return executor.loader.project_state(destino).apps


@pytest.mark.django_db(transaction=True)
def test_asigna_sede_por_nombre_y_deriva_nombre_de_usuario():
    apps = _migrar(ANTES)
    Sede = apps.get_model("sedes", "Sede")
    Usuario = apps.get_model("usuarios", "Usuario")
    comunes = {"telefono": "1", "direccion": "x", "es_principal": False}
    Sede.objects.create(
        nombre="Duitama",
        nombre_normalizado="duitama",
        ciudad="Duitama",
        correo="d@a.co",
        **{**comunes, "es_principal": True},
    )
    Sede.objects.create(
        nombre="Bogotá", nombre_normalizado="bogota", ciudad="Bogotá", correo="b@a.co", **comunes
    )
    for correo, sede in [
        ("laura@a.co", "DUITAMA"),
        ("laura@b.co", " bogota "),
        ("x@a.co", "Sede borrada"),
    ]:
        Usuario.objects.create(correo=correo, nombre="Ána Ruiz", sede=sede, password="!")

    apps = _migrar(DESPUES)
    Usuario = apps.get_model("usuarios", "Usuario")
    usuarios = {u.correo: u for u in Usuario.objects.select_related("sede")}

    assert usuarios["laura@a.co"].sede.nombre == "Duitama"
    assert usuarios["laura@b.co"].sede.nombre == "Bogotá"
    assert usuarios["x@a.co"].sede is None
    assert usuarios["laura@a.co"].nombre_usuario == "laura"
    assert usuarios["laura@b.co"].nombre_usuario == "laura2"
    assert usuarios["x@a.co"].nombre_usuario == "xusr"
    assert usuarios["laura@a.co"].nombre_normalizado == "ana ruiz"


@pytest.mark.django_db(transaction=True)
def test_la_migracion_se_puede_revertir():
    apps = _migrar(DESPUES)
    Sede = apps.get_model("sedes", "Sede")
    Usuario = apps.get_model("usuarios", "Usuario")
    tunja = Sede.objects.create(
        nombre="Tunja",
        nombre_normalizado="tunja",
        ciudad="Tunja",
        correo="t@a.co",
        telefono="1",
        direccion="x",
        es_principal=True,
    )
    Usuario.objects.create(
        correo="c@a.co", nombre="C", nombre_usuario="ccc", sede=tunja, password="!"
    )

    apps = _migrar([("usuarios", "0002_control_ingreso")])
    Usuario = apps.get_model("usuarios", "Usuario")

    assert Usuario.objects.get(correo="c@a.co").sede == "Tunja"
    _migrar(DESPUES)
