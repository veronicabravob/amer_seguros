"""HU-050: riesgos de la póliza colectiva (apps.polizas.riesgos, emisión, pestaña y renovación).

Datos ficticios: placas `TST1xx`, nombres inventados, identificaciones de prueba.
"""

import io
from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test.client import MULTIPART_CONTENT
from openpyxl import load_workbook

from apps.catalogos.models import ComisionRamo
from apps.catalogos.tests.lineas import Linea, linea
from apps.core.excepciones import AccesoNegado, ReglaDeNegocio
from apps.core.models import Bitacora
from apps.polizas import documentos, emision, historial, renovacion, riesgos, services
from apps.polizas.models import ArchivoPoliza, Poliza, RiesgoPoliza
from apps.usuarios.models import Usuario

from .conftest import HOY

pytestmark = pytest.mark.usefixtures("hoy_fijo")

D = Decimal
PDF = b"%PDF-1.4\n% tarjeta ficticia\n%%EOF\n"
URL = "/api/polizas"


def pdf(nombre="tarjeta.pdf"):
    return SimpleUploadedFile(nombre, PDF, content_type="application/pdf")


@pytest.fixture(autouse=True)
def medios(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    return settings.MEDIA_ROOT


@pytest.fixture(autouse=True)
def vendedores_de_cuentas(usuario_admin, usuario_asesor, crear_vendedor, crear_sede):
    crear_vendedor(usuario=usuario_admin, sede=crear_sede("Duitama"))
    crear_vendedor(usuario=usuario_asesor, sede=crear_sede("Tunja"))


@pytest.fixture
def autos(crear_ramo, crear_aseguradora):
    ramo = crear_ramo(Linea.AUTOS, "Flotas")
    aseguradora = crear_aseguradora(pct_iva=D("19"))
    ComisionRamo.objects.create(ramo=ramo, aseguradora=aseguradora, pct=D("10"))
    return ramo, aseguradora


@pytest.fixture
def vida(crear_ramo, autos):
    ramo = crear_ramo(Linea.VIDA, "Vida Grupo", aplica_iva=False)
    ComisionRamo.objects.create(ramo=ramo, aseguradora=autos[1], pct=D("10"))
    return ramo


def riesgo(placa="TST101", prima="500000", **extra):
    base = {
        "fecha_ingreso": HOY,
        "placa": placa,
        "nombre_asegurado": "Empleado Ficticio Uno",
        "numero_identificacion": "1000000001",
        "prima_neta": D(prima),
    }
    return {**base, **extra}


@pytest.fixture
def datos_colectiva(autos, crear_cliente_poliza):
    ramo, aseguradora = autos
    cliente = crear_cliente_poliza()

    def _datos(**extra):
        return {
            "tipo": "Colectiva",
            "numero": "COL-0050-26",
            "cliente_id": cliente.pk,
            "aseguradora_id": aseguradora.pk,
            "ramo_id": ramo.pk,
            "tipo_colectivo": "Empresarial",
            "fecha_inicio": HOY,
            "fecha_fin": HOY + timedelta(days=365),
            "fecha_expedicion": HOY,
            "prima_neta": D("1"),  # lo que envíe la pantalla no cuenta (CA-4)
            "riesgos": [
                riesgo("tst-101", "500000"),
                riesgo("TST 102", "700000", nombre_asegurado="Empleada Ficticia Dos"),
                riesgo("TST103", "300000", numero_identificacion="1000000003"),
            ],
            **extra,
        }

    return _datos


@pytest.fixture
def colectiva(datos_colectiva, usuario_admin):
    return emision.crear_poliza(usuario_admin, datos_colectiva())


# --- RN-1 / RN-2: reglas ---------------------------------------------------------------------


def test_hu050_rn2_normaliza_la_placa():
    assert riesgos.normalizar_placa(" abc-12 3 ") == "ABC123"
    assert riesgos.normalizar_placa("ñandú") == "NANDU"
    assert riesgos.normalizar_placa(None) == ""


def test_hu050_rn1_linea_de_vehiculos_por_nombre_o_por_tarjeta(db):
    assert linea(Linea.AUTOS).riesgos_con_placa is True
    assert linea(Linea.VIDA).riesgos_con_placa is False
    assert linea("Motos y bicicletas").riesgos_con_placa is True
    flota = linea("Flotas empresariales")
    assert flota.riesgos_con_placa is False
    flota.documentos_obligatorios = ["tarjeta_propiedad"]
    assert flota.riesgos_con_placa is True


def test_hu050_rn1_el_ramo_publica_si_lleva_placa(cliente_admin, autos, vida):
    ramos = {r["id"]: r for r in cliente_admin.get("/api/ramos").json()}
    assert ramos[autos[0].pk]["riesgos_con_placa"] is True
    assert ramos[vida.pk]["riesgos_con_placa"] is False


@pytest.mark.parametrize(
    ("cambio", "campo", "mensaje"),
    [
        ({"fecha_ingreso": None}, "fecha_ingreso", riesgos.MENSAJE_OBLIGATORIO),
        ({"fecha_ingreso": HOY - timedelta(days=1)}, "fecha_ingreso", "dentro de la vigencia"),
        ({"placa": ""}, "placa", riesgos.MENSAJE_OBLIGATORIO),
        ({"placa": "AB1"}, "placa", "de 5 a 8"),
        ({"nombre_asegurado": "  "}, "nombre_asegurado", riesgos.MENSAJE_OBLIGATORIO),
        ({"numero_identificacion": ""}, "numero_identificacion", riesgos.MENSAJE_OBLIGATORIO),
        ({"numero_identificacion": "10#20"}, "numero_identificacion", "letras, números"),
        ({"prima_neta": None}, "prima_neta", riesgos.MENSAJE_OBLIGATORIO),
        ({"prima_neta": D("0")}, "prima_neta", riesgos.MENSAJE_PRIMA),
        ({"prima_neta": D("-5")}, "prima_neta", riesgos.MENSAJE_PRIMA),
    ],
)
def test_hu050_ca3_cada_campo_con_su_ruta(cambio, campo, mensaje):
    lista = [riesgo("TST101"), {**riesgo("TST102"), **cambio}]
    with pytest.raises(ValidationError) as error:
        riesgos.validar(lista, HOY, HOY + timedelta(days=30), placa_obligatoria=True)
    assert set(error.value.message_dict) == {f"riesgos[1].{campo}"}
    assert mensaje in error.value.message_dict[f"riesgos[1].{campo}"][0]


def test_hu050_ca3_placa_repetida_en_la_lista():
    lista = [riesgo("TST-101"), riesgo("tst101")]
    with pytest.raises(ValidationError) as error:
        riesgos.validar(lista, HOY, HOY + timedelta(days=30), placa_obligatoria=True)
    assert error.value.message_dict == {
        "riesgos[1].placa": ["La placa TST101 ya está en otro riesgo de la póliza"]
    }


def test_hu050_sin_placa_obligatoria_la_placa_no_se_guarda():
    limpios = riesgos.validar([riesgo("")], HOY, HOY, placa_obligatoria=False)
    assert limpios[0].placa == ""
    limpios = riesgos.validar([riesgo("TST101")], HOY, HOY, placa_obligatoria=False)
    assert limpios[0].placa == ""


# --- CA-1, CA-2, CA-4: emisión ---------------------------------------------------------------


def test_hu050_ca4_la_prima_es_la_suma_de_los_riesgos(colectiva):
    assert colectiva.tipo_colectivo == "Empresarial"
    assert colectiva.prima_neta == D("1500000")
    assert colectiva.numero_asegurados == 3
    assert colectiva.valor_comision == D("150000")
    creados = list(colectiva.riesgos.order_by("id"))
    assert [r.placa for r in creados] == ["TST101", "TST102", "TST103"]
    assert all(r.activo for r in creados)
    assert services.contadores(colectiva)["riesgos"] == 3
    evento = Bitacora.objects.filter(entidad_id=str(colectiva.pk), datos__tipo="riesgo").get()
    assert evento.resumen == "Registró 3 riesgos (prima neta $ 1.500.000)"


def test_hu050_ca2_colectiva_de_vehiculos_sin_riesgos(datos_colectiva, usuario_admin):
    datos = datos_colectiva(riesgos=[], numero_asegurados=None)
    with pytest.raises(ValidationError) as error:
        emision.crear_poliza(usuario_admin, datos)
    assert error.value.message_dict == {"riesgos": [riesgos.MENSAJE_SIN_RIESGOS]}
    assert not Poliza.objects.exists()


def test_hu050_ca2_vida_colectiva_sin_riesgos_sigue_como_antes(
    datos_colectiva, vida, usuario_admin
):
    datos = datos_colectiva(ramo_id=vida.pk, riesgos=[], numero_asegurados=40, prima_neta=D("9"))
    poliza = emision.crear_poliza(usuario_admin, datos)
    assert (poliza.numero_asegurados, poliza.prima_neta) == (40, D("9"))
    assert not poliza.riesgos.exists()


def test_hu050_ca2_vida_colectiva_con_riesgos_sin_placa(datos_colectiva, vida, usuario_admin):
    lista = [riesgo("", "200000"), riesgo("", "250000", numero_identificacion="1000000009")]
    poliza = emision.crear_poliza(usuario_admin, datos_colectiva(ramo_id=vida.pk, riesgos=lista))
    assert (poliza.numero_asegurados, poliza.prima_neta) == (2, D("450000"))
    assert set(poliza.riesgos.values_list("placa", flat=True)) == {""}


def test_hu050_ca3_un_riesgo_invalido_no_deja_nada(datos_colectiva, usuario_admin):
    lista = [riesgo("TST101"), riesgo("TST101", fecha_ingreso=HOY + timedelta(days=400))]
    with pytest.raises(ValidationError) as error:
        emision.crear_poliza(usuario_admin, datos_colectiva(riesgos=lista))
    assert set(error.value.message_dict) == {"riesgos[1].fecha_ingreso", "riesgos[1].placa"}
    assert not Poliza.objects.exists() and not RiesgoPoliza.objects.exists()


def test_hu050_los_riesgos_se_ignoran_fuera_de_la_colectiva(datos_colectiva, usuario_admin):
    datos = datos_colectiva(tipo="Individual", riesgo="Placa TST999", prima_neta=D("800000"))
    poliza = emision.crear_poliza(usuario_admin, datos)
    assert poliza.prima_neta == D("800000")
    assert not poliza.riesgos.exists()


def test_hu050_rn5_la_colectiva_no_exige_la_tarjeta_al_emitir(autos):
    ramo = autos[0]
    ramo.ramo_principal.documentos_obligatorios = ["poliza", "tarjeta_propiedad"]
    ramo.ramo_principal.save()
    tipos = [d["tipo"] for d in documentos.requeridos(ramo, None, None, "Colectiva")]
    assert tipos == ["poliza"]
    assert [d["tipo"] for d in documentos.requeridos(ramo)] == ["poliza", "tarjeta_propiedad"]


def test_hu050_api_emite_con_riesgos_y_responde_422_con_la_ruta(cliente_admin, datos_colectiva):
    datos = datos_colectiva()
    cuerpo = {
        **{k: (v.isoformat() if hasattr(v, "isoformat") else v) for k, v in datos.items()},
        "prima_neta": "1",
        "riesgos": [
            {
                **r,
                "fecha_ingreso": r["fecha_ingreso"].isoformat(),
                "prima_neta": str(r["prima_neta"]),
            }
            for r in datos["riesgos"]
        ],
    }
    malo = {**cuerpo, "riesgos": [*cuerpo["riesgos"], {**cuerpo["riesgos"][0], "placa": ""}]}
    r = cliente_admin.post(URL, malo)
    assert r.status_code == 422
    assert r.json()["campo"] == "riesgos[3].placa"

    r = cliente_admin.post(URL, cuerpo)
    assert r.status_code == 201, r.content
    detalle = r.json()
    assert D(detalle["liquidacion"]["prima_neta"]) == D("1500000")
    assert detalle["contadores"]["riesgos"] == 3

    r = cliente_admin.get(
        f"/api/polizas/documentos-requeridos?ramo={datos['ramo_id']}&tipo=Colectiva"
    )
    assert r.status_code == 200


def test_hu050_ca5_el_borrador_guarda_los_riesgos(cliente_admin):
    datos = {"tipo": "Colectiva", "riesgos": [{"placa": "TST101", "prima_neta": "500000"}] * 300}
    r = cliente_admin.post(f"{URL}/borrador", {"datos": datos, "paso": 2})
    assert r.status_code == 200, r.content
    assert cliente_admin.get(f"{URL}/borrador").json()["datos"]["riesgos"][0]["placa"] == "TST101"


# --- CA-6: listado ----------------------------------------------------------------------------


def test_hu050_ca6_lista_por_estado_y_busqueda(colectiva, usuario_admin):
    uno = colectiva.riesgos.get(placa="TST102")
    riesgos.retirar(usuario_admin, uno.pk, {"fecha_retiro": HOY + timedelta(days=5)})

    activos = riesgos.listar(usuario_admin, colectiva.pk)
    assert activos["con_placa"] is True
    assert [r["placa"] for r in activos["resultados"]] == ["TST101", "TST103"]
    assert activos["conteos"] == {"activos": 2, "retirados": 1, "todos": 3}
    assert activos["total_prima_activos"] == D("800000")
    retirados = riesgos.listar(usuario_admin, colectiva.pk, "retirados")
    assert [r["placa"] for r in retirados["resultados"]] == ["TST102"]
    buscada = riesgos.listar(usuario_admin, colectiva.pk, "todos", "tst-103")
    assert [r["placa"] for r in buscada["resultados"]] == ["TST103"]
    assert buscada["conteos"] == {"activos": 1, "retirados": 0, "todos": 1}
    por_nombre = riesgos.listar(usuario_admin, colectiva.pk, "todos", "ficticia dos")
    assert [r["placa"] for r in por_nombre["resultados"]] == ["TST102"]


def test_hu050_ca6_api_lista_con_polizas_ver(cliente_asesor, colectiva):
    r = cliente_asesor.get(f"{URL}/{colectiva.pk}/riesgos?estado=todos")
    assert r.status_code == 200
    assert r.json()["conteos"]["todos"] == 3
    assert cliente_asesor.get(f"{URL}/{colectiva.pk}/riesgos?estado=otro").status_code == 422


# --- CA-7, CA-9: agregar ------------------------------------------------------------------------


def test_hu050_ca7_agrega_sin_cambiar_la_prima(colectiva, usuario_admin):
    nuevo = riesgos.agregar(usuario_admin, colectiva.pk, riesgo("tst 104", "900000"))

    colectiva.refresh_from_db()
    assert nuevo.placa == "TST104" and nuevo.activo
    assert colectiva.prima_neta == D("1500000")  # CA-9
    assert colectiva.numero_asegurados == 4  # RN-4
    entrada = historial.historial(usuario_admin, colectiva.pk)[0]
    assert entrada["tipo"] == "riesgo" and entrada["etiqueta"] == "Riesgo"
    assert "Ingresó el riesgo de la placa TST104" in entrada["resumen"]


@pytest.mark.parametrize(
    ("cambio", "campo"),
    [
        ({"placa": "TST-101"}, "placa"),
        ({"fecha_ingreso": HOY + timedelta(days=366)}, "fecha_ingreso"),
        ({"prima_neta": D("0")}, "prima_neta"),
    ],
)
def test_hu050_ca7_validaciones_al_agregar(colectiva, usuario_admin, cambio, campo):
    with pytest.raises(ValidationError) as error:
        riesgos.agregar(usuario_admin, colectiva.pk, {**riesgo("TST109"), **cambio})
    assert set(error.value.message_dict) == {campo}


def test_hu050_ca8_una_placa_retirada_puede_volver(colectiva, usuario_admin):
    uno = colectiva.riesgos.get(placa="TST101")
    riesgos.retirar(usuario_admin, uno.pk, {"fecha_retiro": HOY + timedelta(days=1)})
    otra_vez = riesgos.agregar(usuario_admin, colectiva.pk, riesgo("TST101"))
    assert otra_vez.activo
    assert colectiva.riesgos.filter(placa="TST101").count() == 2


def test_hu050_solo_colectivas_vigentes(colectiva, crear_poliza, usuario_admin):
    individual = crear_poliza(asesor=usuario_admin)
    with pytest.raises(ReglaDeNegocio) as error:
        riesgos.agregar(usuario_admin, individual.pk, riesgo())
    assert error.value.codigo == "no_colectiva"
    Poliza.objects.filter(pk=colectiva.pk).update(estado=Poliza.Estado.CANCELADA)
    with pytest.raises(ReglaDeNegocio) as error:
        riesgos.agregar(usuario_admin, colectiva.pk, riesgo("TST108"))
    assert error.value.codigo == "poliza_no_vigente"


# --- CA-8: retirar ------------------------------------------------------------------------------


def test_hu050_ca8_retira_con_fecha_y_observacion(colectiva, usuario_admin):
    uno = colectiva.riesgos.get(placa="TST103")
    retirado = riesgos.retirar(
        usuario_admin,
        uno.pk,
        {"fecha_retiro": HOY + timedelta(days=10), "observacion": " Vendió  el vehículo "},
    )

    colectiva.refresh_from_db()
    assert retirado.estado == RiesgoPoliza.Estado.RETIRADO
    assert retirado.fecha_retiro == HOY + timedelta(days=10)
    assert retirado.observacion_retiro == "Vendió el vehículo"
    assert retirado.retirado_por == usuario_admin and retirado.retirado_en is not None
    assert colectiva.numero_asegurados == 2 and colectiva.prima_neta == D("1500000")
    entrada = historial.historial(usuario_admin, colectiva.pk)[0]
    assert entrada["tipo"] == "riesgo"
    assert entrada["resumen"].endswith(": Vendió el vehículo")
    assert entrada["cambios"] == [{"campo": "estado", "antes": "Activo", "despues": "Retirado"}]
    with pytest.raises(ReglaDeNegocio) as error:
        riesgos.retirar(usuario_admin, uno.pk, {"fecha_retiro": HOY + timedelta(days=11)})
    assert error.value.codigo == "riesgo_retirado"


@pytest.mark.parametrize(
    "fecha",
    [None, HOY - timedelta(days=1), HOY + timedelta(days=366)],
    ids=["vacia", "antes", "fuera"],
)
def test_hu050_ca8_fecha_de_retiro_no_valida(colectiva, usuario_admin, fecha):
    uno = colectiva.riesgos.first()
    with pytest.raises(ValidationError) as error:
        riesgos.retirar(usuario_admin, uno.pk, {"fecha_retiro": fecha})
    assert set(error.value.message_dict) == {"fecha_retiro"}
    uno.refresh_from_db()
    assert uno.activo


# --- RN-6: permisos -----------------------------------------------------------------------------


def test_hu050_rn6_el_asesor_no_mueve_riesgos_de_polizas_ajenas(colectiva, usuario_asesor):
    with pytest.raises(AccesoNegado):
        riesgos.agregar(usuario_asesor, colectiva.pk, riesgo("TST107"))
    with pytest.raises(AccesoNegado):
        riesgos.retirar(usuario_asesor, colectiva.riesgos.first().pk, {"fecha_retiro": HOY})
    with pytest.raises(AccesoNegado):
        riesgos.cargar_tarjeta(usuario_asesor, colectiva.riesgos.first().pk, pdf())


def test_hu050_rn6_endpoints_y_permisos(
    cliente_admin, cliente_asesor, cliente_de, crear_usuario, colectiva
):
    uno = colectiva.riesgos.first()
    cuerpo = {
        "fecha_ingreso": HOY.isoformat(),
        "placa": "TST105",
        "nombre_asegurado": "Empleado Ficticio Cinco",
        "numero_identificacion": "1000000005",
        "prima_neta": "400000",
    }
    assert cliente_asesor.post(f"{URL}/{colectiva.pk}/riesgos", cuerpo).status_code == 403
    assert (
        cliente_asesor.post(f"/api/riesgos/{uno.pk}/retirar", {"fecha_retiro": HOY.isoformat()})
    ).status_code == 403
    # HU-049: el Técnico y Cobros operan pólizas de toda la agencia.
    tecnico = crear_usuario(correo="tecnico@amerseguros.com", rol=Usuario.Rol.TECNICO)
    cobros = crear_usuario(correo="cobros@amerseguros.com", rol=Usuario.Rol.COBROS)
    for usuario, placa in ((tecnico, "TST106"), (cobros, "TST107")):
        r = cliente_de(usuario).post(f"{URL}/{colectiva.pk}/riesgos", {**cuerpo, "placa": placa})
        assert r.status_code == 201, r.content

    r = cliente_admin.post(f"{URL}/{colectiva.pk}/riesgos", cuerpo)
    assert r.status_code == 201, r.content
    assert r.json()["placa"] == "TST105" and r.json()["registrado_por"]
    r = cliente_admin.post(f"{URL}/{colectiva.pk}/riesgos", cuerpo)
    assert (r.status_code, r.json()["campo"]) == (422, "placa")

    r = cliente_admin.post(f"/api/riesgos/{uno.pk}/retirar", {"fecha_retiro": HOY.isoformat()})
    assert r.status_code == 200 and r.json()["estado"] == "Retirado"
    r = cliente_admin.post(f"/api/riesgos/{uno.pk}/retirar", {"fecha_retiro": HOY.isoformat()})
    assert (r.status_code, r.json()["codigo"]) == (409, "riesgo_retirado")
    assert cliente_admin.post("/api/riesgos/999999/retirar", {}).status_code == 404


# --- CA-10: tarjeta -----------------------------------------------------------------------------


def test_hu050_ca10_tarjeta_como_archivo_de_la_poliza(cliente_admin, colectiva):
    uno = colectiva.riesgos.get(placa="TST101")
    url = f"/api/riesgos/{uno.pk}/tarjeta"

    r = cliente_admin.post(
        url, {"archivo": pdf("tarjeta-tst101.pdf")}, content_type=MULTIPART_CONTENT
    )

    assert r.status_code == 201, r.content
    archivo = ArchivoPoliza.objects.get(pk=r.json()["id"])
    assert (archivo.poliza_id, archivo.riesgo_id) == (colectiva.pk, uno.pk)
    assert archivo.tipo_documento == "tarjeta_propiedad"
    en_archivos = cliente_admin.get(f"{URL}/{colectiva.pk}/archivos").json()
    assert [a["nombre"] for a in en_archivos] == ["tarjeta-tst101.pdf"]
    listado = cliente_admin.get(f"{URL}/{colectiva.pk}/riesgos").json()["resultados"]
    assert listado[0]["tarjeta"] == {"id": archivo.pk, "nombre": "tarjeta-tst101.pdf"}
    assert listado[1]["tarjeta"] is None
    malo = SimpleUploadedFile("virus.exe", b"MZ", content_type="application/octet-stream")
    assert (
        cliente_admin.post(url, {"archivo": malo}, content_type=MULTIPART_CONTENT).status_code
        == 422
    )


# --- CA-11: Excel -------------------------------------------------------------------------------


def test_hu050_ca11_excel_con_el_filtro(cliente_admin, colectiva, usuario_admin):
    uno = colectiva.riesgos.get(placa="TST102")
    riesgos.retirar(usuario_admin, uno.pk, {"fecha_retiro": HOY + timedelta(days=3)})
    riesgos.cargar_tarjeta(usuario_admin, colectiva.riesgos.get(placa="TST101").pk, pdf())

    r = cliente_admin.get(f"{URL}/{colectiva.pk}/riesgos/exportar?estado=todos")

    assert r.status_code == 200
    assert r["Content-Disposition"] == 'attachment; filename="riesgos-COL-0050-26.xlsx"'
    assert r["X-Total-Registros"] == "3"
    hoja = load_workbook(io.BytesIO(r.content)).active
    filas = list(hoja.iter_rows(values_only=True))
    assert filas[0] == (
        "Placa",
        "Asegurado",
        "Identificación",
        "Fecha de ingreso",
        "Fecha de retiro",
        "Estado",
        "Prima neta",
        "Tiene tarjeta",
    )
    assert filas[1][0] == "TST101" and filas[1][6] == 500000 and filas[1][7] == "Sí"
    assert filas[2][5] == "Retirado" and filas[2][4] is not None and filas[2][7] == "No"
    activos = cliente_admin.get(f"{URL}/{colectiva.pk}/riesgos/exportar")
    assert activos["X-Total-Registros"] == "2"


# --- CA-12: renovación --------------------------------------------------------------------------


def test_hu050_ca12_renovacion_hereda_los_activos_y_sus_tarjetas(colectiva, usuario_admin):
    Poliza.objects.filter(pk=colectiva.pk).update(
        fecha_inicio=HOY - timedelta(days=355), fecha_fin=HOY + timedelta(days=10)
    )
    RiesgoPoliza.objects.filter(poliza=colectiva).update(fecha_ingreso=HOY - timedelta(days=355))
    colectiva.refresh_from_db()
    con_tarjeta = colectiva.riesgos.get(placa="TST101")
    riesgos.cargar_tarjeta(usuario_admin, con_tarjeta.pk, pdf("tarjeta-101.pdf"))
    riesgos.retirar(usuario_admin, colectiva.riesgos.get(placa="TST103").pk, {"fecha_retiro": HOY})

    propuesta = renovacion.propuesta(usuario_admin, colectiva.pk)
    inicio = propuesta["datos"]["fecha_inicio"]
    assert [r["placa"] for r in propuesta["datos"]["riesgos"]] == ["TST101", "TST102"]
    assert {r["fecha_ingreso"] for r in propuesta["datos"]["riesgos"]} == {inicio}

    datos = {k: v for k, v in propuesta["datos"].items() if k != "cliente_nombre"}
    nueva = renovacion.renovar(
        usuario_admin, colectiva.pk, {**datos, "numero": "COL-0050-27", "fecha_expedicion": HOY}
    )

    assert nueva.prima_neta == D("1200000") and nueva.numero_asegurados == 2
    assert list(nueva.riesgos.values_list("placa", flat=True)) == ["TST101", "TST102"]
    copia = ArchivoPoliza.objects.get(poliza=nueva, tipo_documento="tarjeta_propiedad")
    assert copia.riesgo.placa == "TST101" and copia.nombre == "tarjeta-101.pdf"
