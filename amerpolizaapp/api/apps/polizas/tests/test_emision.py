"""HU-014: emisión de pólizas (services de `apps.polizas.emision`, design D1–D5)."""

from datetime import date, timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError

from apps.catalogos.models import ComisionRamo
from apps.catalogos.tests.lineas import Linea, linea
from apps.clientes.models import Cliente
from apps.core.excepciones import AccesoNegado, ReglaDeNegocio
from apps.core.models import Bitacora
from apps.polizas import emision
from apps.polizas.models import BorradorPoliza, Poliza
from apps.usuarios.models import Usuario

from .conftest import HOY

pytestmark = pytest.mark.usefixtures("hoy_fijo")

D = Decimal


@pytest.fixture
def admin(crear_usuario, crear_sede, crear_vendedor):
    """La administradora, con su vendedor enlazado (HU-017 D1)."""
    usuario = crear_usuario(sede=crear_sede("Duitama"))
    crear_vendedor(usuario=usuario)
    return usuario


@pytest.fixture
def asesor(crear_usuario, crear_sede, crear_vendedor):
    usuario = crear_usuario(
        correo="asesor.tunja@amerseguros.com",
        nombre="Asesor Tunja",
        rol=Usuario.Rol.ASESOR,
        sede=crear_sede("Tunja"),
    )
    crear_vendedor(usuario=usuario)
    return usuario


@pytest.fixture
def tecnico(crear_usuario, crear_sede, crear_vendedor):
    """HU-049: el Técnico emite pólizas sin ver comisiones."""
    usuario = crear_usuario(
        correo="tecnico.tunja@amerseguros.com",
        nombre="Técnico Tunja",
        rol=Usuario.Rol.TECNICO,
        sede=crear_sede("Tunja"),
    )
    crear_vendedor(usuario=usuario)
    return usuario


@pytest.fixture
def config(crear_ramo, crear_aseguradora):
    ramo = crear_ramo(calcular_iva_gastos=True)
    aseguradora = crear_aseguradora(pct_iva=D("19"), pct_retencion=D("11"))
    ComisionRamo.objects.create(
        ramo=ramo, aseguradora=aseguradora, pct=D("20"), gastos_defecto=D("45000")
    )
    return ramo, aseguradora


@pytest.fixture
def prospecto(crear_cliente_poliza):
    return crear_cliente_poliza(nombre="Prospecto SAS", estado=Cliente.Estado.PROSPECTO)


@pytest.fixture
def datos(config, prospecto):
    ramo, aseguradora = config

    def _datos(**extra):
        datos = {
            "tipo": "Individual",
            "numero": "AUT-0001-26",
            "cliente_id": prospecto.pk,
            "aseguradora_id": aseguradora.pk,
            "ramo_id": ramo.pk,
            "fecha_inicio": HOY,
            "fecha_fin": HOY + timedelta(days=365),
            "riesgo": "Placa ABC-123",
            "prima_neta": D("1000000"),
            "valor_asegurado": D("40000000"),
            **extra,
        }
        # HU-051: obligatoria; por omisión, hoy o el inicio si es anterior.
        datos.setdefault("fecha_expedicion", min(HOY, datos.get("fecha_inicio") or HOY))
        return datos

    return _datos


# --- CA-7: emisión --------------------------------------------------------------------------


def test_hu014_ca7_emite_vigente_con_liquidacion_y_convierte_al_prospecto(admin, datos, prospecto):
    poliza = emision.crear_poliza(admin, datos())

    assert poliza.estado == Poliza.Estado.VIGENTE
    assert poliza.es_renovacion is False
    assert poliza.asesor == admin and poliza.sede == admin.sede
    assert poliza.fecha_expedicion == HOY
    assert poliza.prima_neta == D("1000000")
    assert poliza.total_pagar == D("1000000") + D("45000") + D("190000") + D("8550")
    assert poliza.valor_comision == D("200000")
    assert poliza.comision_neta == D("178000")
    assert poliza.valor_asegurado == D("40000000")
    prospecto.refresh_from_db()
    assert prospecto.estado == Cliente.Estado.CLIENTE
    assert Bitacora.objects.filter(entidad="polizas.Poliza", entidad_id=str(poliza.pk)).exists()


# --- HU-051: fecha de expedición obligatoria ------------------------------------------------


@pytest.mark.parametrize("valor", [None, ""])
def test_hu051_ca2_sin_expedicion_no_emite(admin, datos, valor):
    with pytest.raises(ValidationError) as error:
        emision.crear_poliza(admin, datos(fecha_expedicion=valor))

    assert error.value.message_dict == {
        "fecha_expedicion": ["La fecha de expedición es obligatoria"]
    }
    assert not Poliza.objects.exists()


def test_hu051_ca1_guarda_la_expedicion_capturada_sin_reemplazarla(admin, datos):
    expedicion = HOY - timedelta(days=20)

    poliza = emision.crear_poliza(
        admin, datos(fecha_inicio=HOY - timedelta(days=10), fecha_expedicion=expedicion)
    )

    assert poliza.fecha_expedicion == expedicion


def test_hu051_ca3_expedicion_igual_al_inicio_se_acepta(admin, datos):
    inicio = HOY + timedelta(days=15)

    poliza = emision.crear_poliza(admin, datos(fecha_inicio=inicio, fecha_expedicion=inicio))

    assert poliza.fecha_expedicion == inicio


def test_hu051_ca3_expedicion_con_anio_absurdo_se_rechaza(admin, datos):
    with pytest.raises(ValidationError) as error:
        emision.crear_poliza(admin, datos(fecha_expedicion=date(1800, 1, 1)))

    assert "1900" in error.value.message_dict["fecha_expedicion"][0]


def test_hu014_ca7_emitir_borra_el_borrador(admin, datos):
    emision.guardar_borrador(admin, {"numero": "AUT"}, 2)

    emision.crear_poliza(admin, datos())

    assert not BorradorPoliza.objects.filter(usuario=admin).exists()


def test_hu014_rn4_sin_comisiones_ver_no_ajusta_la_comision(tecnico, datos):
    poliza = emision.crear_poliza(tecnico, datos(pct_comision=D("50")))

    assert poliza.pct_comision == D("20")
    assert poliza.asesor == tecnico and poliza.sede == tecnico.sede


def test_hu014_rn4_la_administradora_ajusta_iva_comision_y_gastos(admin, datos):
    poliza = emision.crear_poliza(
        admin, datos(pct_comision=D("10"), pct_iva=D("5"), gastos_expedicion=D("0"))
    )

    assert (poliza.pct_comision, poliza.pct_iva, poliza.gastos_expedicion) == (
        D("10"),
        D("5"),
        D("0"),
    )


# --- CA-3: campos por tipo ------------------------------------------------------------------


@pytest.fixture
def linea_vida(config):
    """HU-050: en una línea de vehículos la colectiva exige riesgos (y los asegurados salen de
    ellos); estas pruebas de HU-014 usan una de Vida, donde se escriben a mano."""
    ramo, _ = config
    ramo.ramo_principal = linea(Linea.VIDA)
    ramo.save()
    return ramo


@pytest.mark.usefixtures("linea_vida")
def test_hu014_ca3_colectiva_exige_tipo_de_colectivo_y_asegurados(admin, datos):
    with pytest.raises(ValidationError) as error:
        emision.crear_poliza(admin, datos(tipo="Colectiva", riesgo=""))

    assert set(error.value.message_dict) == {"tipo_colectivo", "numero_asegurados"}


@pytest.mark.usefixtures("linea_vida")
def test_hu014_ca3_colectiva_con_cero_asegurados(admin, datos):
    with pytest.raises(ValidationError) as error:
        emision.crear_poliza(
            admin, datos(tipo="Colectiva", tipo_colectivo="Empleados", numero_asegurados=0)
        )

    assert error.value.message_dict == {"numero_asegurados": [emision.MENSAJE_ASEGURADOS]}


@pytest.mark.usefixtures("linea_vida")
def test_hu014_ca3_colectiva_guarda_sus_campos(admin, datos):
    poliza = emision.crear_poliza(
        admin,
        datos(
            tipo="Colectiva",
            riesgo="",
            tipo_colectivo="Empleados",
            numero_asegurados=45,
            criterio_agrupacion="Por ramo",
        ),
    )

    assert (poliza.tipo_colectivo, poliza.numero_asegurados) == ("Empleados", 45)
    assert poliza.criterio_agrupacion == ""


def test_hu014_ca3_agrupadora_exige_criterio_y_guarda_sus_campos(admin, datos):
    with pytest.raises(ValidationError) as error:
        emision.crear_poliza(admin, datos(tipo="Agrupadora"))
    assert set(error.value.message_dict) == {"criterio_agrupacion"}

    poliza = emision.crear_poliza(
        admin,
        datos(
            tipo="Agrupadora",
            criterio_agrupacion="Por cliente",
            polizas_a_agrupar=6,
            tipo_colectivo="Empleados",
        ),
    )
    assert (poliza.criterio_agrupacion, poliza.polizas_a_agrupar) == ("Por cliente", 6)
    assert poliza.tipo_colectivo == "" and poliza.numero_asegurados is None


def test_hu014_ca3_individual_exige_riesgo(admin, datos):
    with pytest.raises(ValidationError) as error:
        emision.crear_poliza(admin, datos(riesgo="  "))

    assert error.value.message_dict == {"riesgo": [emision.MENSAJE_OBLIGATORIO]}


# --- CA-2: obligatorios ---------------------------------------------------------------------


def test_hu014_ca2_sin_numero_cliente_aseguradora_ni_ramo(admin):
    with pytest.raises(ValidationError) as error:
        emision.crear_poliza(admin, {"tipo": "Individual", "riesgo": "x"})

    assert set(error.value.message_dict) == {
        "numero",
        "cliente_id",
        "aseguradora_id",
        "ramo_id",
        "fecha_inicio",
        "fecha_fin",
        "prima_neta",
        "fecha_expedicion",  # HU-051
    }


# --- CA-4: vigencia -------------------------------------------------------------------------


@pytest.mark.parametrize("dias", [0, -1])
def test_hu014_ca4_fin_anterior_o_igual_al_inicio(admin, datos, dias):
    with pytest.raises(ValidationError) as error:
        emision.crear_poliza(admin, datos(fecha_fin=HOY + timedelta(days=dias)))

    assert error.value.message_dict["fecha_fin"] == ["La fecha de fin debe ser posterior al inicio"]
    assert not Poliza.objects.exists()


def test_hu014_rn2_vigencia_minima_de_un_dia(admin, datos):
    assert emision.crear_poliza(admin, datos(fecha_fin=HOY + timedelta(days=1))).pk


def test_hu051_expedicion_posterior_al_inicio_se_acepta(admin, datos):
    """HU-051 (ajuste 06-dic, reemplaza HU-014 RN-2): inicia el 30-nov y se expide el 5-dic."""
    inicio = HOY - timedelta(days=5)
    poliza = emision.crear_poliza(
        admin,
        datos(fecha_inicio=inicio, fecha_expedicion=HOY, fecha_fin=inicio + timedelta(days=365)),
    )

    assert (poliza.fecha_inicio, poliza.fecha_expedicion) == (inicio, HOY)


# --- CA-5: número único ---------------------------------------------------------------------


def test_hu014_ca5_numero_repetido_en_la_misma_aseguradora(admin, datos):
    emision.crear_poliza(admin, datos())

    with pytest.raises(ReglaDeNegocio) as error:
        emision.crear_poliza(admin, datos(numero=" aut-0001-26 "))

    assert (error.value.codigo, error.value.campo) == ("numero_duplicado", "numero")
    assert Poliza.objects.count() == 1


def test_hu044_el_mismo_numero_en_la_misma_aseguradora_se_rechaza(admin, datos, config, prospecto):
    _, aseguradora = config
    emision.crear_poliza(admin, datos())

    with pytest.raises(ReglaDeNegocio) as error:
        emision.crear_poliza(admin, datos(numero=" aut-0001-26 "))

    assert (error.value.codigo, error.value.campo) == ("numero_duplicado", "numero")
    assert str(error.value.mensaje) == (
        f"Ya existe la póliza Nº AUT-0001-26 ({aseguradora.nombre}, {prospecto.nombre})"
    )
    assert Poliza.objects.count() == 1


def test_hu044_el_mismo_numero_en_otra_aseguradora_se_permite(
    admin, datos, config, crear_aseguradora
):
    ramo, _ = config
    otra = crear_aseguradora(nombre="Otra")
    ComisionRamo.objects.create(ramo=ramo, aseguradora=otra, pct=D("10"))
    emision.crear_poliza(admin, datos())

    assert emision.crear_poliza(admin, datos(aseguradora_id=otra.pk, numero="aut-0001-26")).pk
    assert Poliza.objects.count() == 2


def test_validar_numero(admin, datos, config, crear_aseguradora, prospecto):
    _, aseguradora = config
    assert emision.validar_numero("AUT-0001-26", aseguradora.pk) == {
        "disponible": True,
        "mensaje": "",
        "poliza": None,
        "misma_aseguradora": False,
    }
    poliza = emision.crear_poliza(admin, datos())
    ref = {
        "id": poliza.pk,
        "numero": "AUT-0001-26",
        "aseguradora": aseguradora.nombre,
        "cliente": prospecto.nombre,
    }

    # Misma aseguradora: bloquea.
    assert emision.validar_numero("aut-0001-26", aseguradora.pk) == {
        "disponible": False,
        "mensaje": f"Ya existe la póliza Nº AUT-0001-26 ({aseguradora.nombre}, {prospecto.nombre})",
        "poliza": ref,
        "misma_aseguradora": True,
    }
    # Otra aseguradora: sólo advierte.
    otra = emision.validar_numero("aut-0001-26", crear_aseguradora(nombre="Otra").pk)
    assert (otra["disponible"], otra["misma_aseguradora"], otra["poliza"]) == (True, False, ref)
    assert "en otra aseguradora" in otra["mensaje"]
    # Sin aseguradora: avisa sin bloquear.
    sin = emision.validar_numero("aut-0001-26")
    assert (sin["disponible"], sin["poliza"]) == (True, ref)
    assert "si es de la misma aseguradora" in sin["mensaje"]
    assert emision.validar_numero(" ", aseguradora.pk) == {
        "disponible": False,
        "mensaje": emision.MENSAJE_OBLIGATORIO,
        "poliza": None,
        "misma_aseguradora": False,
    }


def test_hu044_observaciones_al_emitir(admin, datos):
    poliza = emision.crear_poliza(admin, datos(observaciones="  Entregar original en sede  "))

    assert poliza.observaciones == "Entregar original en sede"


# --- RN-3: referencias ----------------------------------------------------------------------


def test_hu014_rn3_cliente_inactivo_o_borrador(admin, datos, crear_cliente_poliza):
    inactivo = crear_cliente_poliza(estado=Cliente.Estado.INACTIVO)
    borrador = crear_cliente_poliza(es_borrador=True)

    for cliente in (inactivo, borrador):
        with pytest.raises(ValidationError) as error:
            emision.crear_poliza(admin, datos(cliente_id=cliente.pk))
        assert error.value.message_dict == {"cliente_id": [emision.MENSAJE_CLIENTE]}


def test_hu014_aseguradora_y_ramo_inactivos(admin, datos, config):
    ramo, aseguradora = config
    aseguradora.activa = False
    aseguradora.save()
    ramo.activo = False
    ramo.save()

    with pytest.raises(ValidationError) as error:
        emision.crear_poliza(admin, datos())

    assert set(error.value.message_dict) == {"aseguradora_id", "ramo_id"}


def test_hu014_ramo_no_asociado_a_la_aseguradora(admin, datos, crear_ramo):
    otro = crear_ramo(subramo="Sin asociar")

    with pytest.raises(ValidationError) as error:
        emision.crear_poliza(admin, datos(ramo_id=otro.pk))

    assert error.value.message_dict == {"ramo_id": [emision.MENSAJE_RAMO_SIN_ASEGURADORA]}


def test_hu017_rn2_vendedor_inactivo_o_inexistente_no_se_asigna(admin, datos, crear_vendedor):
    inactivo = crear_vendedor("Ex Vendedor", activo=False)

    for vendedor_id in (inactivo.pk, 999999):
        with pytest.raises(ValidationError) as error:
            emision.crear_poliza(admin, datos(vendedor_id=vendedor_id))
        assert error.value.message_dict == {"vendedor_id": [emision.MENSAJE_VENDEDOR]}


def test_hu017_d1_la_administradora_asigna_el_vendedor_de_otro_asesor(admin, asesor, datos):
    poliza = emision.crear_poliza(admin, datos(vendedor_id=asesor.vendedor.pk))

    assert poliza.vendedor == asesor.vendedor
    assert poliza.asesor == asesor and poliza.sede == asesor.sede


def test_hu017_d1_vendedor_sin_cuenta_deja_como_duena_a_quien_emite(
    admin, datos, crear_vendedor, crear_sede
):
    agencia = crear_vendedor("Agencia Externa", sede=crear_sede("Sogamoso"))

    poliza = emision.crear_poliza(admin, datos(vendedor_id=agencia.pk))

    assert poliza.vendedor == agencia
    assert poliza.asesor == admin and poliza.sede == agencia.sede


def test_hu017_d1_el_asesor_no_asigna_otro_vendedor(asesor, admin, datos):
    with pytest.raises(ValidationError) as error:
        emision.crear_poliza(asesor, datos(vendedor_id=admin.vendedor.pk))

    assert error.value.message_dict == {"vendedor_id": [emision.MENSAJE_VENDEDOR]}
    assert not Poliza.objects.exists()


def test_hu017_d1_cuenta_sin_vendedor_no_emite_sin_elegir_uno(datos, crear_usuario, crear_sede):
    sin_vendedor = crear_usuario(correo="nuevo@amerseguros.com", sede=crear_sede("Duitama"))

    with pytest.raises(ValidationError) as error:
        emision.crear_poliza(sin_vendedor, datos())

    assert error.value.message_dict == {"vendedor_id": [emision.MENSAJE_VENDEDOR]}


def test_hu017_d1_el_asesor_dueno_debe_poder_editar(asesor, datos, crear_vendedor, monkeypatch):
    # Red de seguridad: si la cuenta dueña no fuera quien emite, `exigir_edicion` lo frena.
    ajeno = crear_vendedor("Ajeno")
    monkeypatch.setattr(emision, "_vendedor", lambda datos, usuario: ajeno)
    monkeypatch.setattr(emision, "cuenta_duena", lambda vendedor, usuario: None)

    with pytest.raises(AccesoNegado):
        emision.crear_poliza(asesor, datos())

    assert not Poliza.objects.exists()


def test_hu014_prima_cero_se_reporta_en_prima_neta(admin, datos):
    with pytest.raises(ValidationError) as error:
        emision.crear_poliza(admin, datos(prima_neta=D("0")))

    assert error.value.message_dict == {"prima_neta": ["La prima debe ser mayor que cero"]}


def test_hu014_otro_error_de_liquidacion_conserva_su_campo(admin, datos):
    with pytest.raises(ValidationError) as error:
        emision.crear_poliza(admin, datos(gastos_expedicion=D("-1")))

    assert "gastos_expedicion" in error.value.message_dict


# --- vendedores asignables (HU-017 D1) ------------------------------------------------------


def test_hu017_vendedores_asignables(admin, asesor, crear_vendedor):
    externo = crear_vendedor("Agencia Externa")
    crear_vendedor("Ex Vendedor", activo=False)

    # El de la propia cuenta primero (lo propone el asistente); luego por nombre.
    assert list(emision.vendedores_asignables(admin)) == [
        admin.vendedor,
        externo,
        asesor.vendedor,
    ]
    assert list(emision.vendedores_asignables(asesor)) == [asesor.vendedor]


# --- borrador (CA-8) ------------------------------------------------------------------------


def test_hu014_ca8_borrador_privado_uno_por_usuario(admin, asesor):
    emision.guardar_borrador(admin, {"numero": "A"}, 1)
    emision.guardar_borrador(admin, {"numero": "B"}, 3)
    emision.guardar_borrador(asesor, {"numero": "C"}, 2)

    borrador = emision.obtener_borrador(admin)
    assert (borrador.datos, borrador.paso) == ({"numero": "B"}, 3)
    assert str(borrador) == f"Borrador de {admin}"
    assert BorradorPoliza.objects.count() == 2
    emision.descartar_borrador(admin)
    with pytest.raises(BorradorPoliza.DoesNotExist):
        emision.obtener_borrador(admin)
    assert emision.obtener_borrador(asesor).datos == {"numero": "C"}
