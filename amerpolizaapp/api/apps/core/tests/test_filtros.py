"""HU-047 — helper común de filtros múltiples (`apps.core.filtros`)."""

from typing import Literal

import pytest
from django.db.models import Q
from ninja import Query, Router, Schema
from ninja.testing import TestClient

from apps.core import filtros
from apps.core.filtros import MAX_VALORES, Ids, Textos, Valores
from apps.sedes.models import Sede

Color = Literal["rojo", "verde", "azul"]


class FiltrosDePrueba(Schema):
    ramo: Ids = []
    ramo_excluir: Ids = []
    color: Valores(Color) = []
    ciudad: Textos = []


router = Router()


@router.get("/eco")
def eco(request, f: Query[FiltrosDePrueba]):
    return f.dict()


cliente = TestClient(router)


def test_hu047_un_solo_valor_sigue_funcionando():
    assert cliente.get("/eco?ramo=5").json()["ramo"] == [5]


def test_hu047_la_clave_repetida_recibe_varios_valores():
    assert cliente.get("/eco?ramo=1&ramo=2&ramo_excluir=3").json() == {
        "ramo": [1, 2],
        "ramo_excluir": [3],
        "color": [],
        "ciudad": [],
    }


def test_hu047_tambien_acepta_valores_separados_por_comas_y_quita_repetidos():
    cuerpo = cliente.get("/eco?ramo=1,2,%202&color=rojo,azul").json()
    assert cuerpo["ramo"] == [1, 2]
    assert cuerpo["color"] == ["rojo", "azul"]


def test_hu047_el_texto_libre_no_se_parte_por_comas():
    cuerpo = cliente.get("/eco?ciudad=Bogot%C3%A1,%20D.C.&ciudad=Tunja").json()
    assert cuerpo["ciudad"] == ["Bogotá, D.C.", "Tunja"]


@pytest.mark.parametrize("consulta", ["ramo=abc", "ramo=0", "ramo=-2", "color=morado"])
def test_hu047_valores_invalidos_responden_422(consulta):
    assert cliente.get(f"/eco?{consulta}").status_code == 422


def test_hu047_hu048_cada_texto_respeta_el_limite_de_la_busqueda():
    assert cliente.get("/eco?ciudad=" + "a" * 100).status_code == 200
    assert cliente.get("/eco?ciudad=" + "a" * 101).status_code == 422


def test_hu047_mas_del_maximo_de_valores_responde_422():
    muchos = ",".join(str(i) for i in range(1, MAX_VALORES + 2))
    assert cliente.get(f"/eco?ramo={muchos}").status_code == 422
    justos = ",".join(str(i) for i in range(1, MAX_VALORES + 1))
    assert cliente.get(f"/eco?ramo={justos}").status_code == 200


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [(None, []), ("", []), (5, [5]), ("x", ["x"]), ([1, 1, None, 2], [1, 2]), ((3,), [3])],
)
def test_hu047_como_lista_acepta_lo_que_ya_usaban_los_servicios(valor, esperado):
    assert filtros.como_lista(valor) == esperado


@pytest.mark.django_db
def test_hu047_aplicar_incluye_y_excluye_con_in():
    a, b, c = (Sede.objects.create(nombre=n, ciudad="Tunja") for n in ("Uno", "Dos", "Tres"))
    base = Sede.objects.filter(pk__in=[a.pk, b.pk, c.pk])

    assert set(filtros.aplicar(base, "pk", [a.pk, b.pk])) == {a, b}
    assert set(filtros.aplicar(base, "pk", None, [a.pk])) == {b, c}
    assert set(filtros.aplicar(base, "pk", [a.pk, b.pk], [b.pk])) == {a}
    assert filtros.aplicar(base, "pk") is base
    assert "IN" in str(filtros.aplicar(base, "pk", [a.pk]).query)


@pytest.mark.django_db
def test_hu047_aplicar_puede_transformar_cada_valor():
    sede = Sede.objects.create(nombre="Centro", ciudad="Tunja")
    encontradas = filtros.aplicar(
        Sede.objects.all(), "nombre_normalizado", ["CENTRO"], None, str.lower
    )
    assert list(encontradas) == [sede]


def test_hu047_alguna_une_las_condiciones_con_or():
    assert filtros.alguna([], lambda v: Q(x=v)) is None
    union = filtros.alguna(["a", "b"], lambda v: Q(x=v))
    assert union == Q(x="a") | Q(x="b")


@pytest.mark.django_db
def test_hu047_total_de_no_cuenta_dos_veces_los_chips_que_se_solapan():
    Sede.objects.create(nombre="Uno", ciudad="Tunja")
    conteos = {"todas": 9, "a": 4, "b": 3}
    consulta = Sede.objects.all()
    assert filtros.total_de(conteos, [], consulta, "todas") == 9
    assert filtros.total_de(conteos, "a", consulta, "todas") == 4
    assert filtros.total_de(conteos, ["a", "b"], consulta, "todas") == consulta.count()
