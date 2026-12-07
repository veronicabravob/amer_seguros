"""HU-032: documentos obligatorios por ramo principal (apps.polizas.documentos, design D1–D7).

Datos ficticios. La línea Autos/Vehículos se configura en cada prueba (el fixture `autouse`
`sin_documentos_obligatorios` la deja vacía, ver `conftest.py`).
"""

import json
from datetime import timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client
from django.test.client import MULTIPART_CONTENT, encode_multipart

from apps.catalogos.models import ComisionRamo, RamoPrincipal
from apps.catalogos.tests.lineas import Linea, linea
from apps.clientes.models import ArchivoCliente
from apps.core import adjuntos
from apps.core.models import Bitacora
from apps.polizas import documentos, emision, renovacion, services
from apps.polizas.models import ArchivoPoliza, Poliza
from apps.usuarios.models import Usuario

from .conftest import HOY

pytestmark = pytest.mark.usefixtures("hoy_fijo")

D = Decimal
PDF = b"%PDF-1.4\n% ficticio de prueba\n%%EOF\n"
TRES = ["poliza", "tarjeta_propiedad", "cedula"]
URL = "/api/polizas/con-documentos"


def pdf(nombre="documento.pdf", contenido=PDF):
    return SimpleUploadedFile(nombre, contenido, content_type="application/pdf")


@pytest.fixture(autouse=True)
def medios(settings, tmp_path):
    """Cada prueba escribe en su propia carpeta: así se ve si quedan archivos huérfanos."""
    settings.MEDIA_ROOT = tmp_path / "media"
    return Path(settings.MEDIA_ROOT)


def archivos_en_disco(medios: Path) -> list[Path]:
    return [p for p in medios.rglob("*") if p.is_file()] if medios.exists() else []


@pytest.fixture
def autos(db):
    """La línea Autos/Vehículos con sus tres documentos obligatorios (migración 0008)."""
    linea_autos = linea(Linea.AUTOS)
    linea_autos.documentos_obligatorios = list(TRES)
    linea_autos.save()
    return linea_autos


@pytest.fixture
def admin(usuario_admin, crear_vendedor, crear_sede):
    crear_vendedor(usuario=usuario_admin, sede=crear_sede("Duitama"))
    return usuario_admin


@pytest.fixture
def config(crear_ramo, crear_aseguradora):
    ramo = crear_ramo()  # Autos/Vehículos · Livianos
    aseguradora = crear_aseguradora(pct_iva=D("19"))
    ComisionRamo.objects.create(ramo=ramo, aseguradora=aseguradora, pct=D("15"))
    return ramo, aseguradora


@pytest.fixture
def tomador(crear_cliente_poliza):
    return crear_cliente_poliza(nombre="Tomador Ficticio SAS")


@pytest.fixture
def datos(config, tomador):
    ramo, aseguradora = config

    def _datos(**extra):
        datos = {
            "tipo": "Individual",
            "numero": "AUT-3201-26",
            "cliente_id": tomador.pk,
            "aseguradora_id": aseguradora.pk,
            "ramo_id": ramo.pk,
            "fecha_inicio": HOY,
            "fecha_fin": HOY + timedelta(days=365),
            "riesgo": "Placa FIC-032",
            "prima_neta": D("1000000"),
            **extra,
        }
        # HU-051: obligatoria; por omisión, hoy o el inicio si es anterior.
        datos.setdefault("fecha_expedicion", min(HOY, datos.get("fecha_inicio") or HOY))
        return datos

    return _datos


def cedula_en_ficha(cliente, usuario=None):
    registro = adjuntos.preparar(
        ArchivoCliente(cliente=cliente, tipo_documento=ArchivoCliente.TipoDocumento.CEDULA),
        pdf("cedula-cliente.pdf"),
    )
    registro.creado_por = usuario
    registro.save()
    return registro


def adjuntar(poliza, tipo, nombre="soporte.pdf", **extra):
    registro = adjuntos.preparar(ArchivoPoliza(poliza=poliza, tipo_documento=tipo), pdf(nombre))
    for campo, valor in extra.items():
        setattr(registro, campo, valor)
    registro.save()
    return registro


def todos(**extra):
    base = {t: pdf(f"{t}.pdf") for t in TRES}
    return {**base, **extra}


# --- D2: configuración por línea --------------------------------------------------------------


def test_hu032_d2_la_linea_normaliza_sus_documentos(db):
    nueva = RamoPrincipal(
        nombre="Hogar Ficticio", documentos_obligatorios=["cedula", "poliza", "cedula"]
    )
    nueva.full_clean()
    nueva.save()
    assert nueva.documentos_obligatorios == ["poliza", "cedula"]


@pytest.mark.parametrize("valor", [["otro"], ["pasaporte"], "poliza"])
def test_hu032_d2_rechaza_documentos_fuera_de_la_lista(db, valor):
    nueva = RamoPrincipal(nombre="Hogar Ficticio", documentos_obligatorios=valor)
    with pytest.raises(ValidationError) as error:
        nueva.full_clean()
    assert "documentos_obligatorios" in error.value.message_dict


def test_hu032_configurar_documentos_de_una_linea_por_el_api(cliente_admin, db):
    hogar = linea("Hogar Ficticio")
    r = cliente_admin.put(
        f"/api/parametros/ramos-principales/{hogar.pk}",
        {"nombre": "Hogar Ficticio", "documentos_obligatorios": ["tarjeta_propiedad", "poliza"]},
    )
    assert r.status_code == 200, r.content
    assert r.json()["documentos_obligatorios"] == ["poliza", "tarjeta_propiedad"]
    hogar.refresh_from_db()
    assert hogar.documentos_obligatorios == ["poliza", "tarjeta_propiedad"]
    listado = cliente_admin.get("/api/parametros/ramos-principales?q=hogar").json()
    assert listado[0]["documentos_obligatorios"] == ["poliza", "tarjeta_propiedad"]
    evento = Bitacora.objects.filter(entidad="catalogos.RamoPrincipal").first()
    assert evento.datos["despues"]["documentos_obligatorios"] == ["poliza", "tarjeta_propiedad"]


def test_hu032_tipo_desconocido_en_la_linea_responde_422(cliente_admin, db):
    hogar = linea("Hogar Ficticio")
    r = cliente_admin.put(
        f"/api/parametros/ramos-principales/{hogar.pk}",
        {"nombre": "Hogar Ficticio", "documentos_obligatorios": ["pasaporte"]},
    )
    assert r.status_code == 422
    hogar.refresh_from_db()
    assert hogar.documentos_obligatorios == []


def test_hu032_sin_ramos_gestionar_no_se_configura(cliente_asesor, db):
    hogar = linea("Hogar Ficticio")
    r = cliente_asesor.put(
        f"/api/parametros/ramos-principales/{hogar.pk}",
        {"nombre": "Hogar Ficticio", "documentos_obligatorios": ["poliza"]},
    )
    assert r.status_code == 403


# --- D4: requeridos -------------------------------------------------------------------------


def test_hu032_d4_requeridos_segun_la_linea_y_el_cliente(autos, config, tomador):
    ramo, _ = config
    assert [r["origen"] for r in documentos.requeridos(ramo, tomador)] == ["cargar"] * 3

    cedula_en_ficha(tomador)
    requisitos = documentos.requeridos(ramo, tomador)
    assert requisitos[2] == {"tipo": "cedula", "etiqueta": "Cédula", "origen": "cliente"}


def test_hu032_d4_sin_documentos_en_la_linea(config, tomador):
    ramo, _ = config
    assert documentos.requeridos(ramo, tomador) == []


# --- emisión (servicio) -----------------------------------------------------------------------


def test_hu032_emitir_autos_sin_documentos_responde_422_y_no_crea_nada(autos, admin, datos, medios):
    with pytest.raises(ValidationError) as error:
        emision.crear_poliza(admin, datos())

    assert set(error.value.message_dict) == {
        "documento_poliza",
        "documento_tarjeta_propiedad",
        "documento_cedula",
    }
    assert "Autos/Vehículos" in error.value.message_dict["documento_poliza"][0]
    assert not Poliza.objects.exists()
    assert archivos_en_disco(medios) == []


def test_hu032_emitir_autos_con_documentos_los_deja_en_el_expediente(autos, admin, datos):
    poliza = emision.crear_poliza(admin, datos(), documentos=todos())

    tipos = dict(poliza.archivos.values_list("tipo_documento", "nombre"))
    assert tipos == {
        "poliza": "poliza.pdf",
        "tarjeta_propiedad": "tarjeta_propiedad.pdf",
        "cedula": "cedula.pdf",
    }
    assert all(a.creado_por == admin for a in poliza.archivos.all())
    assert documentos.pendientes(poliza) == []
    resumenes = set(
        Bitacora.objects.filter(entidad="polizas.Poliza", entidad_id=str(poliza.pk)).values_list(
            "resumen", flat=True
        )
    )
    assert "Cargó el archivo tarjeta_propiedad.pdf (Tarjeta de propiedad)" in resumenes


def test_hu032_un_documento_invalido_no_deja_ni_poliza_ni_archivos(autos, admin, datos, medios):
    malos = todos(tarjeta_propiedad=SimpleUploadedFile("tarjeta.exe", b"MZ"))
    with pytest.raises(ValidationError) as error:
        emision.crear_poliza(admin, datos(), documentos=malos)

    assert list(error.value.message_dict) == ["documento_tarjeta_propiedad"]
    assert not Poliza.objects.exists()
    assert archivos_en_disco(medios) == []


def test_hu032_d3_si_falla_despues_de_escribir_borra_los_archivos(
    autos, admin, datos, medios, monkeypatch
):
    original = documentos._evento
    llamadas = {"n": 0}

    def _falla_al_tercero(*args, **kwargs):
        llamadas["n"] += 1
        if llamadas["n"] == 3:
            raise RuntimeError("fallo simulado al registrar el evento")
        return original(*args, **kwargs)

    monkeypatch.setattr(documentos, "_evento", _falla_al_tercero)

    with pytest.raises(RuntimeError):
        emision.crear_poliza(admin, datos(), documentos=todos())

    assert not Poliza.objects.exists()
    assert not ArchivoPoliza.objects.exists()
    assert archivos_en_disco(medios) == []


def test_hu032_cedula_en_la_ficha_cumple_el_requisito(autos, admin, datos, tomador):
    cedula_en_ficha(tomador)
    sin_cedula = {"poliza": pdf("poliza.pdf"), "tarjeta_propiedad": pdf("tarjeta.pdf")}

    poliza = emision.crear_poliza(admin, datos(), documentos=sin_cedula)

    assert sorted(poliza.archivos.values_list("tipo_documento", flat=True)) == [
        "poliza",
        "tarjeta_propiedad",
    ]
    assert documentos.pendientes(poliza) == []
    # D5: la cédula de la ficha no se copia a la póliza ni la cargada se copia al cliente.
    assert tomador.archivos.count() == 1


def test_hu032_una_cedula_eliminada_de_la_ficha_no_cuenta(autos, admin, datos, tomador):
    registro = cedula_en_ficha(tomador)
    adjuntos.marcar_eliminado(registro, admin)
    with pytest.raises(ValidationError) as error:
        emision.crear_poliza(
            admin, datos(), documentos={"poliza": pdf(), "tarjeta_propiedad": pdf()}
        )
    assert list(error.value.message_dict) == ["documento_cedula"]


def test_hu032_linea_sin_documentos_emite_por_json(admin, datos):
    poliza = emision.crear_poliza(admin, datos())
    assert poliza.pk is not None
    assert not poliza.archivos.exists()


# --- emisión (API) ----------------------------------------------------------------------------


def _multipart(datos: dict, **archivos):
    return {"datos": json.dumps(datos, default=str), **archivos}


def test_hu032_post_con_documentos_responde_201(autos, admin, cliente_admin, datos):
    r = cliente_admin.post(
        URL,
        _multipart(
            datos(),
            documento_poliza=pdf("caratula.pdf"),
            documento_tarjeta_propiedad=pdf("tarjeta.pdf"),
            documento_cedula=pdf("cedula.pdf"),
        ),
        content_type=MULTIPART_CONTENT,
    )
    assert r.status_code == 201, r.content
    detalle = r.json()
    assert detalle["contadores"]["archivos"] == 3
    assert detalle["documentos"]["pendientes"] == []
    assert [d["tipo"] for d in detalle["documentos"]["exigidos"]] == TRES
    archivos = cliente_admin.get(f"/api/polizas/{detalle['id']}/archivos").json()
    assert {a["tipo_documento_texto"] for a in archivos} == {
        "Póliza",
        "Tarjeta de propiedad",
        "Cédula",
    }


def test_hu032_post_sin_documentos_responde_422_en_el_documento(
    autos, admin, cliente_admin, datos, medios
):
    r = cliente_admin.post(
        URL,
        _multipart(datos(), documento_poliza=pdf()),
        content_type=MULTIPART_CONTENT,
    )
    assert r.status_code == 422
    cuerpo = r.json()
    assert cuerpo["campo"] in {"documento_tarjeta_propiedad", "documento_cedula"}
    assert set(cuerpo["detalle"]) == {"documento_tarjeta_propiedad", "documento_cedula"}
    assert not Poliza.objects.exists()
    assert archivos_en_disco(medios) == []


def test_hu032_el_endpoint_json_tambien_exige_los_documentos(autos, admin, cliente_admin, datos):
    r = cliente_admin.post("/api/polizas", json.loads(json.dumps(datos(), default=str)))
    assert r.status_code == 422
    assert r.json()["campo"].startswith("documento_")
    assert not Poliza.objects.exists()


@pytest.mark.parametrize("valor", ["{no es json", json.dumps({"tipo": "Otra"})])
def test_hu032_datos_invalidos_responden_422(admin, cliente_admin, valor):
    r = cliente_admin.post(URL, {"datos": valor}, content_type=MULTIPART_CONTENT)
    assert r.status_code == 422
    assert r.json()["codigo"] == "entrada_invalida"


def test_hu032_valida_los_campos_antes_que_los_documentos(autos, admin, cliente_admin, datos):
    r = cliente_admin.post(URL, _multipart(datos(numero="")), content_type=MULTIPART_CONTENT)
    assert r.status_code == 422
    assert r.json()["campo"] == "numero"


def test_hu032_sin_polizas_crear_responde_403(autos, cliente_de, crear_usuario, datos):
    # HU-049: el asesor comercial no emite pólizas.
    asesor = crear_usuario(correo="asesor@amerseguros.com", rol=Usuario.Rol.ASESOR)
    r = cliente_de(asesor).post(URL, _multipart(datos()), content_type=MULTIPART_CONTENT)
    assert r.status_code == 403


def test_hu032_d3_multipart_sin_encabezado_anti_csrf_se_rechaza(cliente_admin, datos):
    otro = Client()
    otro.cookies = cliente_admin.cookies
    r = otro.post(URL, _multipart(datos()))
    assert r.status_code == 403
    assert r.json()["codigo"] == "csrf"


@pytest.mark.parametrize("ruta", ["/api/polizas", "/api/polizas/1/renovar"])
def test_hu032_d3_multipart_solo_en_las_rutas_con_documentos(cliente_admin, ruta):
    r = cliente_admin.post(ruta, {"datos": "{}"}, content_type=MULTIPART_CONTENT)
    assert r.status_code == 403
    assert r.json()["codigo"] == "csrf"


def test_hu032_d3_multipart_con_otro_metodo_se_rechaza(cliente_admin):
    cuerpo = encode_multipart("LIMITE", {"datos": "{}"})
    r = cliente_admin.put(URL, cuerpo, content_type="multipart/form-data; boundary=LIMITE")
    assert r.status_code == 403
    assert r.json()["codigo"] == "csrf"


def test_hu032_endpoint_documentos_requeridos(autos, cliente_admin, config, tomador):
    ramo, _ = config
    r = cliente_admin.get(f"/api/polizas/documentos-requeridos?ramo={ramo.pk}&cliente={tomador.pk}")
    assert r.status_code == 200
    assert r.json() == [
        {"tipo": "poliza", "etiqueta": "Póliza", "origen": "cargar"},
        {"tipo": "tarjeta_propiedad", "etiqueta": "Tarjeta de propiedad", "origen": "cargar"},
        {"tipo": "cedula", "etiqueta": "Cédula", "origen": "cargar"},
    ]
    cedula_en_ficha(tomador)
    r = cliente_admin.get(f"/api/polizas/documentos-requeridos?ramo={ramo.pk}&cliente={tomador.pk}")
    assert r.json()[2]["origen"] == "cliente"
    assert cliente_admin.get("/api/polizas/documentos-requeridos?ramo=999999").status_code == 404


# --- renovación (D5) --------------------------------------------------------------------------


@pytest.fixture
def origen(autos, admin, config, crear_poliza):
    ramo, aseguradora = config
    poliza = crear_poliza(
        inicio=-355,
        fin=10,
        ramo=ramo,
        aseguradora=aseguradora,
        asesor=admin,
        vendedor=admin.vendedor,
        riesgo="Placa FIC-032",
    )
    adjuntar(poliza, "poliza", "poliza-2025.pdf")
    adjuntar(poliza, "tarjeta_propiedad", "tarjeta.pdf")
    adjuntar(poliza, "cedula", "cedula.pdf")
    return poliza


def _datos_renovacion(admin, origen, **extra):
    propuesta = renovacion.propuesta(admin, origen.pk)
    datos = {k: v for k, v in propuesta["datos"].items() if k != "cliente_nombre"}
    expedicion = min(HOY, datos["fecha_inicio"])  # HU-051: obligatoria
    return {**datos, "numero": "REN-3201-27", "fecha_expedicion": expedicion, **extra}


def test_hu032_d5_renovar_copia_tarjeta_y_cedula_y_exige_la_poliza(admin, origen, medios):
    with pytest.raises(ValidationError) as error:
        renovacion.renovar(admin, origen.pk, _datos_renovacion(admin, origen))
    assert list(error.value.message_dict) == ["documento_poliza"]
    assert Poliza.objects.count() == 1
    assert len(archivos_en_disco(medios)) == 3

    nueva = renovacion.renovar(
        admin,
        origen.pk,
        _datos_renovacion(admin, origen),
        documentos={"poliza": pdf("poliza-2026.pdf")},
    )

    archivos = {a.tipo_documento: a for a in nueva.archivos.all()}
    assert set(archivos) == {"poliza", "tarjeta_propiedad", "cedula"}
    assert archivos["poliza"].nombre == "poliza-2026.pdf"
    copia = archivos["tarjeta_propiedad"]
    anterior = origen.archivos.get(tipo_documento="tarjeta_propiedad")
    assert copia.nombre == "tarjeta.pdf" and copia.sha256 == anterior.sha256
    assert copia.archivo.name != anterior.archivo.name
    assert Path(copia.archivo.path).parent.name == str(nueva.pk)
    assert Path(copia.archivo.path).read_bytes() == PDF
    assert documentos.pendientes(nueva) == []
    evento = Bitacora.objects.filter(
        entidad="polizas.Poliza", entidad_id=str(nueva.pk), resumen__startswith="Tomó"
    ).first()
    assert evento.resumen == (
        f"Tomó el archivo tarjeta.pdf (Tarjeta de propiedad) de la póliza {origen.numero}"
    )


def test_hu032_d5_la_cedula_del_cliente_tiene_prioridad_sobre_la_anterior(admin, origen):
    cedula_en_ficha(origen.cliente)
    nueva = renovacion.renovar(
        admin, origen.pk, _datos_renovacion(admin, origen), documentos={"poliza": pdf()}
    )
    assert sorted(nueva.archivos.values_list("tipo_documento", flat=True)) == [
        "poliza",
        "tarjeta_propiedad",
    ]


def test_hu032_d5_si_falla_al_cerrar_la_anterior_no_quedan_copias(
    admin, origen, medios, monkeypatch
):
    def _falla(*args, **kwargs):
        raise RuntimeError("fallo simulado")

    monkeypatch.setattr(renovacion, "registrar_evento", _falla)
    with pytest.raises(RuntimeError):
        renovacion.renovar(
            admin, origen.pk, _datos_renovacion(admin, origen), documentos={"poliza": pdf()}
        )
    assert Poliza.objects.count() == 1
    assert len(archivos_en_disco(medios)) == 3  # sólo los de la póliza anterior


def test_hu032_renovar_con_documentos_por_el_api(admin, origen, cliente_admin):
    datos = _datos_renovacion(admin, origen)
    r = cliente_admin.post(
        f"/api/polizas/{origen.pk}/renovar/con-documentos",
        _multipart(datos, documento_poliza=pdf("poliza-2026.pdf")),
        content_type=MULTIPART_CONTENT,
    )
    assert r.status_code == 201, r.content
    assert r.json()["contadores"]["archivos"] == 3
    r = cliente_admin.get(
        f"/api/polizas/documentos-requeridos?ramo={origen.ramo_id}"
        f"&cliente={origen.cliente_id}&origen={origen.pk}"
    )
    assert [d["origen"] for d in r.json()] == ["cargar", "poliza_anterior", "poliza_anterior"]


def test_hu032_renovar_por_el_api_sin_la_poliza_responde_422(admin, origen, cliente_admin):
    r = cliente_admin.post(
        f"/api/polizas/{origen.pk}/renovar/con-documentos",
        _multipart(_datos_renovacion(admin, origen)),
        content_type=MULTIPART_CONTENT,
    )
    assert r.status_code == 422
    assert r.json()["campo"] == "documento_poliza"


# --- D6: pendientes ---------------------------------------------------------------------------


@pytest.fixture
def anterior(autos, crear_poliza, usuario_admin):
    """Una póliza de autos registrada antes de HU-032, sin archivos."""
    return crear_poliza(asesor=usuario_admin)


def test_hu032_d6_poliza_anterior_muestra_los_pendientes(anterior, usuario_admin):
    detalle = services.detalle(usuario_admin, anterior.pk)
    assert [d["etiqueta"] for d in detalle["documentos"]["pendientes"]] == [
        "Póliza",
        "Tarjeta de propiedad",
        "Cédula",
    ]
    assert detalle["documentos_pendientes"] == detalle["documentos"]["pendientes"]


def test_hu032_d6_cargar_el_que_faltaba_lo_quita_de_pendientes(anterior, usuario_admin):
    from apps.polizas import archivos

    archivos.subir(usuario_admin, anterior.pk, pdf(), tipo_documento="tarjeta_propiedad")
    assert documentos.pendientes(anterior) == ["poliza", "cedula"]

    cedula_en_ficha(anterior.cliente)
    assert documentos.pendientes(anterior) == ["poliza"]

    registro = adjuntar(anterior, "poliza")
    assert documentos.pendientes(anterior) == []

    adjuntos.marcar_eliminado(registro, usuario_admin)
    assert documentos.pendientes(anterior) == ["poliza"]


def test_hu032_d6_cambiar_la_configuracion_se_refleja_al_instante(anterior, autos):
    def releida():
        return Poliza.objects.select_related("ramo__ramo_principal").get(pk=anterior.pk)

    autos.documentos_obligatorios = ["poliza"]
    autos.save()
    assert documentos.pendientes(releida()) == ["poliza"]
    autos.documentos_obligatorios = []
    autos.save()
    assert documentos.pendientes(releida()) == []


def test_hu032_d6_listado_con_marca_y_filtro(
    anterior, crear_poliza, crear_ramo, cliente_admin, usuario_admin
):
    completa = crear_poliza(asesor=usuario_admin, numero="AUT-COMPLETA")
    for tipo in TRES:
        adjuntar(completa, tipo)
    solo_cedula_cliente = crear_poliza(asesor=usuario_admin, numero="AUT-CEDULA-CLIENTE")
    adjuntar(solo_cedula_cliente, "poliza")
    adjuntar(solo_cedula_cliente, "tarjeta_propiedad")
    cedula_en_ficha(solo_cedula_cliente.cliente)
    vida = crear_poliza(asesor=usuario_admin, ramo=crear_ramo(Linea.VIDA, "Vida Grupo"))

    listado = cliente_admin.get("/api/polizas").json()
    por_numero = {f["numero"]: f["documentos_pendientes"] for f in listado["resultados"]}
    assert [d["tipo"] for d in por_numero[anterior.numero]] == TRES
    assert por_numero["AUT-COMPLETA"] == []
    assert por_numero["AUT-CEDULA-CLIENTE"] == []
    assert por_numero[vida.numero] == []

    filtrado = cliente_admin.get("/api/polizas?documentos=pendientes").json()
    assert [f["numero"] for f in filtrado["resultados"]] == [anterior.numero]
    assert filtrado["total"] == 1
    assert cliente_admin.get("/api/polizas?documentos=otra").status_code == 422


def test_hu032_d6_filtro_sin_lineas_con_documentos_no_devuelve_nada(
    crear_poliza, cliente_admin, usuario_admin
):
    crear_poliza(asesor=usuario_admin)
    filtrado = cliente_admin.get("/api/polizas?documentos=pendientes").json()
    assert filtrado["resultados"] == []


def test_hu032_d6_la_cedula_pendiente_por_filtro_considera_la_ficha(
    anterior, cliente_admin, usuario_admin
):
    adjuntar(anterior, "poliza")
    adjuntar(anterior, "tarjeta_propiedad")
    assert cliente_admin.get("/api/polizas?documentos=pendientes").json()["total"] == 1
    cedula_en_ficha(anterior.cliente)
    assert cliente_admin.get("/api/polizas?documentos=pendientes").json()["total"] == 0


# --- D1: tipo de documento en la carga suelta ---------------------------------------------------


def test_hu032_d1_carga_con_tipo_de_documento(anterior, cliente_admin):
    r = cliente_admin.post(
        f"/api/polizas/{anterior.pk}/archivos",
        {"archivo": pdf("tarjeta.pdf"), "tipo_documento": "tarjeta_propiedad"},
        content_type=MULTIPART_CONTENT,
    )
    assert r.status_code == 201, r.content
    assert r.json()["tipo_documento"] == "tarjeta_propiedad"
    assert r.json()["tipo_documento_texto"] == "Tarjeta de propiedad"
    evento = Bitacora.objects.filter(entidad="polizas.Poliza", entidad_id=str(anterior.pk)).first()
    assert evento.datos["tipo_documento"] == "tarjeta_propiedad"


def test_hu032_d1_tipo_desconocido_responde_422(anterior, cliente_admin, medios):
    r = cliente_admin.post(
        f"/api/polizas/{anterior.pk}/archivos",
        {"archivo": pdf(), "tipo_documento": "pasaporte"},
        content_type=MULTIPART_CONTENT,
    )
    assert r.status_code == 422
    assert r.json()["campo"] == "tipo_documento"
    assert not ArchivoPoliza.objects.exists()
    assert archivos_en_disco(medios) == []


def test_hu032_d1_sin_tipo_sigue_igual(anterior, cliente_admin):
    r = cliente_admin.post(
        f"/api/polizas/{anterior.pk}/archivos",
        {"archivo": pdf()},
        content_type=MULTIPART_CONTENT,
    )
    assert r.status_code == 201
    assert r.json()["tipo_documento"] is None
    assert r.json()["tipo_documento_texto"] is None
