"""HU-005 D13 — ramos principales como catálogo configurable (`/api/parametros/ramos-principales`)
y su uso en los ramos (`/api/ramos`)."""

import pytest
from django.db import IntegrityError, transaction

from apps.catalogos.models import Ramo, RamoPrincipal
from apps.catalogos.seed import LINEAS
from apps.catalogos.tests.lineas import Linea, linea
from apps.core.models import Bitacora

URL = "/api/parametros/ramos-principales"
URL_RAMOS = "/api/ramos"


def ramo(principal_id=None, subramo="Livianos", **extra):
    datos = {"subramo": subramo, "comisiones": [], **extra}
    if principal_id is not None:
        datos["ramo_principal_id"] = principal_id
    return datos


# --- modelo y semilla ---------------------------------------------------------------------


def test_hu005_d13_la_migracion_siembra_las_ocho_lineas_con_su_marca_de_oneroso(db):
    sembradas = {
        r.nombre: r.admite_beneficiario_oneroso
        for r in RamoPrincipal.objects.filter(nombre__in=[n for n, _ in LINEAS])
    }

    assert sembradas == dict(LINEAS)
    assert {n for n, o in sembradas.items() if o} == {Linea.AUTOS, Linea.CUMPLIMIENTO}


def test_hu005_d13_el_nombre_es_unico_sin_mayusculas_ni_acentos(db):
    with pytest.raises(IntegrityError), transaction.atomic():
        RamoPrincipal.objects.create(nombre="  AUTOS/vehiculos ")


def test_hu005_d13_la_unicidad_ramo_principal_mas_subramo_sigue_en_la_base(db):
    autos = linea(Linea.AUTOS)
    Ramo.objects.create(ramo_principal=autos, subramo="Livianos")
    Ramo.objects.create(ramo_principal=linea(Linea.VIDA), subramo="Livianos")  # otra línea: sí

    with pytest.raises(IntegrityError), transaction.atomic():
        Ramo.objects.create(ramo_principal=autos, subramo="LIVIANOS")


def test_hu005_d13_str_del_ramo_usa_el_nombre_de_la_linea(db):
    assert str(Ramo(ramo_principal=linea(Linea.VIDA), subramo="Grupo")) == "Vida · Grupo"


# --- CRUD del catálogo --------------------------------------------------------------------


def test_hu005_d13_crear_ramo_principal_con_su_marca_de_oneroso(cliente_admin):
    r = cliente_admin.post(URL, {"nombre": "Hogar", "admite_beneficiario_oneroso": True})

    assert r.status_code == 201, r.content
    cuerpo = r.json()
    assert cuerpo["nombre"] == "Hogar"
    assert cuerpo["activo"] is True
    assert cuerpo["admite_beneficiario_oneroso"] is True
    assert cuerpo["ramos"] == 0
    assert Bitacora.objects.filter(entidad="catalogos.RamoPrincipal", accion="crear").exists()


def test_hu005_d13_nombre_repetido_responde_409(cliente_admin):
    r = cliente_admin.post(URL, {"nombre": "autos/vehiculos"})

    assert r.status_code == 409
    assert r.json()["codigo"] == "nombre_duplicado"
    assert r.json()["mensaje"] == "Ya existe un ramo principal con ese nombre"


def test_hu005_d13_editar_cambia_nombre_y_marca(cliente_admin):
    salud = linea(Linea.SALUD)

    r = cliente_admin.put(
        f"{URL}/{salud.pk}", {"nombre": "Salud y ARL", "admite_beneficiario_oneroso": True}
    )

    assert r.status_code == 200, r.content
    salud.refresh_from_db()
    assert (salud.nombre, salud.admite_beneficiario_oneroso) == ("Salud y ARL", True)


def test_hu005_d13_el_listado_filtra_por_texto_y_estado_y_cuenta_sus_ramos(cliente_admin):
    manejo = linea(Linea.MANEJO)
    Ramo.objects.create(ramo_principal=manejo, subramo="Global")
    Ramo.objects.create(ramo_principal=manejo, subramo="Oficial")
    linea("Mascotas", activo=False)

    activos = cliente_admin.get(URL, {"activo": "true"}).json()
    buscados = cliente_admin.get(URL, {"q": "MANEJ"}).json()

    assert "Mascotas" not in [e["nombre"] for e in activos]
    assert [(e["nombre"], e["ramos"]) for e in buscados] == [("Manejo", 2)]


def test_hu005_d13_cualquier_rol_consulta_y_solo_el_administrador_escribe(
    cliente_asesor, cliente_admin
):
    assert cliente_asesor.get(URL).status_code == 200

    r = cliente_asesor.post(URL, {"nombre": "Hogar"})

    assert r.status_code == 403
    assert r.json()["codigo"] == "sin_permiso"
    assert not RamoPrincipal.objects.filter(nombre="Hogar").exists()


def test_hu005_d13_con_ramos_no_se_elimina_y_hay_que_inactivarlo(cliente_admin):
    transporte = linea(Linea.TRANSPORTE)
    Ramo.objects.create(ramo_principal=transporte, subramo="Carga")

    r = cliente_admin.delete(f"{URL}/{transporte.pk}")

    assert r.status_code == 409
    assert r.json()["codigo"] == "en_uso"
    assert "Inactívalo" in r.json()["mensaje"]
    assert RamoPrincipal.objects.filter(pk=transporte.pk).exists()


def test_hu005_d13_sin_ramos_se_elimina(cliente_admin):
    hogar = linea("Hogar")

    assert cliente_admin.delete(f"{URL}/{hogar.pk}").status_code == 204
    assert not RamoPrincipal.objects.filter(pk=hogar.pk).exists()


def test_hu005_d13_inactivar_con_ramos_se_permite_y_los_ramos_siguen(cliente_admin):
    vida = linea(Linea.VIDA)
    existente = Ramo.objects.create(ramo_principal=vida, subramo="Grupo")

    r = cliente_admin.patch(f"{URL}/{vida.pk}/estado", {"activo": False})

    assert r.status_code == 200
    assert r.json()["activo"] is False
    assert r.json()["ramos"] == 1
    assert cliente_admin.get(f"{URL_RAMOS}/{existente.pk}").json()["ramo_principal"] == "Vida"


# --- el ramo usa la línea -----------------------------------------------------------------


def test_hu005_d13_el_ramo_se_crea_con_el_id_y_responde_id_y_nombre(cliente_admin):
    hogar = linea("Hogar")

    r = cliente_admin.post(URL_RAMOS, ramo(hogar.pk, subramo="Vivienda"))

    assert r.status_code == 201, r.content
    cuerpo = r.json()
    assert cuerpo["ramo_principal_id"] == hogar.pk
    assert cuerpo["ramo_principal"] == "Hogar"


def test_hu005_d13_por_compatibilidad_acepta_el_nombre_sin_acentos(cliente_admin):
    r = cliente_admin.post(URL_RAMOS, ramo(subramo="Pesados 2", ramo_principal="autos/vehiculos"))

    assert r.status_code == 201, r.content
    assert r.json()["ramo_principal"] == "Autos/Vehículos"


def test_hu005_d13_sin_ramo_principal_responde_422_en_su_campo(cliente_admin):
    r = cliente_admin.post(URL_RAMOS, ramo(subramo="Huérfano"))

    assert r.status_code == 422
    assert r.json()["campo"] == "ramo_principal"
    assert r.json()["mensaje"] == "Este campo es obligatorio"


def test_hu005_d13_id_inexistente_responde_422(cliente_admin):
    r = cliente_admin.post(URL_RAMOS, ramo(999_999))

    assert r.status_code == 422
    assert r.json()["campo"] == "ramo_principal"


def test_hu005_d13_un_ramo_nuevo_no_puede_usar_una_linea_inactiva(cliente_admin):
    inactiva = linea("Mascotas", activo=False)

    r = cliente_admin.post(URL_RAMOS, ramo(inactiva.pk, subramo="Perros"))

    assert r.status_code == 422
    assert r.json()["mensaje"] == "El ramo principal Mascotas está inactivo"


def test_hu005_d13_el_ramo_conserva_su_linea_aunque_se_haya_inactivado(cliente_admin):
    vieja = linea("Mascotas")
    existente = cliente_admin.post(URL_RAMOS, ramo(vieja.pk, subramo="Gatos")).json()
    RamoPrincipal.objects.filter(pk=vieja.pk).update(activo=False)

    r = cliente_admin.put(
        f"{URL_RAMOS}/{existente['id']}", ramo(vieja.pk, subramo="Gatos y perros")
    )

    assert r.status_code == 200, r.content
    assert r.json()["subramo"] == "Gatos y perros"


def test_hu005_d13_la_busqueda_de_ramos_encuentra_por_la_linea_sin_acentos(cliente_admin):
    Ramo.objects.create(ramo_principal=linea("Daños Materiales"), subramo="Equipos")

    r = cliente_admin.get(URL_RAMOS, {"q": "danos"})

    assert [x["subramo"] for x in r.json()] == ["Equipos"]
