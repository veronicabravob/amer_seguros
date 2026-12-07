"""HU-017: vendedores (services de `apps.comisiones.vendedores`, design D1–D6)."""

from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError

from apps.comisiones import vendedores
from apps.comisiones.models import ComisionAnualVendedor, Vendedor
from apps.core.excepciones import ReglaDeNegocio
from apps.core.models import Bitacora
from apps.usuarios.models import Usuario

D = Decimal


@pytest.fixture
def sede(crear_sede):
    return crear_sede("Tunja")


@pytest.fixture
def datos(sede):
    def _datos(**extra):
        return {
            "nombre": "  Álvaro   Rueda Tovar ",
            "tipo_persona": "Natural",
            "tipo_documento": "C.C.",
            "documento": "1.098.100.201",
            "sede_id": sede.pk,
            "pct_comision": D("10"),
            "base_comision": "prima_neta",
            **extra,
        }

    return _datos


# --- CA-1: alta -----------------------------------------------------------------------------


def test_hu017_ca1_crea_vendedor_natural_con_su_esquema(usuario, datos, sede):
    vendedor = vendedores.crear_vendedor(usuario, datos(pct_retencion=D("10")))

    assert vendedor.nombre == "Álvaro Rueda Tovar"
    assert vendedor.sede == sede
    assert vendedor.pct_comision == D("10")
    assert vendedor.get_base_comision_display() == "Prima neta"
    assert vendedor.pct_iva == D("19")
    assert vendedor.activo is True
    assert vendedor.creado_por == usuario
    assert Bitacora.objects.filter(
        entidad="comisiones.Vendedor", accion=Bitacora.Accion.CREAR
    ).exists()


def test_hu017_rn3_la_sede_es_obligatoria_y_debe_existir(usuario, datos):
    with pytest.raises(ValidationError) as error:
        vendedores.crear_vendedor(usuario, datos(sede_id=None))
    assert error.value.message_dict == {"sede_id": [vendedores.MENSAJE_OBLIGATORIO]}

    with pytest.raises(ValidationError) as error:
        vendedores.crear_vendedor(usuario, datos(sede_id=999999))
    assert error.value.message_dict == {"sede_id": [vendedores.MENSAJE_SEDE]}


@pytest.mark.parametrize("campo", ["pct_comision", "pct_iva", "pct_retencion", "pct_retencion_ica"])
@pytest.mark.parametrize("valor", ["-0.01", "100.01"])
def test_hu017_rn1_porcentajes_entre_0_y_100(usuario, datos, campo, valor):
    with pytest.raises(ValidationError) as error:
        vendedores.crear_vendedor(usuario, datos(**{campo: D(valor)}))

    assert campo in error.value.message_dict


@pytest.mark.parametrize("valor", ["0", "100", "33.33"])
def test_hu017_rn1_limites_validos(usuario, datos, valor):
    assert vendedores.crear_vendedor(usuario, datos(pct_comision=D(valor))).pct_comision == D(valor)


def test_hu017_documento_obligatorio(usuario, datos):
    with pytest.raises(ValidationError) as error:
        vendedores.crear_vendedor(usuario, datos(documento="   "))

    assert "documento" in error.value.message_dict


# --- CA-2: documento único ------------------------------------------------------------------


def test_hu017_ca2_documento_repetido_sin_importar_puntos(usuario, datos):
    vendedores.crear_vendedor(usuario, datos())

    with pytest.raises(ReglaDeNegocio) as error:
        vendedores.crear_vendedor(usuario, datos(nombre="Otro", documento="1098100201"))

    assert error.value.codigo == "documento_duplicado"
    assert error.value.campo == "documento"
    assert str(error.value.mensaje) == "Ya existe un vendedor con este documento"


def test_hu017_ca2_editar_conserva_su_propio_documento(usuario, datos):
    vendedor = vendedores.crear_vendedor(usuario, datos())

    editado = vendedores.editar_vendedor(usuario, vendedor.pk, datos(nombre="Álvaro R."))

    assert editado.nombre == "Álvaro R."


# --- CA-3: persona jurídica -----------------------------------------------------------------


def test_hu017_ca3_juridica_valida_nit_y_puede_ser_agencia(usuario, datos):
    vendedor = vendedores.crear_vendedor(
        usuario,
        datos(
            nombre="AMER Consultoría",
            tipo_persona="Jurídica",
            tipo_documento="NIT",
            documento="9019001009",
            es_agencia=True,
        ),
    )

    assert vendedor.documento == "901.900.100-9"
    assert vendedor.es_agencia is True


def test_hu017_ca3_nit_con_digito_errado(usuario, datos):
    with pytest.raises(ValidationError) as error:
        vendedores.crear_vendedor(
            usuario,
            datos(tipo_persona="Jurídica", tipo_documento="NIT", documento="901.900.100-1"),
        )

    assert error.value.message_dict == {
        "documento": ["El dígito de verificación del NIT no es válido"]
    }


def test_hu017_ca3_juridica_exige_nit_y_natural_no_lo_admite(usuario, datos):
    with pytest.raises(ValidationError) as error:
        vendedores.crear_vendedor(usuario, datos(tipo_persona="Jurídica"))
    assert error.value.message_dict == {"tipo_documento": [vendedores.MENSAJE_JURIDICA_NIT]}

    with pytest.raises(ValidationError) as error:
        vendedores.crear_vendedor(usuario, datos(tipo_documento="NIT", documento="9019001009"))
    assert error.value.message_dict == {"tipo_documento": [vendedores.MENSAJE_NATURAL_SIN_NIT]}


def test_hu017_ca3_natural_no_puede_ser_agencia(usuario, datos):
    with pytest.raises(ValidationError) as error:
        vendedores.crear_vendedor(usuario, datos(es_agencia=True))

    assert error.value.message_dict == {"es_agencia": [vendedores.MENSAJE_AGENCIA_JURIDICA]}


# --- CA-4: base de cálculo ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("base", "texto"),
    [
        ("prima_neta", "Prima neta"),
        ("agencia_con_deducciones", "Comisión agencia con deducciones"),
        ("agencia_sin_deducciones", "Comisión agencia sin deducciones"),
    ],
)
def test_hu017_ca4_base_de_calculo(usuario, datos, base, texto):
    vendedor = vendedores.crear_vendedor(usuario, datos(base_comision=base))

    assert vendedor.get_base_comision_display() == texto


# --- CA-5: porcentaje por año (D5) ----------------------------------------------------------


def _anios(*pares):
    return [{"anio": a, "pct": D(p)} for a, p in pares]


def test_hu017_ca5_guarda_y_reemplaza_los_porcentajes_por_anio(usuario, datos):
    vendedor = vendedores.crear_vendedor(
        usuario,
        datos(comisiones_por_anio=True, comisiones_anuales=_anios((1, "12"), (2, "8"))),
    )
    assert [(c.anio, c.pct) for c in vendedor.comisiones_anuales.all()] == [
        (1, D("12")),
        (2, D("8")),
    ]

    editado = vendedores.editar_vendedor(usuario, vendedor.pk, datos(comisiones_por_anio=False))

    assert not editado.comisiones_anuales.exists()


def test_hu017_ca5_con_la_marca_exige_al_menos_un_anio_y_sin_repetir(usuario, datos):
    with pytest.raises(ValidationError) as error:
        vendedores.crear_vendedor(usuario, datos(comisiones_por_anio=True))
    assert error.value.message_dict == {"comisiones_anuales": [vendedores.MENSAJE_SIN_ANIOS]}

    with pytest.raises(ValidationError) as error:
        vendedores.crear_vendedor(
            usuario,
            datos(comisiones_por_anio=True, comisiones_anuales=_anios((1, "5"), (1, "6"))),
        )
    assert error.value.message_dict == {"comisiones_anuales": [vendedores.MENSAJE_ANIO_REPETIDO]}


def test_hu017_ca5_porcentaje_anual_fuera_de_rango(usuario, datos):
    with pytest.raises(ValidationError):
        vendedores.crear_vendedor(
            usuario, datos(comisiones_por_anio=True, comisiones_anuales=_anios((1, "101")))
        )

    assert not Vendedor.objects.exists()


def test_hu017_ca5_pct_para_anio(crear_vendedor):
    vendedor = crear_vendedor(pct_comision=D("10"), comisiones_por_anio=True)
    ComisionAnualVendedor.objects.create(vendedor=vendedor, anio=2, pct=D("12"))
    ComisionAnualVendedor.objects.create(vendedor=vendedor, anio=4, pct=D("6"))

    # Antes del primero definido rige el general; luego, el último definido.
    assert [vendedores.pct_para_anio(vendedor, a) for a in (1, 2, 3, 4, 9)] == [
        D("10"),
        D("12"),
        D("12"),
        D("6"),
        D("6"),
    ]


def test_hu017_ca5_sin_la_marca_rige_el_general(crear_vendedor):
    vendedor = crear_vendedor(pct_comision=D("10"))
    ComisionAnualVendedor.objects.create(vendedor=vendedor, anio=1, pct=D("50"))

    assert vendedores.pct_para_anio(vendedor, 1) == D("10")


def test_comision_anual_str(crear_vendedor):
    anual = ComisionAnualVendedor.objects.create(vendedor=crear_vendedor("V"), anio=1, pct=D("5"))

    assert str(anual) == "V · año 1: 5 %"


# --- CA-6: búsqueda -------------------------------------------------------------------------


@pytest.fixture
def tres(crear_vendedor):
    return (
        crear_vendedor("Álvaro Rueda", documento="1.098.100.201"),
        crear_vendedor("John Gaitán", documento="79.100.206"),
        crear_vendedor("Ana Rivera", documento="52.300.400", activo=False),
    )


@pytest.mark.parametrize(
    ("texto", "esperados"),
    [
        ("alvaro", ["Álvaro Rueda"]),
        ("GAITAN", ["John Gaitán"]),
        ("79100", ["John Gaitán"]),
        ("79.100.2", ["John Gaitán"]),
        ("100", ["Álvaro Rueda", "John Gaitán"]),
        ("", ["Álvaro Rueda", "Ana Rivera", "John Gaitán"]),
        ("zzz", []),
    ],
)
def test_hu017_ca6_busca_por_nombre_o_documento(tres, texto, esperados):
    assert [v.nombre for v in vendedores.listar_vendedores(texto)] == sorted(
        esperados, key=lambda n: n.replace("Á", "A")
    )


def test_hu017_d6_filtra_activos_e_inactivos_y_cuenta(tres):
    assert [v.nombre for v in vendedores.listar_vendedores(activo=False)] == ["Ana Rivera"]
    assert len(vendedores.listar_vendedores(activo=True)) == 2
    assert vendedores.conteos() == {"activos": 2, "inactivos": 1}


# --- D6: estado -----------------------------------------------------------------------------


def test_hu017_d6_desactivar_y_reactivar_deja_evento(usuario, crear_vendedor):
    vendedor = crear_vendedor("V")

    assert vendedores.cambiar_estado(usuario, vendedor.pk, False).activo is False
    assert vendedores.cambiar_estado(usuario, vendedor.pk, False).activo is False  # sin cambio
    assert vendedores.cambiar_estado(usuario, vendedor.pk, True).activo is True
    assert (
        Bitacora.objects.filter(
            entidad="comisiones.Vendedor", accion=Bitacora.Accion.CAMBIAR_ESTADO
        ).count()
        == 2
    )


def test_hu017_editar_deja_los_cambios_en_la_bitacora(usuario, datos):
    vendedor = vendedores.crear_vendedor(usuario, datos())

    vendedores.editar_vendedor(usuario, vendedor.pk, datos(pct_comision=D("12")))

    evento = Bitacora.objects.get(accion=Bitacora.Accion.EDITAR, entidad="comisiones.Vendedor")
    assert evento.datos["cambios"]["pct_comision"] == {"antes": "10.00", "despues": "12"}


# --- D1: cuenta enlazada y asignables ------------------------------------------------------


def test_hu017_d1_enlaza_una_cuenta_una_sola_vez(usuario, usuario_asesor, datos):
    vendedor = vendedores.crear_vendedor(usuario, datos(usuario_id=usuario_asesor.pk))
    assert vendedor.usuario == usuario_asesor
    assert (
        vendedores.editar_vendedor(
            usuario, vendedor.pk, datos(usuario_id=usuario_asesor.pk)
        ).usuario
        == usuario_asesor
    )

    with pytest.raises(ValidationError) as error:
        vendedores.crear_vendedor(
            usuario, datos(documento="123", nombre="Otro", usuario_id=usuario_asesor.pk)
        )
    assert error.value.message_dict == {"usuario_id": [vendedores.MENSAJE_USUARIO]}

    with pytest.raises(ValidationError):
        vendedores.crear_vendedor(usuario, datos(documento="124", usuario_id=999999))


def test_hu017_d1_asignables_y_vendedor_de(usuario, usuario_asesor, crear_vendedor, crear_usuario):
    del_asesor = crear_vendedor(usuario=usuario_asesor)
    externo = crear_vendedor("Agencia Externa")
    crear_vendedor("Inactivo", activo=False)
    cobros = crear_usuario(correo="cobros@amerseguros.com", rol=Usuario.Rol.COBROS)

    assert list(vendedores.asignables(usuario)) == [externo, del_asesor]
    propio = crear_vendedor("Zoe", usuario=usuario)
    assert list(vendedores.asignables(usuario)) == [propio, externo, del_asesor]
    # El asesor comercial (sin `polizas.editar` Todas) sólo el suyo.
    assert list(vendedores.asignables(usuario_asesor)) == [del_asesor]
    # HU-049 D6: Cobros (y el Técnico) editan pólizas con alcance Todas: asignan cualquiera.
    assert list(vendedores.asignables(cobros)) == [externo, del_asesor, propio]
    assert vendedores.vendedor_de(usuario_asesor) == del_asesor
    assert vendedores.vendedor_de(usuario) == propio
    assert vendedores.vendedor_de(cobros) is None


def test_vendedor_str_y_normalizacion(crear_vendedor):
    vendedor = crear_vendedor(
        "  Luis   Pineda ", documento=" 1.002 ", correo=" LUIS@X.CO ", celular=" 300 "
    )

    assert str(vendedor) == "Luis Pineda"
    assert vendedor.nombre_normalizado == "luis pineda"
    assert vendedor.documento_normalizado == "1002"
    assert vendedor.correo == "luis@x.co"
