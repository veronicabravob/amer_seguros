"""`importar_excel --limpiar`: borra los datos de negocio antes de importar.

Borra clientes, pólizas y todo lo que cuelga de ellas (anexos, archivos, cobros, pagos,
recibos y cuadres de caja, giros, pagos de comisiones, siniestros, avisos al cliente, borradores
de emisión), vendedores, ramos con sus comisiones, ramos
principales (la importación los vuelve a crear desde el origen, HU-005 D13) y aseguradoras, y la
procedencia de importaciones anteriores. **Conserva** las cuentas de usuario,
las sedes (las cuentas dependen de ellas), los catálogos de parámetros (motivos, coberturas,
estados de siniestro) y la bitácora, que es de sólo escritura (HU-030 RN-2).
"""

from django.db import transaction

from apps.catalogos.models import Aseguradora, Ramo, RamoPrincipal
from apps.clientes.models import ArchivoCliente, Cliente
from apps.cobros.models import CuadreCaja, GiroAseguradora, PagoComisionAseguradora, ReciboCaja
from apps.comisiones.models import Vendedor
from apps.notificaciones.models import Notificacion
from apps.polizas.models import ArchivoPoliza, BorradorPoliza, Poliza

from .models import RegistroImportado


def _borrar(queryset) -> int:
    _, por_modelo = queryset.delete()
    return por_modelo.get(queryset.model._meta.label, 0)


def _borrar_archivos(queryset) -> int:
    """Los adjuntos viven en MEDIA_ROOT: el archivo se borra sólo si la transacción se confirma
    (en la simulación se revierte el borrado de las filas y los archivos siguen en su lugar)."""
    borrados = 0
    for adjunto in queryset.iterator():
        if adjunto.archivo:
            almacen, nombre = adjunto.archivo.storage, adjunto.archivo.name
            transaction.on_commit(lambda a=almacen, n=nombre: a.delete(n))
            borrados += 1
    return borrados


def limpiar() -> dict[str, int]:
    """Borra en orden de dependencias. Devuelve los registros borrados por entidad."""
    resultado = {
        "archivos en disco": _borrar_archivos(ArchivoPoliza.objects.all())
        + _borrar_archivos(ArchivoCliente.objects.all()),
        "avisos al cliente": _borrar(Notificacion.objects.all()),
        "borradores de póliza": _borrar(BorradorPoliza.objects.all()),
    }
    # HU-035/HU-036: los giros y los pagos de comisiones protegen las aplicaciones y las cuotas.
    resultado["pagos de comisiones"] = _borrar(PagoComisionAseguradora.objects.all())
    resultado["giros a aseguradoras"] = _borrar(GiroAseguradora.objects.all())
    # Anexos, archivos, gestiones, pagos y siniestros caen en cascada con la póliza.
    resultado["pólizas"] = _borrar(Poliza.objects.all())
    # HU-034: los recibos (ya sin pagos) protegen al cliente y los cuadres a la sede.
    resultado["recibos de caja"] = _borrar(ReciboCaja.objects.all())
    resultado["cuadres de caja"] = _borrar(CuadreCaja.objects.all())
    resultado["clientes"] = _borrar(Cliente.objects.all())
    resultado["vendedores"] = _borrar(Vendedor.objects.all())
    resultado["ramos"] = _borrar(Ramo.objects.all())
    resultado["ramos principales"] = _borrar(RamoPrincipal.objects.all())
    resultado["aseguradoras"] = _borrar(Aseguradora.objects.all())
    resultado["procedencia"] = _borrar(RegistroImportado.objects.all())
    return resultado
