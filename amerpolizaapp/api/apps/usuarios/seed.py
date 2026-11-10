"""Semilla de usuarios: las cuentas de demostración.

La llama el orquestador `manage.py seed` (apps/core/management/commands/seed.py). Las
cuentas y su contraseña ficticia están documentadas en `docs/DATOS.md`. Son datos
inventados: ningún dato personal real entra al repositorio.
"""

from apps.usuarios.models import IntentoIngreso, Usuario

PASSWORD_DEMO = "Amer2026*demo"  # noqa: S105 — ficticia y documentada en docs/DATOS.md

CUENTAS = [
    {
        "correo": "laura.gomez@amerseguros.com",
        "nombre": "Laura Gómez",
        "rol": Usuario.Rol.ADMINISTRADOR,
        "sede": "Duitama",
        "estado": Usuario.Estado.ACTIVO,
    },
    {
        "correo": "carlos.rincon@amerseguros.com",
        "nombre": "Carlos Rincón",
        "rol": Usuario.Rol.ASESOR,
        "sede": "Tunja",
        "estado": Usuario.Estado.ACTIVO,
    },
    {
        "correo": "julian.castro@amerseguros.com",
        "nombre": "Julián Castro",
        "rol": Usuario.Rol.COBROS,
        "sede": "Duitama",
        "estado": Usuario.Estado.ACTIVO,
    },
    {
        # Cuenta inactiva: es la que permite probar CA-3.
        "correo": "paula.ruiz@amerseguros.com",
        "nombre": "Paula Ruiz",
        "rol": Usuario.Rol.RECEPCION,
        "sede": "Duitama",
        "estado": Usuario.Estado.INACTIVO,
    },
]


def sembrar(stdout) -> None:
    """Crea las cuentas que falten y repone los datos de las que ya existen.

    Idempotente. A una cuenta existente **no** se le cambia la contraseña: para volver a
    la de demostración se usa `manage.py seed --limpiar`.
    """
    creadas = actualizadas = 0
    for datos in CUENTAS:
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
