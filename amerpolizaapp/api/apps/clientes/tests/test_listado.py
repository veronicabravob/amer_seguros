"""HU-008 — listado de clientes: búsqueda, filtros, contadores y paginación."""

import pytest
from django.db import IntegrityError

from apps.clientes import services
from apps.clientes.models import Cliente
from apps.clientes.services import Filtros, listar_clientes


def nombres(pagina):
    return [c.nombre for c in pagina.resultados]


def test_deriva_nombre_y_columnas_normalizadas(crear_cliente):
    persona = crear_cliente(nombres=" Álvaro  ", apellidos="Salgado  Guzmán", ciudad=" Bogotá ")
    empresa = crear_cliente(tipo="Empresa", razon_social="Ágora SAS", documento="901.333.555-3")

    assert persona.nombre == "Álvaro Salgado Guzmán"
    assert persona.nombre_normalizado == "alvaro salgado guzman"
    assert persona.ciudad == "Bogotá"
    assert persona.ciudad_normalizada == "bogota"
    assert empresa.nombre == "Ágora SAS"
    assert empresa.documento_normalizado == "9013335553"
    assert str(empresa) == "Ágora SAS"


def test_documento_unico_por_tipo_en_la_base(crear_cliente):
    crear_cliente(documento="79.512.334")

    with pytest.raises(IntegrityError):
        crear_cliente(documento="79512334")


def test_hu008_ca1_listado_ordenado_del_mas_reciente_con_totales(crear_cliente):
    for i in range(3):
        crear_cliente(nombres=f"N{i}")

    pagina = listar_clientes(Filtros())

    assert nombres(pagina) == ["N2 Prueba", "N1 Prueba", "N0 Prueba"]
    assert pagina.total == pagina.total_agencia == 3
    assert pagina.resultados[0].polizas == 0


def test_hu008_rn2_pagina_de_25_del_lado_del_servidor(crear_cliente):
    for i in range(27):
        crear_cliente(nombres=f"N{i:02d}")

    primera = listar_clientes(Filtros())
    segunda = listar_clientes(Filtros(), pagina=2)

    assert len(primera.resultados) == 25
    assert (primera.paginas, primera.total) == (2, 27)
    assert nombres(segunda) == ["N01 Prueba", "N00 Prueba"]


@pytest.mark.parametrize(
    ("pagina", "tam", "esperada", "tam_real"),
    [(0, 25, 1, 25), (99, 25, 1, 25), (1, 500, 1, 100), (1, 0, 1, 1)],
)
def test_pagina_y_tamano_se_acotan(crear_cliente, pagina, tam, esperada, tam_real):
    crear_cliente()

    resultado = listar_clientes(Filtros(), pagina=pagina, tam=tam)

    assert (resultado.pagina, resultado.tam) == (esperada, tam_real)


def test_hu008_ca2_filtro_por_estado_y_contadores(crear_cliente):
    crear_cliente(estado="Cliente")
    crear_cliente(estado="Prospecto", nombres="Pro")
    crear_cliente(estado="Inactivo")

    pagina = listar_clientes(Filtros(estado="Prospecto"))

    assert nombres(pagina) == ["Pro Prueba"]
    assert pagina.total == 1
    # Los contadores no dependen del chip elegido.
    assert pagina.conteos == {"todos": 3, "Cliente": 1, "Prospecto": 1, "Inactivo": 1}


@pytest.mark.parametrize(
    "texto", ["ÁLVARO", "alvaro", "salgado guz", "A.SALGADO@correo", "19.334", "19334556"]
)
def test_hu008_ca3_busqueda_sin_mayusculas_ni_acentos(crear_cliente, texto):
    crear_cliente(
        nombres="Álvaro",
        apellidos="Salgado Guzmán",
        correo="a.salgado@correo.co",
        documento="19.334.556",
    )
    crear_cliente(nombres="Otra", apellidos="Persona", correo="otra@correo.co")

    assert nombres(listar_clientes(Filtros(q=texto))) == ["Álvaro Salgado Guzmán"]


def test_busqueda_vacia_no_filtra(crear_cliente):
    crear_cliente()
    crear_cliente()

    assert listar_clientes(Filtros(q="   ")).total == 2


def test_hu008_ca4_combina_estado_ciudad_tipo_y_busqueda(crear_cliente):
    crear_cliente(estado="Cliente", ciudad="Duitama", nombres="Sí")
    crear_cliente(estado="Cliente", ciudad="Tunja")
    crear_cliente(estado="Prospecto", ciudad="Duitama")
    crear_cliente(tipo="Empresa", estado="Cliente", ciudad="Duitama")

    pagina = listar_clientes(Filtros(estado="Cliente", ciudad="duitama", tipo="Persona"))

    assert nombres(pagina) == ["Sí Prueba"]
    assert pagina.conteos == {"todos": 2, "Cliente": 1, "Prospecto": 1, "Inactivo": 0}
    assert listar_clientes(Filtros(estado="Cliente", ciudad="Duitama", q="empresa")).total == 1


def test_hu008_ca5_sin_resultados(crear_cliente):
    crear_cliente()

    pagina = listar_clientes(Filtros(q="nadie se llama así"))

    assert pagina.resultados == []
    assert (pagina.total, pagina.paginas, pagina.total_agencia) == (0, 1, 1)


def test_ciudades_distintas_ordenadas_sin_vacias(crear_cliente):
    crear_cliente(ciudad="Tunja")
    crear_cliente(ciudad="Bogotá")
    crear_cliente(ciudad="bogota")
    crear_cliente(ciudad="")

    assert services.ciudades_registradas() == ["Bogotá", "Tunja"]


def test_hu008_rn3_inactivo_no_es_seleccionable(crear_cliente):
    activo = crear_cliente(estado="Cliente")
    crear_cliente(estado="Inactivo")

    assert list(services.clientes_seleccionables()) == [activo]
    assert listar_clientes(Filtros(seleccionables=True)).total == 1


def test_hu008_rn1_el_conteo_de_polizas_viene_del_punto_de_extension(crear_cliente, monkeypatch):
    from django.db.models import IntegerField, Value

    cliente = crear_cliente()
    monkeypatch.setattr(
        services,
        "anotar_conteo_polizas",
        lambda qs: qs.annotate(polizas=Value(4, output_field=IntegerField())),
    )

    assert listar_clientes(Filtros()).resultados[0].polizas == 4
    assert services.contar_polizas(cliente) == 0


def test_hu008_rn1_sin_consulta_por_fila(crear_cliente, django_assert_max_num_queries):
    for _ in range(10):
        crear_cliente()

    # resultados + contadores + total de la agencia + ciudades: constante, no 1 por fila.
    with django_assert_max_num_queries(4):
        listar_clientes(Filtros())


def test_estados_validos():
    assert Cliente.Estado.values == ["Prospecto", "Cliente", "Inactivo"]


# --- HU-047: filtros múltiples ---------------------------------------------------------------


def test_hu047_varios_estados_tipos_y_ciudades(crear_cliente):
    crear_cliente(estado="Cliente", ciudad="Duitama", nombres="Uno")
    crear_cliente(estado="Prospecto", ciudad="Tunja", nombres="Dos")
    crear_cliente(estado="Inactivo", ciudad="Bogotá", nombres="Tres")
    crear_cliente(tipo="Empresa", estado="Cliente", ciudad="Bogotá", documento="901.333.555-3")

    pagina = listar_clientes(Filtros(estado=["Cliente", "Prospecto"], tipo=["Persona"]))
    assert sorted(nombres(pagina)) == ["Dos Prueba", "Uno Prueba"]
    assert pagina.total == 2
    assert listar_clientes(Filtros(ciudad=["duitama", "BOGOTA"])).total == 3
    assert listar_clientes(Filtros(ciudad_excluir=["Bogotá"])).total == 2
    assert listar_clientes(Filtros(tipo_excluir=["Persona"])).total == 1
    exportables = services.clientes_filtrados(Filtros(estado=["Inactivo", "Prospecto"]))
    assert sorted(c.nombre for c in exportables) == ["Dos Prueba", "Tres Prueba"]


def test_hu047_varios_valores_no_agregan_consultas(crear_cliente):
    from django.db import connection
    from django.test.utils import CaptureQueriesContext

    crear_cliente(estado="Cliente", ciudad="Duitama")

    def consultas(**filtros) -> int:
        with CaptureQueriesContext(connection) as contexto:
            listar_clientes(Filtros(**filtros))
        return len(contexto.captured_queries)

    uno = consultas(tipo="Persona", ciudad="Duitama")
    assert consultas(tipo=["Persona", "Empresa"], ciudad_excluir=["Tunja", "Cali"]) == uno
