"""Lógica de negocio de la sesión (HU-001).

Los endpoints de `api.py` validan la entrada y llaman aquí; no deciden nada por su cuenta.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import jwt
from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.db import transaction
from django.utils import timezone

from apps.core.excepciones import AccesoNegado, DemasiadosIntentos, NoAutenticado

from .models import ControlIngreso, IntentoIngreso, SesionToken, Usuario, normalizar_correo

ALGORITMO = "HS256"

MENSAJE_CREDENCIALES = "Correo o contraseña incorrectos"
MENSAJE_INACTIVA = "Tu cuenta está inactiva, contacta al administrador"
MENSAJE_BLOQUEO = "Demasiados intentos. Intenta de nuevo en 15 minutos"
MENSAJE_SIN_SESION = "Sesión no válida"

# Hash de descarte: se verifica contra él cuando el correo no existe, para que responder
# "correo inexistente" cueste lo mismo que responder "contraseña incorrecta" y el tiempo
# de respuesta no revele cuál de los dos falló.
_HASH_FICTICIO = make_password("contrasena-que-nadie-usa")


@dataclass
class SesionActiva:
    """Resultado de validar un token en una petición."""

    usuario: Usuario
    sesion: SesionToken
    reemitir: bool = False


# --- Emisión y validación ----------------------------------------------------


def _firmar(usuario_id, jti, ahora: datetime) -> str:
    return jwt.encode(
        {
            "sub": str(usuario_id),
            "jti": str(jti),
            "iat": int(ahora.timestamp()),
            "exp": int((ahora + settings.SESION_INACTIVIDAD).timestamp()),
        },
        settings.SECRET_KEY,
        algorithm=ALGORITMO,
    )


def emitir_token(usuario: Usuario, user_agent: str = "") -> tuple[str, SesionToken]:
    """Emite un JWT y registra su sesión, que es lo que permite revocarlo."""
    ahora = timezone.now()
    jti = uuid.uuid4()
    sesion = SesionToken.objects.create(
        jti=jti,
        usuario=usuario,
        ultimo_uso=ahora,
        user_agent=(user_agent or "")[:255],
    )
    return _firmar(usuario.pk, jti, ahora), sesion


def reemitir_token(sesion: SesionToken, ahora: datetime | None = None) -> str:
    """Renueva la vigencia del JWT de una sesión viva, conservando su `jti`.

    Se llama cada vez que se escribe `ultimo_uso`, así que el `exp` del JWT acompaña a la
    inactividad de RN-3 (`ultimo_uso` + 8 h) y nunca vence antes que la sesión.
    """
    return _firmar(sesion.usuario_id, sesion.jti, ahora or timezone.now())


def validar_token(token: str, ahora: datetime | None = None) -> SesionActiva:
    """Valida firma, vigencia, revocación, estado de la cuenta e inactividad (RN-3, RN-4)."""
    ahora = ahora or timezone.now()

    if not token:
        raise NoAutenticado("sin_sesion", MENSAJE_SIN_SESION)

    try:
        # `exp` se comprueba a mano contra `ahora` para que todo el servicio use un solo reloj.
        datos = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[ALGORITMO],
            options={"require": ["exp", "jti", "sub"], "verify_exp": False},
        )
        expira_en = datetime.fromtimestamp(int(datos["exp"]), tz=UTC)
    except (jwt.PyJWTError, ValueError, TypeError, OverflowError) as exc:
        raise NoAutenticado("sin_sesion", MENSAJE_SIN_SESION) from exc
    if expira_en <= ahora:
        raise NoAutenticado("sin_sesion", MENSAJE_SIN_SESION)

    try:
        jti = uuid.UUID(str(datos.get("jti")))
    except (ValueError, TypeError) as exc:
        raise NoAutenticado("sin_sesion", MENSAJE_SIN_SESION) from exc

    sesion = SesionToken.objects.select_related("usuario", "usuario__sede").filter(jti=jti).first()
    if sesion is None or sesion.esta_revocada:
        raise NoAutenticado("sin_sesion", MENSAJE_SIN_SESION)

    if str(sesion.usuario_id) != str(datos.get("sub")):
        raise NoAutenticado("sin_sesion", MENSAJE_SIN_SESION)

    # La cuenta pudo desactivarse con la sesión abierta.
    if not sesion.usuario.esta_activo:
        raise NoAutenticado("sin_sesion", MENSAJE_SIN_SESION)

    # RN-3: la caducidad se mide sobre la inactividad, no sobre la emisión.
    if ahora - sesion.ultimo_uso > settings.SESION_INACTIVIDAD:
        raise NoAutenticado("sin_sesion", MENSAJE_SIN_SESION)

    # Amortiguación: como mucho un UPDATE por minuto (design.md D1). Cada vez que se
    # escribe `ultimo_uso` se reemite el token, para que su `exp` siga a la inactividad.
    reemitir = False
    if ahora - sesion.ultimo_uso > settings.SESION_AMORTIGUACION_USO:
        sesion.ultimo_uso = ahora
        sesion.save(update_fields=["ultimo_uso"])
        reemitir = True

    # Red de seguridad: un token a punto de vencer se renueva aunque no toque escribir.
    if (expira_en - ahora) < settings.SESION_MARGEN_REEMISION:
        reemitir = True

    return SesionActiva(usuario=sesion.usuario, sesion=sesion, reemitir=reemitir)


def cerrar_sesion(jti) -> None:
    """Invalida una sesión concreta (CA-5). Las demás sesiones del usuario siguen vivas."""
    SesionToken.objects.filter(jti=jti, revocado_en__isnull=True).update(revocado_en=timezone.now())


def cerrar_sesion_por_token(token: str | None) -> None:
    """Revoca la sesión del token si su firma es válida, aunque esté vencido o caducado.

    Para el cierre de sesión idempotente: un token basura o de firma ajena no hace nada.
    """
    if not token:
        return
    try:
        datos = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[ALGORITMO],
            options={"require": ["jti"], "verify_exp": False},
        )
        jti = uuid.UUID(str(datos["jti"]))
    except (jwt.PyJWTError, ValueError, TypeError):
        return
    cerrar_sesion(jti)


def purgar_sesiones(dias: int | None = None) -> int:
    """Borra sesiones revocadas o caducadas hace más de `dias`. Devuelve cuántas borró.

    De paso borra los intentos de ingreso y los controles de bloqueo igual de viejos: RN-2
    sólo mira los últimos 15 minutos, así que no hace falta conservarlos más.
    """
    dias = settings.SESION_RETENCION_DIAS if dias is None else dias
    corte = timezone.now() - timedelta(days=dias)
    borradas, _ = SesionToken.objects.filter(revocado_en__lt=corte).delete()
    caducadas, _ = SesionToken.objects.filter(
        revocado_en__isnull=True, ultimo_uso__lt=corte
    ).delete()
    IntentoIngreso.objects.filter(creado_en__lt=corte).delete()
    ControlIngreso.objects.filter(actualizado_en__lt=corte).delete()
    return borradas + caducadas


# --- Intentos fallidos (RN-2) ------------------------------------------------


def contar_intentos_fallidos(correo: str, ahora: datetime | None = None) -> int:
    """Fallos del correo que cuentan para RN-2.

    Son los de la ventana de 15 minutos posteriores al último ingreso exitoso y al último
    bloqueo: los fallos que causaron un bloqueo ya vencido no vuelven a contar.
    """
    ahora = ahora or timezone.now()
    correo = normalizar_correo(correo)
    intentos = IntentoIngreso.objects.filter(
        correo_normalizado=correo,
        creado_en__gte=ahora - settings.INGRESO_VENTANA_BLOQUEO,
        creado_en__lte=ahora,
    )
    ultimo_exito = intentos.filter(exito=True).order_by("-creado_en").first()
    if ultimo_exito is not None:
        intentos = intentos.filter(creado_en__gt=ultimo_exito.creado_en)
    control = ControlIngreso.objects.filter(correo_normalizado=correo).first()
    if control is not None and control.bloqueado_desde is not None:
        intentos = intentos.filter(creado_en__gt=control.bloqueado_desde)
    return intentos.filter(exito=False).count()


def esta_bloqueado(correo: str, ahora: datetime | None = None) -> bool:
    """El correo tiene un bloqueo vigente: 15 minutos desde el 5.º fallo."""
    ahora = ahora or timezone.now()
    control = ControlIngreso.objects.filter(correo_normalizado=normalizar_correo(correo)).first()
    return control is not None and control.bloqueo_vigente(ahora)


def registrar_intento(
    correo: str, exito: bool, ip: str | None = None, ahora: datetime | None = None
) -> IntentoIngreso:
    return IntentoIngreso.objects.create(
        correo_normalizado=normalizar_correo(correo),
        exito=exito,
        ip=ip or None,
        creado_en=ahora or timezone.now(),
    )


def _tomar_control(correo: str) -> ControlIngreso:
    """Fila de control del correo, bloqueada hasta el final de la transacción.

    En PostgreSQL `select_for_update` bloquea la fila; en SQLite no existe ese candado,
    pero la base se abre con `transaction_mode = IMMEDIATE` (settings), así que la
    transacción toma el candado de escritura al empezar y serializa igual.
    """
    control, _ = ControlIngreso.objects.select_for_update().get_or_create(correo_normalizado=correo)
    return control


# --- Ingreso -----------------------------------------------------------------


def autenticar(
    correo: str, password: str, ip: str | None = None, ahora: datetime | None = None
) -> Usuario:
    """Comprueba bloqueo, credenciales y estado de la cuenta, en ese orden (RN-2).

    La contraseña se verifica fuera del candado (Argon2 es lento a propósito), pero la
    decisión —¿está bloqueado?, registrar el intento, ¿bloquear ahora?— se toma de forma
    atómica sobre la fila de control del correo.
    """
    ahora = ahora or timezone.now()
    correo = normalizar_correo(correo)

    # Atajo sin candado: si ya está bloqueado ni siquiera se mira la contraseña. El intento
    # bloqueado no se registra, para que el bloqueo no se alargue solo con cada reintento.
    if esta_bloqueado(correo, ahora):
        raise DemasiadosIntentos("demasiados_intentos", MENSAJE_BLOQUEO)

    usuario = Usuario.objects.por_correo(correo)
    if usuario is None:
        check_password(password, _HASH_FICTICIO)
        credenciales_ok = False
    else:
        credenciales_ok = usuario.check_password(password)

    # Las excepciones se lanzan fuera del bloque atómico: si se lanzaran dentro, la
    # transacción se desharía y el fallo no quedaría registrado.
    with transaction.atomic():
        control = _tomar_control(correo)
        error = _decidir_bajo_candado(control, correo, usuario, credenciales_ok, ip, ahora)

    if error is not None:
        raise error
    return usuario


def _decidir_bajo_candado(control, correo, usuario, credenciales_ok, ip, ahora):
    """Devuelve la excepción a lanzar, o None si el ingreso procede."""
    # Otro intento simultáneo pudo bloquear el correo mientras se verificaba la contraseña.
    if control.bloqueo_vigente(ahora):
        return DemasiadosIntentos("demasiados_intentos", MENSAJE_BLOQUEO)

    if not credenciales_ok:
        registrar_intento(correo, exito=False, ip=ip, ahora=ahora)
        if contar_intentos_fallidos(correo, ahora) >= settings.INGRESO_MAX_INTENTOS:
            # El 5.º fallo ya responde 429 y el bloqueo cuenta desde este momento.
            control.bloqueado_desde = ahora
            control.save(update_fields=["bloqueado_desde", "actualizado_en"])
            return DemasiadosIntentos("demasiados_intentos", MENSAJE_BLOQUEO)
        return NoAutenticado("credenciales_invalidas", MENSAJE_CREDENCIALES)

    if not usuario.esta_activo:
        # No se registra intento: las credenciales eran correctas, así que esto no es un
        # tanteo de contraseñas y no debe contar para RN-2 ni reiniciar su contador.
        return AccesoNegado("cuenta_inactiva", MENSAJE_INACTIVA)

    registrar_intento(correo, exito=True, ip=ip, ahora=ahora)
    return None
