"""Alta de clientes, borradores y reglas de HU-009 (servicios)."""

from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError

from apps.clientes import services
from apps.clientes.models import Cliente
from apps.clientes.services import Filtros
from apps.core.excepciones import ReglaDeNegocio
from apps.core.models import Bitacora

PERSONA = {
    "tipo": "Persona",
    "tipo_documento": "C.C.",
    "documento": "1052333444",
    "nombres": "Marina",
    "apellidos": "Ficticia Prueba",
    "telefono": "+57 311 000 0001",
}

EMPRESA = {
    "tipo": "Empresa",
    "documento": "900.123.456-8",
    "razon_social": "Ficticia Ingeniería SAS",
    "telefono": "+57 608 000 0001",
}


def _errores(error: ValidationError) -> dict:
    return error.value.message_dict


# --- CA-2 / RN-2 ----------------------------------------------------------------------------


def test_hu009_ca2_persona_con_minimos_nace_prospecto(usuario_asesor):
    cliente = services.crear_cliente(usuario_asesor, {**PERSONA, "estado": "Cliente"})

    assert cliente.estado == Cliente.Estado.PROSPECTO
    assert cliente.documento == "1.052.333.444"
    assert cliente.nombre == "Marina Ficticia Prueba"
    assert cliente.creado_por == usuario_asesor
    assert not cliente.es_borrador


def test_hu009_ca2_el_nuevo_queda_primero_entre_los_prospectos(usuario_asesor, crear_cliente):
    crear_cliente(nombres="Anterior")

    cliente = services.crear_cliente(usuario_asesor, PERSONA)

    pagina = services.listar_clientes(Filtros(estado="Prospecto"))
    assert pagina.resultados[0].pk == cliente.pk


def test_hu009_alta_deja_evento_en_la_bitacora(usuario_asesor):
    cliente = services.crear_cliente(usuario_asesor, PERSONA)

    evento = Bitacora.objects.get(entidad="clientes.Cliente", entidad_id=str(cliente.pk))
    assert evento.accion == Bitacora.Accion.CREAR
    assert evento.usuario == usuario_asesor
    assert evento.resumen == "Creó el cliente Marina Ficticia Prueba"


def test_hu009_empresa_usa_nit_y_descarta_campos_de_persona(usuario_asesor):
    cliente = services.crear_cliente(
        usuario_asesor,
        {**EMPRESA, "nombres": "No", "apellidos": "Aplica", "genero": "Otro", "tiene_hijos": True},
    )

    assert cliente.tipo_documento == "NIT"
    assert cliente.documento == "900.123.456-8"
    assert cliente.nombre == "Ficticia Ingeniería SAS"
    assert (cliente.nombres, cliente.apellidos, cliente.genero) == ("", "", "")
    assert cliente.tiene_hijos is False


def test_hu009_ca1_empresa_no_admite_cedula(usuario_asesor):
    with pytest.raises(ValidationError) as error:
        services.crear_cliente(usuario_asesor, {**EMPRESA, "tipo_documento": "C.C."})

    assert "tipo_documento" in _errores(error)


def test_tipo_de_cliente_invalido(usuario_asesor):
    with pytest.raises(ValidationError) as error:
        services.crear_cliente(usuario_asesor, {**PERSONA, "tipo": "Otro"})

    assert "tipo" in _errores(error)


# --- mínimos (design D3) --------------------------------------------------------------------


@pytest.mark.parametrize("campo", ["documento", "nombres", "apellidos", "telefono"])
def test_hu009_persona_sin_un_minimo_no_se_crea(usuario_asesor, campo):
    with pytest.raises(ValidationError) as error:
        services.crear_cliente(usuario_asesor, {**PERSONA, campo: "  "})

    assert _errores(error)[campo] == ["Este campo es obligatorio"]
    assert not Cliente.objects.exists()


def test_hu009_empresa_exige_razon_social_y_telefono(usuario_asesor):
    with pytest.raises(ValidationError) as error:
        services.crear_cliente(usuario_asesor, {"tipo": "Consorcio", "documento": "900.123.456-8"})

    assert set(_errores(error)) == {"razon_social", "telefono"}


# --- CA-3 / RN-1 ----------------------------------------------------------------------------


def test_hu009_ca3_documento_repetido_sin_puntos_responde_regla(usuario_asesor):
    services.crear_cliente(usuario_asesor, PERSONA)

    with pytest.raises(ReglaDeNegocio) as error:
        services.crear_cliente(usuario_asesor, {**PERSONA, "documento": "1.052.333.444"})

    assert error.value.codigo == "documento_duplicado"
    assert error.value.campo == "documento"
    assert Cliente.objects.count() == 1


def test_hu009_mismo_numero_con_otro_tipo_de_documento_es_otro_cliente(usuario_asesor):
    services.crear_cliente(usuario_asesor, PERSONA)

    otro = services.crear_cliente(usuario_asesor, {**PERSONA, "tipo_documento": "C.E."})

    assert otro.documento == "1052333444"


def test_hu009_validar_documento_informa_disponibilidad(usuario_asesor):
    services.crear_cliente(usuario_asesor, PERSONA)

    assert services.validar_documento("C.C.", "1052333444") == {
        "disponible": False,
        "documento": "1.052.333.444",
        "mensaje": "Ya existe un cliente con este documento",
    }
    assert services.validar_documento("C.C.", "79000111")["disponible"] is True
    assert services.validar_documento("C.C.", "12")["mensaje"].startswith("La cédula")
    assert services.validar_documento("RUT", "12")["disponible"] is False


def test_validar_documento_excluye_al_propio_cliente(usuario_asesor):
    cliente = services.crear_cliente(usuario_asesor, PERSONA)

    resultado = services.validar_documento("C.C.", "1052333444", excluir_id=cliente.pk)

    assert resultado["disponible"] is True


# --- CA-4 y RN-4 ----------------------------------------------------------------------------


def test_hu009_ca4_correo_invalido_no_se_guarda(usuario_asesor):
    with pytest.raises(ValidationError) as error:
        services.crear_cliente(usuario_asesor, {**PERSONA, "correo": "sin-arroba"})

    assert "correo" in _errores(error)


@pytest.mark.parametrize("campo", ["ingreso_mensual", "patrimonio"])
def test_hu009_rn4_valores_patrimoniales_no_negativos(usuario_asesor, campo):
    with pytest.raises(ValidationError) as error:
        services.crear_cliente(usuario_asesor, {**PERSONA, campo: Decimal("-1")})

    assert campo in _errores(error)


def test_hu009_rn4_cero_y_vacio_son_validos(usuario_asesor):
    cliente = services.crear_cliente(
        usuario_asesor, {**PERSONA, "ingreso_mensual": Decimal("0"), "patrimonio": ""}
    )

    assert cliente.ingreso_mensual == Decimal("0")
    assert cliente.patrimonio is None


# --- CA-5 / RN-3 ----------------------------------------------------------------------------


def test_hu009_ca5_autorizacion_guarda_fecha_y_usuario(usuario_asesor):
    cliente = services.crear_cliente(usuario_asesor, {**PERSONA, "autoriza_datos": True})

    assert cliente.autoriza_datos is True
    assert cliente.autoriza_datos_por == usuario_asesor
    assert cliente.autoriza_datos_en is not None


def test_hu009_sin_autorizacion_no_hay_fecha_ni_usuario(usuario_asesor):
    cliente = services.crear_cliente(usuario_asesor, PERSONA)

    assert cliente.autoriza_datos is False
    assert cliente.autoriza_datos_en is None
    assert cliente.autoriza_datos_por is None


def test_hu009_quitar_la_autorizacion_limpia_fecha_y_usuario(usuario_asesor):
    borrador = services.crear_cliente(
        usuario_asesor, {"tipo": "Persona", "autoriza_datos": True}, borrador=True
    )

    cliente = services.actualizar_borrador(
        usuario_asesor, borrador.pk, {"autoriza_datos": False}, borrador=True
    )

    assert cliente.autoriza_datos_en is None
    assert cliente.autoriza_datos_por is None


def test_hu009_mantener_la_autorizacion_conserva_la_fecha_original(usuario_asesor, usuario_admin):
    borrador = services.crear_cliente(
        usuario_asesor, {"tipo": "Persona", "autoriza_datos": True}, borrador=True
    )
    fecha = borrador.autoriza_datos_en

    cliente = services.actualizar_borrador(
        usuario_admin, borrador.pk, {"autoriza_datos": True}, borrador=True
    )

    assert cliente.autoriza_datos_en == fecha
    assert cliente.autoriza_datos_por == usuario_asesor


def test_hu009_rn3_sin_autorizacion_no_se_notifica(crear_cliente):
    sin = crear_cliente(autoriza_datos=False, notif_poliza_por_vencer=True)
    con = crear_cliente(autoriza_datos=True, notif_poliza_por_vencer=True, notif_cumpleanos=False)

    assert services.puede_notificar(sin, "notif_poliza_por_vencer") is False
    assert services.puede_notificar(con, "notif_poliza_por_vencer") is True
    assert services.puede_notificar(con, "notif_cumpleanos") is False
    with pytest.raises(ValueError):
        services.puede_notificar(con, "notif_inventada")


# --- RN-2: transición automática ------------------------------------------------------------


def test_hu009_rn2_prospecto_pasa_a_cliente_con_su_primera_poliza(usuario_asesor):
    cliente = services.crear_cliente(usuario_asesor, PERSONA)

    assert services.marcar_cliente_por_poliza_vigente(usuario_asesor, cliente) is True

    cliente.refresh_from_db()
    assert cliente.estado == Cliente.Estado.CLIENTE
    evento = Bitacora.objects.filter(accion=Bitacora.Accion.CAMBIAR_ESTADO).get()
    assert evento.datos == {"cambios": {"estado": {"antes": "Prospecto", "despues": "Cliente"}}}


@pytest.mark.parametrize("estado", ["Cliente", "Inactivo"])
def test_hu009_rn2_no_toca_clientes_ni_inactivos(usuario_asesor, crear_cliente, estado):
    cliente = crear_cliente(estado=estado)

    assert services.marcar_cliente_por_poliza_vigente(usuario_asesor, cliente) is False
    cliente.refresh_from_db()
    assert cliente.estado == estado


# --- CA-6: borradores -----------------------------------------------------------------------


def test_hu009_ca6_borrador_sin_minimos_se_guarda_y_no_se_lista(usuario_asesor, crear_cliente):
    crear_cliente(nombres="Visible")

    borrador = services.crear_cliente(
        usuario_asesor, {"tipo": "Persona", "nombres": "A medias"}, borrador=True
    )

    assert borrador.es_borrador
    pagina = services.listar_clientes(Filtros())
    assert [c.nombres for c in pagina.resultados] == ["Visible"]
    assert pagina.total_agencia == 1
    assert pagina.conteos["todos"] == 1
    assert borrador not in services.clientes_seleccionables()
    assert list(services.listar_borradores()) == [borrador]
    evento = Bitacora.objects.get(entidad_id=str(borrador.pk))
    assert evento.datos == {"borrador": True}


def test_hu009_ca6_borrador_valida_el_formato_de_lo_escrito(usuario_asesor):
    with pytest.raises(ValidationError) as error:
        services.crear_cliente(
            usuario_asesor, {"tipo": "Persona", "documento": "12", "correo": "x"}, borrador=True
        )

    assert "documento" in _errores(error)


def test_hu009_ca6_completar_el_borrador_lo_vuelve_prospecto(usuario_asesor):
    borrador = services.crear_cliente(usuario_asesor, {"tipo": "Persona"}, borrador=True)
    datos = {k: v for k, v in PERSONA.items() if k != "tipo"}

    cliente = services.actualizar_borrador(usuario_asesor, borrador.pk, datos, borrador=False)

    assert cliente.es_borrador is False
    assert cliente.estado == Cliente.Estado.PROSPECTO
    assert services.listar_clientes(Filtros()).total == 1
    assert not services.listar_borradores().exists()
    assert Bitacora.objects.filter(resumen="Creó el cliente Marina Ficticia Prueba").exists()


def test_hu009_ca6_completar_exige_los_minimos(usuario_asesor):
    borrador = services.crear_cliente(usuario_asesor, {"tipo": "Persona"}, borrador=True)

    with pytest.raises(ValidationError):
        services.actualizar_borrador(usuario_asesor, borrador.pk, {}, borrador=False)

    borrador.refresh_from_db()
    assert borrador.es_borrador


def test_hu009_borrador_con_documento_ya_usado_se_rechaza(usuario_asesor):
    services.crear_cliente(usuario_asesor, PERSONA)

    with pytest.raises(ReglaDeNegocio):
        services.crear_cliente(
            usuario_asesor, {"tipo": "Persona", "documento": "1052333444"}, borrador=True
        )


def test_hu009_descartar_borrador(usuario_asesor):
    borrador = services.crear_cliente(usuario_asesor, {"tipo": "Empresa"}, borrador=True)

    services.descartar_borrador(usuario_asesor, borrador.pk)

    assert not Cliente.objects.exists()
    assert Bitacora.objects.filter(accion=Bitacora.Accion.ELIMINAR).count() == 1


def test_un_cliente_registrado_no_es_un_borrador(usuario_asesor):
    cliente = services.crear_cliente(usuario_asesor, PERSONA)

    with pytest.raises(Cliente.DoesNotExist):
        services.obtener_borrador(cliente.pk)
