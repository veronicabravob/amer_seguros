"""Semilla de sedes: las tres oficinas del prototipo (`app/src/data/mockData.ts`).

Datos ya anonimizados (direcciones y teléfonos ficticios, ver `docs/DATOS.md`). La sede que el
prototipo llama "Principal" se registra con el nombre de su ciudad, **Duitama**, porque es el
texto que llevan los usuarios de demostración en `Usuario.sede` y el conteo de usuarios se
calcula por nombre mientras HU-019 no lo convierta en llave foránea (design D3).

Corre antes que la semilla de usuarios (`ORDEN_APPS`).
"""

from apps.sedes.models import Sede

SEDES = [
    {
        "nombre": "Duitama",
        "correo": "principal@amerseguros.com",
        "telefono": "+57 (608) 700 1001",
        "direccion": "Cra 15 # 10-20",
        "ciudad": "Duitama",
        "es_principal": True,
    },
    {
        "nombre": "Tunja",
        "correo": "tunja@amerseguros.com",
        "telefono": "+57 (608) 700 1002",
        "direccion": "Cll 20 # 11-15",
        "ciudad": "Tunja",
        "es_principal": False,
    },
    {
        "nombre": "Sogamoso",
        "correo": "sogamoso@amerseguros.com",
        "telefono": "+57 (608) 700 1003",
        "direccion": "Cra 12 # 14-30",
        "ciudad": "Sogamoso",
        "es_principal": False,
    },
]


def sembrar(stdout) -> None:
    """Crea las sedes que falten y repone sus datos. Idempotente.

    La marca de principal se repone en Duitama: primero se desmarcan las demás para no chocar
    con la restricción de una sola principal.
    """
    Sede.objects.filter(es_principal=True).exclude(nombre="Duitama").update(es_principal=False)
    creadas = actualizadas = 0
    for datos in SEDES:
        valores = {k: v for k, v in datos.items() if k != "nombre"}
        _, creada = Sede.objects.update_or_create(nombre=datos["nombre"], defaults=valores)
        if creada:
            creadas += 1
        else:
            actualizadas += 1
    stdout.write(f"sedes: creadas {creadas} · actualizadas {actualizadas}")


def limpiar(stdout) -> None:
    """Borra las sedes de demostración."""
    borradas, _ = Sede.objects.filter(nombre__in=[s["nombre"] for s in SEDES]).delete()
    stdout.write(f"sedes: registros borrados {borradas}")
