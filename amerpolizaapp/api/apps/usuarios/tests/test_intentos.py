"""Tareas 2.5, 3.3 y 3.4 — bloqueo por intentos (RN-2) y reglas de ingreso."""

import time
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.core.excepciones import AccesoNegado, DemasiadosIntentos, NoAutenticado
from apps.usuarios import services
from apps.usuarios.models import ControlIngreso, IntentoIngreso, Usuario

PASSWORD = "Amer2026*demo"
CORREO = "laura.gomez@amerseguros.com"


def _envejecer(correo, minutos):
    """Mueve hacia atrás los intentos de un correo, para simular el paso del tiempo."""
    IntentoIngreso.objects.filter(correo_normalizado=correo).update(
        creado_en=timezone.now() - timedelta(minutes=minutos)
    )


def _fallar(veces, correo=CORREO, ahora=None):
    """Falla `veces` seguidas. El 5.º fallo ya responde 429 (RN-2), los anteriores 401."""
    for i in range(veces):
        esperada = DemasiadosIntentos if i == 4 else NoAutenticado
        with pytest.raises(esperada):
            services.autenticar(correo, "contrasena-mala", ahora=ahora)


# --- 2.5 registro de intentos -------------------------------------------------


def test_un_ingreso_exitoso_queda_registrado(usuario):
    services.autenticar(CORREO, PASSWORD, ip="127.0.0.1")

    intento = IntentoIngreso.objects.get()
    assert intento.correo_normalizado == CORREO
    assert intento.exito is True
    assert intento.ip == "127.0.0.1"


def test_un_ingreso_fallido_queda_registrado(usuario):
    _fallar(1)

    intento = IntentoIngreso.objects.get()
    assert intento.exito is False


def test_un_correo_inexistente_tambien_queda_registrado(db):
    with pytest.raises(NoAutenticado):
        services.autenticar("nadie@amerseguros.com", PASSWORD)

    assert IntentoIngreso.objects.filter(correo_normalizado="nadie@amerseguros.com").count() == 1


def test_el_correo_del_intento_se_guarda_normalizado(usuario):
    with pytest.raises(NoAutenticado):
        services.autenticar("  LAURA.GOMEZ@AmerSeguros.com ", "mala")

    assert IntentoIngreso.objects.get().correo_normalizado == CORREO


# --- 3.3 conteo y bloqueo (RN-2) ---------------------------------------------


def test_cuatro_fallos_no_bloquean(usuario):
    _fallar(4)

    assert services.contar_intentos_fallidos(CORREO) == 4
    assert services.esta_bloqueado(CORREO) is False


def test_el_quinto_fallo_ya_responde_demasiados_intentos(usuario):
    """RN-2: el intento que completa los cinco fallos recibe el 429, no un 401 más."""
    _fallar(4)

    with pytest.raises(DemasiadosIntentos):
        services.autenticar(CORREO, "contrasena-mala")


def test_cinco_fallos_bloquean(usuario):
    _fallar(5)

    assert services.esta_bloqueado(CORREO) is True
    with pytest.raises(DemasiadosIntentos):
        services.autenticar(CORREO, "otra-mala")


def test_bloqueado_ni_siquiera_entra_con_la_contrasena_correcta(usuario):
    _fallar(5)

    with pytest.raises(DemasiadosIntentos):
        services.autenticar(CORREO, PASSWORD)


def test_el_bloqueo_vence_a_los_dieciseis_minutos(usuario):
    inicio = timezone.now()
    _fallar(5, ahora=inicio)

    usuario_autenticado = services.autenticar(
        CORREO, PASSWORD, ahora=inicio + timedelta(minutes=16)
    )

    assert usuario_autenticado == usuario


def test_a_los_catorce_minutos_sigue_bloqueado(usuario):
    inicio = timezone.now()
    _fallar(5, ahora=inicio)

    with pytest.raises(DemasiadosIntentos):
        services.autenticar(CORREO, PASSWORD, ahora=inicio + timedelta(minutes=14))


def _fallos_repartidos(inicio):
    """Fallos a los 0, 3, 6, 9 y 14 minutos: el bloqueo empieza en el minuto 14."""
    for minuto in (0, 3, 6, 9):
        with pytest.raises(NoAutenticado):
            services.autenticar(CORREO, "mala", ahora=inicio + timedelta(minutes=minuto))
    with pytest.raises(DemasiadosIntentos):
        services.autenticar(CORREO, "mala", ahora=inicio + timedelta(minutes=14))


def test_el_bloqueo_dura_quince_minutos_desde_el_quinto_fallo(usuario):
    """Con fallos repartidos, a los 20 min sigue bloqueado aunque el primero ya salió."""
    inicio = timezone.now()
    _fallos_repartidos(inicio)

    with pytest.raises(DemasiadosIntentos):
        services.autenticar(CORREO, PASSWORD, ahora=inicio + timedelta(minutes=20))
    with pytest.raises(DemasiadosIntentos):
        services.autenticar(CORREO, PASSWORD, ahora=inicio + timedelta(minutes=28, seconds=59))


def test_con_fallos_repartidos_el_bloqueo_vence_a_los_quince_minutos_del_quinto(usuario):
    inicio = timezone.now()
    _fallos_repartidos(inicio)

    autenticado = services.autenticar(CORREO, PASSWORD, ahora=inicio + timedelta(minutes=29))

    assert autenticado == usuario


def test_tras_vencer_el_bloqueo_el_contador_empieza_de_cero(usuario):
    """Los fallos que causaron el bloqueo no vuelven a contar cuando éste vence."""
    inicio = timezone.now()
    _fallar(5, ahora=inicio)
    despues = inicio + timedelta(minutes=15)

    with pytest.raises(NoAutenticado):
        services.autenticar(CORREO, "mala", ahora=despues)

    assert services.contar_intentos_fallidos(CORREO, ahora=despues) == 1


# --- 3.3 bis: atomicidad del bloqueo -----------------------------------------


def test_el_bloqueo_se_guarda_en_una_fila_por_correo(usuario):
    _fallar(5)

    control = ControlIngreso.objects.get(correo_normalizado=CORREO)
    assert control.bloqueado_desde is not None


def test_la_decision_se_toma_bajo_select_for_update(usuario, monkeypatch):
    usos = []
    original = ControlIngreso.objects.select_for_update

    def espia(*args, **kwargs):
        usos.append(True)
        return original(*args, **kwargs)

    monkeypatch.setattr(ControlIngreso.objects, "select_for_update", espia)

    with pytest.raises(NoAutenticado):
        services.autenticar(CORREO, "mala")

    assert usos


def test_un_ingreso_correcto_que_llega_tras_el_bloqueo_se_rechaza(usuario, monkeypatch):
    """Carrera: la contraseña se verificó justo antes de que otro intento bloqueara el correo.

    La decisión final se toma bajo el candado, así que debe ver el bloqueo y responder 429.
    """
    _fallar(4)
    original = Usuario.check_password
    ya_entro = []

    def verifica_y_otro_bloquea(self, raw):
        resultado = original(self, raw)
        if not ya_entro:
            ya_entro.append(True)
            with pytest.raises(DemasiadosIntentos):
                services.autenticar(CORREO, "mala-en-paralelo")
        return resultado

    monkeypatch.setattr(Usuario, "check_password", verifica_y_otro_bloquea)

    with pytest.raises(DemasiadosIntentos):
        services.autenticar(CORREO, PASSWORD)


def test_un_ingreso_exitoso_reinicia_el_contador(usuario):
    _fallar(3)
    services.autenticar(CORREO, PASSWORD)
    time.sleep(0.05)
    _fallar(4)

    assert services.contar_intentos_fallidos(CORREO) == 4
    assert services.esta_bloqueado(CORREO) is False


def test_el_bloqueo_es_por_correo_y_no_toca_a_los_demas(usuario, crear_usuario):
    otro_correo = "carlos.rincon@amerseguros.com"
    crear_usuario(correo=otro_correo, nombre="Carlos Rincón")
    _fallar(5)

    assert services.esta_bloqueado(CORREO) is True
    assert services.esta_bloqueado(otro_correo) is False
    assert services.autenticar(otro_correo, PASSWORD).correo == otro_correo


def test_un_intento_bloqueado_no_alarga_la_ventana(usuario):
    """Insistir mientras está bloqueado no debe reiniciar los 15 minutos."""
    _fallar(5)
    total_tras_el_bloqueo = IntentoIngreso.objects.count()

    for _ in range(3):
        with pytest.raises(DemasiadosIntentos):
            services.autenticar(CORREO, "mas-intentos")

    assert IntentoIngreso.objects.count() == total_tras_el_bloqueo


def test_los_fallos_viejos_salen_de_la_ventana(usuario):
    _fallar(5)
    _envejecer(CORREO, 20)

    assert services.contar_intentos_fallidos(CORREO) == 0


# --- 3.4 orden de las comprobaciones -----------------------------------------


def test_el_mensaje_es_el_mismo_para_correo_inexistente_y_contrasena_mala(usuario):
    with pytest.raises(NoAutenticado) as inexistente:
        services.autenticar("nadie@amerseguros.com", PASSWORD)
    with pytest.raises(NoAutenticado) as contrasena:
        services.autenticar(CORREO, "mala")

    assert inexistente.value.mensaje == contrasena.value.mensaje == services.MENSAJE_CREDENCIALES
    assert inexistente.value.codigo == contrasena.value.codigo == "credenciales_invalidas"


def test_una_cuenta_inactiva_se_rechaza_con_su_propio_mensaje(usuario_inactivo):
    with pytest.raises(AccesoNegado) as exc:
        services.autenticar(usuario_inactivo.correo, PASSWORD)

    assert exc.value.estado == 403
    assert exc.value.codigo == "cuenta_inactiva"
    assert exc.value.mensaje == services.MENSAJE_INACTIVA


def test_la_cuenta_inactiva_no_suma_intentos_fallidos(usuario_inactivo):
    for _ in range(6):
        with pytest.raises(AccesoNegado):
            services.autenticar(usuario_inactivo.correo, PASSWORD)

    assert services.esta_bloqueado(usuario_inactivo.correo) is False


def test_la_cuenta_inactiva_con_contrasena_mala_da_credenciales_invalidas(usuario_inactivo):
    """Primero se comprueban las credenciales: así no se revela que la cuenta existe."""
    with pytest.raises(NoAutenticado) as exc:
        services.autenticar(usuario_inactivo.correo, "mala")

    assert exc.value.codigo == "credenciales_invalidas"


def test_el_bloqueo_manda_sobre_la_cuenta_inactiva(usuario_inactivo):
    _fallar(5, correo=usuario_inactivo.correo)

    with pytest.raises(DemasiadosIntentos):
        services.autenticar(usuario_inactivo.correo, PASSWORD)


def test_el_correo_se_normaliza_al_autenticar(usuario):
    autenticado = services.autenticar("  LAURA.Gomez@AmerSeguros.COM  ", PASSWORD)

    assert autenticado == usuario
