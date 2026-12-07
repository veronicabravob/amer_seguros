"""Usuario, sesión e intentos de ingreso (HU-001)."""

import re

from django.conf import settings
from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import PermissionsMixin
from django.contrib.auth.password_validation import MinimumLengthValidator
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone

from apps.core.busqueda import normalizar
from apps.core.limites import ajustar_normalizados

# HU-019 D1: identificador visible, en minúsculas, de 3 a 40 caracteres.
PATRON_NOMBRE_USUARIO = r"^[a-z0-9._-]{3,40}$"
MENSAJE_NOMBRE_USUARIO = (
    "Usa de 3 a 40 caracteres: letras sin tildes, números, punto, guion o guion bajo"
)


def normalizar_correo(correo: str) -> str:
    """Un correo siempre se compara en minúsculas y sin espacios sobrantes.

    HU-048: sin pasar de 254 (las columnas `correo_normalizado`): `lower()` puede alargar el
    texto (`İ` → `i̇`).
    """
    return (correo or "").strip().lower()[:254]


def normalizar_nombre_usuario(valor: str) -> str:
    """El nombre de usuario se guarda y se compara en minúsculas y sin espacios."""
    return (valor or "").strip().lower()


def base_nombre_usuario(correo: str) -> str:
    """Propuesta de nombre de usuario a partir de la parte local del correo."""
    local = normalizar_correo(correo).split("@", 1)[0]
    base = re.sub(r"[^a-z0-9._-]", "", local)[:36]
    return base if len(base) >= 3 else f"{base}usr"[:36].ljust(3, "0")


class UsuarioManager(models.Manager):
    """Alta de usuarios con el correo como identificador."""

    use_in_migrations = True

    def nombre_usuario_libre(self, correo: str) -> str:
        """Nombre de usuario derivado del correo que todavía no usa nadie."""
        base = base_nombre_usuario(correo)
        candidato, n = base, 1
        while self.filter(nombre_usuario=candidato).exists():
            n += 1
            candidato = f"{base}{n}"
        return candidato

    def _crear(self, correo, password, **extra):
        correo = normalizar_correo(correo)
        if not correo:
            raise ValueError("El correo es obligatorio.")
        if not extra.get("nombre_usuario"):
            extra["nombre_usuario"] = self.nombre_usuario_libre(correo)
        usuario = self.model(correo=correo, **extra)
        usuario.fijar_password(password)
        usuario.save(using=self._db)
        return usuario

    def create_user(self, correo, password=None, **extra):
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._crear(correo, password, **extra)

    def create_superuser(self, correo, password=None, **extra):
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        extra.setdefault("rol", Usuario.Rol.ADMINISTRADOR)
        extra.setdefault("estado", Usuario.Estado.ACTIVO)
        if extra.get("is_staff") is not True or extra.get("is_superuser") is not True:
            raise ValueError("Un superusuario debe tener is_staff e is_superuser en True.")
        return self._crear(correo, password, **extra)

    def get_by_natural_key(self, correo):
        """Lo usan `createsuperuser` y los backends de autenticación de Django."""
        return self.get(correo=normalizar_correo(correo))

    def por_correo(self, correo):
        """Busca por correo normalizado; devuelve None si no existe."""
        return self.filter(correo=normalizar_correo(correo)).first()


class Usuario(AbstractBaseUser, PermissionsMixin):
    """Persona del equipo de la agencia.

    Se ingresa con el correo; `nombre_usuario` es el identificador visible (HU-019 D1). `rol`
    es texto con opciones fijas (los cuatro perfiles son fijos, HU-020) y `sede` es la relación
    con `apps.sedes.Sede` (HU-019 D4).
    """

    class Rol(models.TextChoices):
        ADMINISTRADOR = "Administrador", "Administrador"
        ASESOR = "Asesor comercial", "Asesor comercial"
        COBROS = "Cobros", "Cobros"
        # HU-049: el antiguo perfil Recepción (migración `0006_rol_tecnico`).
        TECNICO = "Técnico", "Técnico"

    class Estado(models.TextChoices):
        ACTIVO = "Activo", "Activo"
        INACTIVO = "Inactivo", "Inactivo"

    correo = models.EmailField("correo", unique=True, max_length=254)
    nombre_usuario = models.CharField(
        "nombre de usuario",
        max_length=40,
        unique=True,
        validators=[RegexValidator(PATRON_NOMBRE_USUARIO, MENSAJE_NOMBRE_USUARIO)],
    )
    nombre = models.CharField("nombre", max_length=120)
    nombre_normalizado = models.CharField(
        "nombre normalizado", max_length=120, editable=False, blank=True, db_index=True
    )
    telefono = models.CharField("teléfono", max_length=30, blank=True)
    rol = models.CharField("rol", max_length=30, choices=Rol.choices, default=Rol.ASESOR)
    # `null` sólo para cuentas de `createsuperuser` o heredadas sin sede reconocible: la API de
    # gestión siempre la exige (RN-3). PROTECT: una sede con usuarios no se borra (HU-007 CA-4).
    sede = models.ForeignKey(
        "sedes.Sede",
        verbose_name="sede",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="usuarios_asignados",
    )
    estado = models.CharField(
        "estado", max_length=10, choices=Estado.choices, default=Estado.ACTIVO
    )

    is_staff = models.BooleanField("acceso al admin", default=False)
    creado_en = models.DateTimeField("creado en", auto_now_add=True)
    actualizado_en = models.DateTimeField("actualizado en", auto_now=True)

    objects = UsuarioManager()

    USERNAME_FIELD = "correo"
    REQUIRED_FIELDS = ["nombre"]

    class Meta:
        verbose_name = "usuario"
        verbose_name_plural = "usuarios"
        ordering = ["nombre"]

    def __str__(self):
        return f"{self.nombre} <{self.correo}>"

    def _normalizar_campos(self):
        self.correo = normalizar_correo(self.correo)
        self.nombre_usuario = normalizar_nombre_usuario(self.nombre_usuario)
        self.nombre = " ".join((self.nombre or "").split())
        self.telefono = (self.telefono or "").strip()
        self.nombre_normalizado = normalizar(self.nombre)
        ajustar_normalizados(self)

    def clean_fields(self, exclude=None):
        self._normalizar_campos()
        super().clean_fields(exclude=exclude)

    def save(self, *args, **kwargs):
        self._normalizar_campos()
        return super().save(*args, **kwargs)

    @property
    def nombre_sede(self) -> str:
        """Nombre de la sede, o `""` si la cuenta no tiene (lo que entrega `/api/auth/me`)."""
        return self.sede.nombre if self.sede_id else ""

    @property
    def esta_activo(self) -> bool:
        """Estado del dominio (RN de la HU), distinto de `is_active` de Django."""
        return self.estado == self.Estado.ACTIVO

    @property
    def is_active(self) -> bool:
        return self.esta_activo

    @property
    def iniciales(self) -> str:
        partes = [p for p in self.nombre.split() if p]
        return "".join(p[0].upper() for p in partes[:2])

    def fijar_password(self, password: str) -> None:
        """Guarda la contraseña con hash tras validar la longitud mínima (RN-1)."""
        if password is None:
            self.set_unusable_password()
            return
        MinimumLengthValidator(settings.PASSWORD_LONGITUD_MINIMA).validate(password)
        self.set_password(password)

    def clean(self):
        super().clean()
        self._normalizar_campos()
        if not self.nombre.strip():
            raise ValidationError({"nombre": "El nombre es obligatorio."})


class SesionToken(models.Model):
    """Una sesión viva. El `jti` del JWT apunta aquí (design.md D1).

    Existe para lo que el JWT solo no puede: caducar por inactividad (RN-3) y quedar
    invalidada al cerrar sesión (CA-5).
    """

    jti = models.UUIDField("identificador", unique=True, db_index=True)
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="usuario",
        on_delete=models.CASCADE,
        related_name="sesiones",
    )
    creado_en = models.DateTimeField("creado en", auto_now_add=True)
    ultimo_uso = models.DateTimeField("último uso")
    revocado_en = models.DateTimeField("revocado en", null=True, blank=True)
    user_agent = models.CharField("agente", max_length=255, blank=True)

    class Meta:
        verbose_name = "sesión"
        verbose_name_plural = "sesiones"
        ordering = ["-creado_en"]
        indexes = [models.Index(fields=["usuario", "revocado_en"])]

    def __str__(self):
        return f"Sesión {self.jti} de {self.usuario_id}"

    @property
    def esta_revocada(self) -> bool:
        return self.revocado_en is not None


class IntentoIngreso(models.Model):
    """Registro de cada intento de ingreso, para el bloqueo de RN-2.

    El contador es por correo, tal como dice RN-2. La IP se guarda sólo para diagnóstico
    y no interviene en la decisión (design.md D3).
    """

    correo_normalizado = models.EmailField("correo", max_length=254)
    exito = models.BooleanField("éxito", default=False)
    # `default` y no `auto_now_add`: el servicio fija la marca con el mismo `ahora` con el
    # que decide el bloqueo, para que conteo y bloqueo usen exactamente el mismo reloj.
    creado_en = models.DateTimeField("creado en", default=timezone.now)
    ip = models.GenericIPAddressField("IP", null=True, blank=True)

    class Meta:
        verbose_name = "intento de ingreso"
        verbose_name_plural = "intentos de ingreso"
        ordering = ["-creado_en"]
        indexes = [models.Index(fields=["correo_normalizado", "creado_en"])]

    def __str__(self):
        resultado = "éxito" if self.exito else "fallo"
        return f"{self.correo_normalizado} · {resultado}"


class ControlIngreso(models.Model):
    """Una fila por correo: el candado y el estado del bloqueo de RN-2.

    Comprobar el bloqueo, registrar el intento y decidir si bloquear se hace con esta fila
    tomada con `select_for_update` (PostgreSQL) o con la transacción `IMMEDIATE` de SQLite,
    de modo que dos intentos simultáneos del mismo correo no pueden saltarse el límite.

    `bloqueado_desde` es el momento del 5.º fallo: el bloqueo dura desde ahí, no desde el
    primer fallo de la ventana.
    """

    correo_normalizado = models.EmailField("correo", max_length=254, unique=True)
    bloqueado_desde = models.DateTimeField("bloqueado desde", null=True, blank=True)
    actualizado_en = models.DateTimeField("actualizado en", auto_now=True)

    class Meta:
        verbose_name = "control de ingreso"
        verbose_name_plural = "controles de ingreso"

    def __str__(self):
        return self.correo_normalizado

    def bloqueo_vigente(self, ahora) -> bool:
        if self.bloqueado_desde is None:
            return False
        return ahora < self.bloqueado_desde + settings.INGRESO_DURACION_BLOQUEO
