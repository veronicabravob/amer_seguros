"""URLconf de pruebas: una instancia de Ninja con los mismos manejadores que la real.

Las pruebas la activan con `settings.ROOT_URLCONF = "apps.core.tests.api_de_prueba"`.
Monta además el router de autenticación para que los clientes con sesión funcionen.
"""

from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.db import DataError, IntegrityError
from django.http import Http404
from django.urls import path
from ninja import NinjaAPI, Router, Schema
from ninja.errors import HttpError

from apps.core.permisos import requiere_rol
from apps.usuarios.api import router as auth_router
from apps.usuarios.auth import sesion
from apps.usuarios.models import Usuario
from config.api import registrar_manejadores

api = NinjaAPI(auth=sesion, urls_namespace="api_de_prueba")
registrar_manejadores(api)
api.add_router("/auth", auth_router)

errores = Router(auth=None)
protegido = Router()


@errores.get("/http")
def error_http(request):
    raise HttpError(400, "Petición mal formada")


@errores.get("/http-raro")
def error_http_raro(request):
    raise HttpError(418, "Soy una tetera")


@errores.get("/404")
def error_404(request):
    raise Http404("no está")


@errores.get("/no-existe")
def error_no_existe(request):
    return Usuario.objects.get(pk=-1)


@errores.get("/validacion")
def error_validacion(request):
    raise ValidationError({"nombre": ["El nombre es obligatorio."], "sede": ["Sede inválida."]})


@errores.get("/validacion-general")
def error_validacion_general(request):
    raise ValidationError({"__all__": ["Las fechas no cuadran."]})


@errores.get("/validacion-lista")
def error_validacion_lista(request):
    raise ValidationError("Mensaje suelto")


@errores.get("/integridad")
def error_integridad(request):
    raise IntegrityError("UNIQUE constraint failed: tabla_secreta.columna")


@errores.get("/dato-largo")
def error_dato_largo(request):
    # HU-048: lo que lanza PostgreSQL con un texto más largo que la columna. El valor (aquí un
    # documento sintético) no debe llegar ni a la respuesta ni al log.
    raise DataError('value too long for type character varying(20): "DOC-SINTETICO-99999"')


@errores.post("/dato-largo-real")
def error_dato_largo_real(request):
    # HU-048: escritura real sin validar; en PostgreSQL lanza DataError (en SQLite pasa).
    from apps.sedes.models import Sede

    Sede.objects.bulk_create([Sede(nombre="x" * 200, nombre_normalizado="x" * 200)])
    return {"ok": True}


@errores.get("/desborde")
def error_desborde(request):
    raise OverflowError("Python int too large to convert to SQLite INTEGER")


@errores.get("/decimal")
def error_decimal(request):
    return Decimal("1E+40").quantize(Decimal("0.01")) and Decimal("NaN") < 0


@errores.get("/decimal-explicito")
def error_decimal_explicito(request):
    raise InvalidOperation("[<class 'decimal.InvalidOperation'>]")


@errores.get("/interno")
def error_interno(request):
    raise RuntimeError("se rompió")


class EntradaIn(Schema):
    nombre: str


@protegido.get("/solo-admin")
@requiere_rol(Usuario.Rol.ADMINISTRADOR)
def solo_admin(request):
    return {"ok": True, "quien": request.auth.correo}


@protegido.get("/admin-o-asesor")
@requiere_rol(Usuario.Rol.ADMINISTRADOR, "Asesor comercial")
def admin_o_asesor(request):
    return {"ok": True}


@protegido.post("/solo-admin")
@requiere_rol(Usuario.Rol.ADMINISTRADOR)
def solo_admin_post(request, data: EntradaIn):
    return {"nombre": data.nombre}


api.add_router("/errores", errores)
api.add_router("/protegido", protegido)

urlpatterns = [path("api/", api.urls)]
