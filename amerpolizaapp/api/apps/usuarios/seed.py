"""Semilla de usuarios: las cuentas de demostración.

La llama el orquestador `manage.py seed` (apps/core/management/commands/seed.py). Las
cuentas y su contraseña ficticia están documentadas en `docs/DATOS.md`. Son datos
inventados: ningún dato personal real entra al repositorio.
"""

from apps.sedes.models import Sede
from apps.usuarios.models import IntentoIngreso, Usuario

PASSWORD_DEMO = "Amer2026*demo"  # noqa: S105 — ficticia y documentada en docs/DATOS.md

CUENTAS = [
    {
        "correo": "laura.gomez@amerseguros.com",
        "nombre_usuario": "laura.gomez",
        "nombre": "Laura Gómez",
        "rol": Usuario.Rol.ADMINISTRADOR,
        "sede": "Duitama",
        "estado": Usuario.Estado.ACTIVO,
    },
    {
        "correo": "carlos.rincon@amerseguros.com",
        "nombre_usuario": "carlos.rincon",
        "nombre": "Carlos Rincón",
        "rol": Usuario.Rol.ASESOR,
        "sede": "Tunja",
        "estado": Usuario.Estado.ACTIVO,
    },
    {
        "correo": "julian.castro@amerseguros.com",
        "nombre_usuario": "julian.castro",
        "nombre": "Julián Castro",
        "rol": Usuario.Rol.COBROS,
        "sede": "Duitama",
        "estado": Usuario.Estado.ACTIVO,
    },
    {
        # Cuenta inactiva: es la que permite probar CA-3. HU-049: Recepción pasó a Técnico.
        "correo": "paula.ruiz@amerseguros.com",
        "nombre_usuario": "paula.ruiz",
        "nombre": "Paula Ruiz",
        "rol": Usuario.Rol.TECNICO,
        "sede": "Duitama",
        "estado": Usuario.Estado.INACTIVO,
    },
    {
        # HU-049 D7: Técnico activo, el perfil que opera clientes, pólizas y catálogos de pólizas.
        "correo": "sofia.tellez@amerseguros.com",
        "nombre_usuario": "sofia.tellez",
        "nombre": "Sofía Téllez",
        "rol": Usuario.Rol.TECNICO,
        "sede": "Tunja",
        "estado": Usuario.Estado.ACTIVO,
    },
]


def _con_sede(datos: dict) -> dict:
    """La cuenta con su `Sede` (HU-019 D4); la semilla de sedes corre antes (`ORDEN_APPS`)."""
    return {**datos, "sede": Sede.objects.filter(nombre=datos["sede"]).first()}


def sembrar(stdout) -> None:
    """Crea las cuentas que falten y repone los datos de las que ya existen.

    Idempotente. A una cuenta existente **no** se le cambia la contraseña: para volver a
    la de demostración se usa `manage.py seed --limpiar`.
    """
    creadas = actualizadas = 0
    for datos in map(_con_sede, CUENTAS):
        usuario = Usuario.objects.por_correo(datos["correo"])
        if usuario is None:
            Usuario.objects.create_user(password=PASSWORD_DEMO, **datos)
            creadas += 1
            continue
        # Se reponen los campos por si alguien los cambió probando.
        for campo, valor in datos.items():
            setattr(usuario, campo, valor)
        usuario.save()
        actualizadas += 1
    stdout.write(f"usuarios: cuentas creadas {creadas} · actualizadas {actualizadas}")


def limpiar(stdout) -> None:
    """Borra las cuentas de demostración, sus sesiones y sus intentos de ingreso."""
    correos = [c["correo"] for c in CUENTAS]
    IntentoIngreso.objects.filter(correo_normalizado__in=correos).delete()
    borradas, _ = Usuario.objects.filter(correo__in=correos).delete()
    stdout.write(f"usuarios: registros borrados {borradas}")
